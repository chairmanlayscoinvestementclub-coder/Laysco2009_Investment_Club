from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify, send_file, make_response
from database import Database
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, date, timedelta
from decimal import Decimal
import secrets
import re
import os
import csv
import io

# Load environment variables from .env file if it exists
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass  # python-dotenv not installed, use system environment variables

app = Flask(__name__)
app.config.from_mapping(
    SECRET_KEY=os.environ.get('SECRET_KEY', secrets.token_hex(16)),
    SESSION_COOKIE_SECURE=True,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE='Lax'
)
app.secret_key = app.config['SECRET_KEY']
db = Database()


@app.before_request
def before_request():
    """Check session timeout before each request"""
    if not request.endpoint or request.endpoint == 'static':
        return

    if request.endpoint in ['login', 'home']:
        # allow public endpoints without session timeout enforcement
        return

    try:
        if not check_session_timeout():
            flash('Your session has expired due to inactivity. Please login again.', 'warning')
            return redirect(url_for('login'))
    except Exception as e:
        app.logger.exception('before_request error')
        session.clear()
        return redirect(url_for('login'))


@app.errorhandler(500)
def internal_server_error(error):
    """Log 500 errors and show friendly info"""
    app.logger.exception('Internal server error: %s', error)
    return render_template('500.html', error=error), 500


@app.route('/debug-status')
def debug_status():
    """Quick diagnostic route"""
    try:
        signatories = db.execute_query(
            "SELECT member_id, first_name, last_name, email, role FROM Member WHERE role IN ('chairperson', 'treasurer', 'secretary')",
            fetch_one=False
        )
        return jsonify({
            'status': 'ok',
            'signatories': [dict(s) for s in signatories]
        })
    except Exception as e:
        app.logger.exception('Debug status failed')
        return jsonify({'status': 'error', 'message': str(e)}), 500


# ==================== PASSWORD VALIDATION FUNCTION ====================

def validate_password(password):
    """Check if password meets requirements"""
    errors = []
    
    # Rule 1: Minimum 8 characters
    if len(password) < 8:
        errors.append("Password must be at least 8 characters long")
    
    # Rule 2: At least one uppercase letter
    if not any(c.isupper() for c in password):
        errors.append("Password must contain at least one uppercase letter (A-Z)")

    # Rule 3: At least one lowercase letter
    if not any(c.islower() for c in password):
        errors.append("Password must contain at least one lowercase letter (a-z)")

    # Rule 4: At least one number
    if not any(c.isdigit() for c in password):
        errors.append("Password must contain at least one number (0-9)")

    # Rule 5: At least one special character
    special_chars = "!@#$%^&*()_+-=[]{};':\"\\|,.<>/?`~"
    if not any(c in special_chars for c in password):
        errors.append("Password must contain at least one special character (!@#$%^&* etc.)")

    return errors


def parse_date(value):
    if not value:
        return None
    if isinstance(value, date):
        return value
    return datetime.strptime(str(value), '%Y-%m-%d').date()


def get_loan_policy(date_issued: date):
    """Return loan term days, interest rate and penalty rate based on issue year."""
    # Repayment period changed to 120 days (4 months) for all years
    if date_issued.year in (2022, 2023):
        return 120, 10.0, 10.0
    return 120, 10.0, 5.0


def calculate_loan_amount(principal: float, interest_rate: float):
    """Calculate the total payable loan amount including flat interest."""
    return round(principal * (1 + interest_rate / 100), 2)


def update_club_account_disbursement(amount: float):
    db.execute_query(
        "UPDATE Club_Account SET total_savings = total_savings - ?, total_loans_issued = total_loans_issued + ?, last_updated = datetime('now')",
        (amount, amount)
    )


def update_club_account_deposit(amount: float):
    db.execute_query(
        "UPDATE Club_Account SET total_savings = total_savings + ?, last_updated = datetime('now')",
        (amount,)
    )


def calculate_overdue_penalty(loan, as_of_date=None):
    """Return penalty amount and number of months overdue based on loan policy."""
    if loan['outstanding'] <= 0:
        return Decimal('0.00'), 0

    due_date = parse_date(loan.get('due_date'))
    if not due_date:
        return Decimal('0.00'), 0

    today = as_of_date or date.today()
    if today <= due_date:
        return Decimal('0.00'), 0

    last_penalty_date = parse_date(loan.get('last_penalty_date')) or due_date
    start_date = max(last_penalty_date, due_date)
    if today <= start_date:
        return Decimal('0.00'), 0

    days_overdue = (today - start_date).days
    months_overdue = (days_overdue + 29) // 30
    if months_overdue < 1:
        months_overdue = 1

    penalty_rate = float(loan.get('penalty_rate') or (10.0 if parse_date(loan.get('date_issued')).year in (2022, 2023) else 5.0))
    outstanding = Decimal(str(loan['outstanding']))
    monthly_factor = Decimal('1') + Decimal(str(penalty_rate / 100))
    new_balance = (outstanding * (monthly_factor ** months_overdue)).quantize(Decimal('0.01'))
    penalty = new_balance - outstanding
    return penalty, months_overdue


def apply_overdue_penalty(loan):
    penalty, months = calculate_overdue_penalty(loan)
    if penalty <= 0:
        return Decimal('0.00')

    new_outstanding = (Decimal(str(loan['outstanding'])) + penalty).quantize(Decimal('0.01'))
    db.execute_query(
        "UPDATE Loan SET outstanding = ?, last_penalty_date = ? WHERE loan_id = ?",
        (float(new_outstanding), date.today(), loan['loan_id'])
    )

    db.execute_query(
        '''
            INSERT INTO Interest_Log (loan_id, calculation_date, amount, days_overdue, description)
            VALUES (?, ?, ?, ?, ?)
        ''',
        (loan['loan_id'], date.today(), float(penalty), (date.today() - parse_date(loan.get('due_date'))).days, 
         f"{loan.get('penalty_rate', 5.0)}% monthly penalty compounded for {months} month(s)")
    )

    db.log_audit(loan['member_id'], 'PENALTY_INTEREST', f'Applied UGX {float(penalty):,.2f} penalty for loan {loan["loan_id"]}', float(penalty))
    return penalty


def process_loan_repayment(loan, amount, repayment_date, payment_type, receipt_no, description):
    """Process a repayment against a loan, applying overdue penalty first."""
    apply_overdue_penalty(loan)
    loan = db.execute_query('SELECT * FROM Loan WHERE loan_id = ?', (loan['loan_id'],), fetch_one=True)

    if payment_type == 'full' and amount < loan['outstanding']:
        return {'success': False, 'message': f'Full payment should be UGX {loan["outstanding"]:,.2f}. Use partial payment if needed.'}

    repay_query = '''
        INSERT INTO Repayment (loan_id, amount, date, type, receipt_no, description)
        VALUES (?, ?, ?, ?, ?, ?)
    '''
    db.execute_query(repay_query, (loan['loan_id'], amount, repayment_date, payment_type, receipt_no, description))

    new_outstanding = loan['outstanding'] - amount
    if new_outstanding <= 0:
        db.execute_query('UPDATE Loan SET outstanding = 0, status = ? WHERE loan_id = ?', ('cleared', loan['loan_id']))
    else:
        updated_status = 'overdue' if parse_date(loan['due_date']) < parse_date(repayment_date) else loan['status']
        db.execute_query('UPDATE Loan SET outstanding = ?, status = ? WHERE loan_id = ?', (new_outstanding, updated_status, loan['loan_id']))

    update_club_account_deposit(amount)
    db.log_audit(loan['member_id'], 'LOAN_REPAYMENT', f'Recorded UGX {amount:,.2f} repayment for loan {loan["loan_id"]}', amount)
    return {'success': True, 'new_outstanding': new_outstanding}


def check_session_timeout():
    """Check if user session has timed out (10 minutes of inactivity)"""
    if 'user_id' in session and 'last_activity' in session:
        current_time = datetime.now().timestamp()
        last_activity = session['last_activity']
        # 10 minutes = 600 seconds
        if current_time - last_activity > 600:
            session.clear()
            return False
        else:
            # Update last activity time
            session['last_activity'] = current_time
    return True


# ==================== HOME & AUTHENTICATION ====================

@app.route('/')
def home():
    """Homepage"""
    return render_template('index.html')


@app.route('/register', methods=['GET', 'POST'])
def register():
    """Member registration with joining fee and password rules"""
    if request.method == 'POST':
        first_name = request.form['first_name'].strip()
        last_name = request.form['last_name'].strip()
        email = request.form['email'].strip().lower()
        phone = request.form['phone'].strip()
        password = request.form['password']
        
        # Validate password
        password_errors = validate_password(password)
        if password_errors:
            for error in password_errors:
                flash(error, 'danger')
            return render_template('register.html')
        
        # Hash password
        password_hash_str = generate_password_hash(password)
        
        # Insert member
        query = '''
            INSERT INTO Member 
            (first_name, last_name, email, phone, password_hash, date_joined, joining_fee_paid)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        '''
        params = (first_name, last_name, email, phone, 
                 password_hash_str, date.today(), 1)
        
        try:
            member_id = db.execute_query(query, params)
            
            # Record joining fee
            receipt = f"JOIN-{member_id}-{datetime.now().strftime('%Y%m%d%H%M%S')}"
            fee_query = '''
                INSERT INTO Fee (member_id, fee_type, amount, date_paid, receipt_no)
                VALUES (?, ?, ?, ?, ?)
            '''
            db.execute_query(fee_query, (member_id, 'joining', 25000, date.today(), receipt))
            
            db.log_audit(member_id, 'REGISTRATION', f'New member registered: {first_name} {last_name}', 25000)
            flash(f'✅ Registration successful! Your Member ID is: {member_id}', 'success')
            return redirect(url_for('login'))
            
        except Exception as e:
            print(f"Registration error: {e}")
            flash('❌ Registration failed. Email may already exist.', 'danger')
    
    return render_template('register.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    """Member login"""
    if request.method == 'POST':
        email = request.form['email'].strip().lower()
        password = request.form['password']
        
        query = "SELECT * FROM Member WHERE email = ? AND status = 'active'"
        member = db.execute_query(query, (email,), fetch_one=True)
        
        if member:
            if check_password_hash(member['password_hash'], password):
                session['user_id'] = member['member_id']
                session['role'] = member['role']
                session['name'] = f"{member['first_name']} {member['last_name']}"
                session['last_activity'] = datetime.now().timestamp()
                db.log_audit(member['member_id'], 'LOGIN', 'User logged in')
                flash(f'✅ Welcome back, {member["first_name"]}!', 'success')
                return redirect(url_for('dashboard'))
        
        flash('❌ Invalid email or password', 'danger')
    
    return render_template('login.html')


@app.route('/logout')
def logout():
    """Logout user"""
    if 'user_id' in session:
        db.log_audit(session['user_id'], 'LOGOUT', 'User logged out')
    session.clear()
    flash('You have been logged out', 'info')
    return redirect(url_for('home'))


@app.route('/change-password', methods=['GET', 'POST'])
def change_password():
    if 'user_id' not in session:
        flash('Please login to change your password', 'warning')
        return redirect(url_for('login'))

    if request.method == 'POST':
        old_password = request.form['old_password']
        new_password = request.form['new_password']
        confirm_password = request.form['confirm_password']

        member_query = "SELECT * FROM Member WHERE member_id = ?"
        member = db.execute_query(member_query, (session['user_id'],), fetch_one=True)

        if not member:
            flash('Member not found', 'danger')
            return redirect(url_for('login'))

        stored_hash = member['password_hash']
        if isinstance(stored_hash, str):
            stored_hash = stored_hash.encode('utf-8')

        if not check_password_hash(stored_hash, old_password):
            flash('❌ Old password is incorrect', 'danger')
            return render_template('change_password.html')

        if new_password != confirm_password:
            flash('❌ New password and confirm password do not match', 'danger')
            return render_template('change_password.html')

        password_errors = validate_password(new_password)
        if password_errors:
            for error in password_errors:
                flash(error, 'danger')
            return render_template('change_password.html')

        new_hash = generate_password_hash(new_password)
        db.execute_query('UPDATE Member SET password_hash = ? WHERE member_id = ?', (new_hash, session['user_id']))
        db.log_audit(session['user_id'], 'PASSWORD_CHANGE', 'Member changed password', 0)
        flash('✅ Password changed successfully!', 'success')
        return redirect(url_for('dashboard'))

    return render_template('change_password.html')


@app.route('/admin/password-reset', methods=['GET', 'POST'])
def admin_password_reset():
    if 'user_id' not in session or session.get('role') not in ['chairperson', 'treasurer', 'secretary']:
        flash('Unauthorized access', 'danger')
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        member_id = request.form.get('member_id')
        if not member_id:
            flash('Member ID is required', 'danger')
            return redirect(url_for('admin_password_reset'))

        db.execute_query('''
            INSERT INTO Password_Reset_Request (member_id, requested_by, requested_at, status)
            VALUES (?, ?, datetime('now'), 'pending')
        ''', (member_id, session['user_id']))

        db.log_audit(session['user_id'], 'PASSWORD_RESET_REQUEST', f'Requested password reset for member {member_id}', 0)
        flash('✅ Password reset request submitted. Requires approval from 2 other admins.', 'success')

    requests = db.execute_query('''
        SELECT r.*, m.first_name || ' ' || m.last_name AS member_name, u.first_name || ' ' || u.last_name AS requester_name,
               (SELECT COUNT(*) FROM Password_Reset_Approval a WHERE a.request_id = r.request_id AND a.decision = 'approved') as approvals,
               (SELECT COUNT(*) FROM Password_Reset_Approval a WHERE a.request_id = r.request_id AND a.decision = 'rejected') as rejections
        FROM Password_Reset_Request r
        JOIN Member m ON r.member_id = m.member_id
        JOIN Member u ON r.requested_by = u.member_id
        ORDER BY r.requested_at DESC
    ''')

    members = db.execute_query("SELECT member_id, first_name || ' ' || last_name AS name FROM Member WHERE role = 'member'")
    return render_template('admin_password_reset.html', requests=requests, members=members)


@app.route('/admin/password-reset-approve/<int:request_id>', methods=['POST'])
def admin_password_reset_approve(request_id):
    if 'user_id' not in session or session.get('role') not in ['chairperson', 'treasurer', 'secretary']:
        flash('Unauthorized access', 'danger')
        return redirect(url_for('dashboard'))

    existing = db.execute_query('SELECT * FROM Password_Reset_Request WHERE request_id = ?', (request_id,), fetch_one=True)
    if not existing or existing['status'] != 'pending':
        flash('Invalid or already processed reset request', 'warning')
        return redirect(url_for('admin_password_reset'))

    if existing['requested_by'] == session['user_id']:
        flash('You cannot approve your own request', 'warning')
        return redirect(url_for('admin_password_reset'))

    already = db.execute_query('''
        SELECT * FROM Password_Reset_Approval WHERE request_id = ? AND approver_id = ?
    ''', (request_id, session['user_id']), fetch_one=True)

    if already:
        flash('You have already provided your decision on this request', 'warning')
        return redirect(url_for('admin_password_reset'))

    decision = request.form.get('decision')
    if decision not in ['approved', 'rejected']:
        flash('Invalid decision', 'danger')
        return redirect(url_for('admin_password_reset'))

    db.execute_query('''
        INSERT INTO Password_Reset_Approval (request_id, approver_id, decision, decision_at)
        VALUES (?, ?, ?, datetime('now'))
    ''', (request_id, session['user_id'], decision))

    if decision == 'approved':
        approvals = db.execute_query('''
            SELECT COUNT(*) as count FROM Password_Reset_Approval
            WHERE request_id = ? AND decision = 'approved' AND approver_id != ?
        ''', (request_id, existing['requested_by']), fetch_one=True)
        if approvals['count'] >= 2:
            new_pw = 'Member@L2009'
            new_hash = generate_password_hash(new_pw)
            db.execute_query('UPDATE Member SET password_hash = ? WHERE member_id = ?', (new_hash, existing['member_id']))
            db.execute_query("UPDATE Password_Reset_Request SET status = 'approved', approved_at = datetime('now'), new_password = ? WHERE request_id = ?", (new_pw, request_id))
            db.log_audit(session['user_id'], 'PASSWORD_RESET_APPROVED', f'Reset password for member {existing['member_id']}', 0)
            flash(f'✅ Password reset completed for member {existing['member_id']} (new password Member@L2009).', 'success')
        else:
            flash('✅ Your approval has been recorded. Awaiting approval from other admins.', 'success')
    else:
        rejections = db.execute_query('''
            SELECT COUNT(*) as count FROM Password_Reset_Approval
            WHERE request_id = ? AND decision = 'rejected'
        ''', (request_id,), fetch_one=True)
        if rejections['count'] >= 2:
            db.execute_query("UPDATE Password_Reset_Request SET status = 'rejected', approved_at = datetime('now') WHERE request_id = ?", (request_id,))
            db.log_audit(session['user_id'], 'PASSWORD_RESET_REJECTED', f'Reset request rejected for member {existing['member_id']}', 0)
            flash('❌ Password reset request rejected by 2 admins.', 'danger')
        else:
            flash('✅ Rejection recorded. Waiting for final decision.', 'warning')

    return redirect(url_for('admin_password_reset'))


# ==================== DASHBOARD ====================

@app.route('/dashboard')
def dashboard():
    """Member dashboard or Admin dashboard"""
    if 'user_id' not in session:
        flash('Please login first', 'warning')
        return redirect(url_for('login'))
    
    # Get member details
    member_query = "SELECT * FROM Member WHERE member_id = ?"
    member = db.execute_query(member_query, (session['user_id'],), fetch_one=True)
    
    if session['role'] in ['chairperson', 'treasurer', 'secretary']:
        # Admin dashboard stats
        stats = {}
        
        # Member statistics
        result = db.execute_query("SELECT COUNT(*) as count FROM Member WHERE status = 'active'", fetch_one=True)
        stats['total_members'] = result['count'] if result else 0
        
        # Pending approvals
        result = db.execute_query("SELECT COUNT(*) as count FROM Savings WHERE status IN ('pending', 'partially_approved')", fetch_one=True)
        stats['pending_savings'] = result['count'] if result else 0
        
        result = db.execute_query("SELECT COUNT(*) as count FROM Loan WHERE status = 'pending'", fetch_one=True)
        stats['pending_loans'] = result['count'] if result else 0
        
        result = db.execute_query("SELECT COUNT(*) as count FROM Withdrawal_Request WHERE status = 'pending'", fetch_one=True)
        stats['pending_withdrawals'] = result['count'] if result else 0
        
        # Club account summary
        result = db.execute_query("SELECT SUM(amount) as total FROM Savings WHERE status = 'approved'", fetch_one=True)
        stats['total_savings'] = result['total'] if result and result['total'] else 0
        
        result = db.execute_query("SELECT SUM(outstanding) as total FROM Loan WHERE status = 'active'", fetch_one=True)
        stats['total_loans'] = result['total'] if result and result['total'] else 0
        
        result = db.execute_query("SELECT SUM(amount) as total FROM Expense", fetch_one=True)
        stats['total_expenses'] = result['total'] if result and result['total'] else 0
        
        return render_template('dashboard.html', 
                             member=member,
                             stats=stats)
    else:
        # Member dashboard
        # Get total approved savings
        savings_query = "SELECT SUM(amount) as total FROM Savings WHERE member_id = ? AND status = 'approved'"
        savings = db.execute_query(savings_query, (session['user_id'],), fetch_one=True)
        total_savings = savings['total'] if savings and savings['total'] else 0
        
        # Get pending savings count (if member)
        pending_query = "SELECT COUNT(*) as count FROM Savings WHERE member_id = ? AND status = 'pending'"
        pending = db.execute_query(pending_query, (session['user_id'],), fetch_one=True)
        pending_savings_count = pending['count'] if pending else 0
        
        # Get any loans with an outstanding balance
        loans_query = "SELECT * FROM Loan WHERE member_id = ? AND outstanding > 0"
        active_loans = db.execute_query(loans_query, (session['user_id'],)) or []
        has_active_loan = len(active_loans) > 0
        loan_eligibility = 0 if has_active_loan else total_savings * 0.7
        
        # Get recent savings
        recent_savings = db.execute_query(
            "SELECT * FROM Savings WHERE member_id = ? ORDER BY date DESC LIMIT 10",
            (session['user_id'],)
        ) or []
        
        return render_template('dashboard.html', 
                             member=member,
                             total_savings=total_savings,
                             loan_eligibility=loan_eligibility,
                             active_loans=active_loans,
                             recent_savings=recent_savings,
                             pending_savings_count=pending_savings_count,
                             now=date.today())


# ==================== SAVINGS ====================

@app.route('/savings', methods=['GET', 'POST'])
def record_savings():
    """Members can record their own savings, Treasurer records savings for others"""
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    # If member requesting their savings - show status and allow recording
    if session['role'] == 'member':
        if request.method == 'POST':
            amount = float(request.form['amount'])
            description = request.form.get('description', 'Member savings contribution').strip()
            description = description or 'Member savings contribution'
            transaction_id = request.form.get('transaction_id', '').strip()
            
            if not transaction_id:
                flash('Transaction ID is required', 'danger')
                return redirect(url_for('record_savings'))
            
            # Check if transaction_id is unique
            existing = db.execute_query("SELECT savings_id FROM Savings WHERE transaction_id = ?", (transaction_id,), fetch_one=True)
            if existing:
                flash('❌ Transaction ID already exists. Please use a unique ID.', 'danger')
                return redirect(url_for('record_savings'))
            
            if 'saving' not in description.lower():
                flash('Description must include the word "saving" to keep account entries correct.', 'danger')
                return redirect(url_for('record_savings'))
            
            # Get current balance
            balance_query = '''
                SELECT SUM(amount) as total FROM Savings 
                WHERE member_id = ? AND status = 'approved'
            '''
            balance_result = db.execute_query(balance_query, (session['user_id'],), fetch_one=True)
            current_balance = balance_result['total'] if balance_result and balance_result['total'] else 0
            new_balance = current_balance + amount
            
            # Record savings (status = pending, requires approval)
            query = '''
                INSERT INTO Savings (member_id, amount, date, description, balance_after, status, recorded_by, transaction_id)
                VALUES (?, ?, ?, ?, ?, 'pending', ?, ?)
            '''
            savings_id = db.execute_query(query, (session['user_id'], amount, date.today(), description, new_balance, session['user_id'], transaction_id))
            
            db.log_audit(session['user_id'], 'MEMBER_SAVINGS_RECORDED', f'Member recorded UGX {amount:,.2f} with transaction {transaction_id}', amount)
            flash(f'✅ UGX {amount:,.2f} recorded! Pending approval from 2 administrators.', 'success')
            return redirect(url_for('record_savings'))
        
        # Get member's savings with approval status
        query = '''
            SELECT s.*, 
                   (SELECT COUNT(*) FROM Savings_Approval WHERE savings_id = s.savings_id AND status = 'approved') as approvals,
                   CASE 
                       WHEN s.status = 'approved' THEN 'Approved'
                       WHEN s.status = 'rejected' THEN 'Rejected'
                       ELSE 'Pending Approval'
                   END as approval_status
            FROM Savings s
            WHERE s.member_id = ?
            ORDER BY s.date DESC
        '''
        savings_history = db.execute_query(query, (session['user_id'],)) or []
        
        # Get total approved savings
        balance_query = '''
            SELECT SUM(amount) as total FROM Savings 
            WHERE member_id = ? AND status = 'approved'
        '''
        balance_result = db.execute_query(balance_query, (session['user_id'],), fetch_one=True)
        total_balance = balance_result['total'] if balance_result and balance_result['total'] else 0
        
        # Get pending approvals count
        pending_query = '''
            SELECT COUNT(*) as count FROM Savings 
            WHERE member_id = ? AND status = 'pending'
        '''
        pending_result = db.execute_query(pending_query, (session['user_id'],), fetch_one=True)
        pending_count = pending_result['count'] if pending_result else 0
        
        return render_template('record_savings.html', 
                             savings_history=savings_history,
                             total_balance=total_balance,
                             pending_count=pending_count,
                             is_member=True,
                             today=str(date.today()))
    
    # Treasurer and admin signatories can record savings
    elif session['role'] in ['treasurer', 'chairperson', 'secretary']:
        if request.method == 'POST':
            member_id = request.form['member_id']
            amount = float(request.form['amount'])
            description = request.form.get('description', 'Savings contribution').strip()
            description = description or 'Savings contribution'
            transaction_id = request.form.get('transaction_id', '').strip()
            
            if not transaction_id:
                flash('Transaction ID is required', 'danger')
                return redirect(url_for('record_savings'))
            
            # Check if transaction_id is unique
            existing = db.execute_query("SELECT savings_id FROM Savings WHERE transaction_id = ?", (transaction_id,), fetch_one=True)
            if existing:
                flash('❌ Transaction ID already exists. Please use a unique ID.', 'danger')
                return redirect(url_for('record_savings'))
            
            if 'saving' not in description.lower():
                flash('Description must include the word "saving" to keep account entries correct.', 'danger')
                return redirect(url_for('record_savings'))
            
            # Validate member exists
            member_check = db.execute_query("SELECT member_id FROM Member WHERE member_id = ?", (member_id,), fetch_one=True)
            if not member_check:
                flash('❌ Member not found', 'danger')
                return redirect(url_for('record_savings'))
            
            # Get current balance
            balance_query = '''
                SELECT SUM(amount) as total FROM Savings 
                WHERE member_id = ? AND status = 'approved'
            '''
            balance_result = db.execute_query(balance_query, (member_id,), fetch_one=True)
            current_balance = balance_result['total'] if balance_result and balance_result['total'] else 0
            new_balance = current_balance + amount
            
            # Record savings with immediate approval for admin entries
            query = '''
                INSERT INTO Savings (member_id, amount, date, description, balance_after, status, recorded_by, transaction_id)
                VALUES (?, ?, ?, ?, ?, 'approved', ?, ?)
            '''
            savings_id = db.execute_query(query, (member_id, amount, date.today(), description, new_balance, session['user_id'], transaction_id))
            
            db.log_audit(session['user_id'], 'SAVINGS_RECORDED', f'Recorded UGX {amount:,.2f} for member {member_id} with transaction {transaction_id}', amount)
            flash(f'✅ UGX {amount:,.2f} recorded and approved for member {member_id}.', 'success')
            return redirect(url_for('record_savings'))
        
        # Get list of members for dropdown
        members_query = "SELECT member_id, first_name, last_name FROM Member WHERE role = 'member' AND status = 'active' ORDER BY first_name"
        members = db.execute_query(members_query) or []
        default_member_id = request.args.get('member_id', '')
        
        # Get recent savings entries
        recent_savings = db.execute_query('''
            SELECT s.*, m.first_name, m.last_name
            FROM Savings s
            JOIN Member m ON s.member_id = m.member_id
            ORDER BY s.date DESC LIMIT 20
        ''') or []
        return render_template('record_savings.html', members=members, is_treasurer=True, 
                             recent_savings=recent_savings, today=str(date.today()), default_member_id=default_member_id)
    
    else:
        flash('Unauthorized', 'danger')
        return redirect(url_for('dashboard'))


@app.route('/savings-approvals')
def savings_approvals():
    """Secretary, Chairman and Treasurer review pending savings for approval"""
    if 'user_id' not in session or session['role'] not in ['secretary', 'chairperson', 'treasurer']:
        flash('Unauthorized', 'danger')
        return redirect(url_for('dashboard'))
    
    # Get pending savings that haven't been reviewed by this user yet and were not recorded by the same user
    query = '''
        SELECT s.*, m.first_name, m.last_name, m.email, tr.first_name as treasurer_first, tr.last_name as treasurer_last,
               (SELECT COUNT(*) FROM Savings_Approval WHERE savings_id = s.savings_id AND status = 'approved') as approve_count
        FROM Savings s
        JOIN Member m ON s.member_id = m.member_id
        JOIN Member tr ON s.recorded_by = tr.member_id
        WHERE s.status IN ('pending', 'partially_approved')
        AND s.recorded_by != ?
        AND s.savings_id NOT IN (
            SELECT savings_id FROM Savings_Approval WHERE approver_id = ?
        )
        ORDER BY s.date ASC
    '''
    pending = db.execute_query(query, (session['user_id'], session['user_id'])) or []
    
    return render_template('pending_savings_approvals.html', pending=pending)


@app.route('/review-savings/<int:savings_id>', methods=['GET', 'POST'])
def review_savings(savings_id):
    """Review and approve/reject a savings entry"""
    if 'user_id' not in session or session['role'] not in ['secretary', 'chairperson', 'treasurer']:
        flash('Unauthorized', 'danger')
        return redirect(url_for('dashboard'))
    
    savings = db.execute_query('SELECT recorded_by FROM Savings WHERE savings_id = ?', (savings_id,), fetch_one=True)
    if savings and savings['recorded_by'] == session['user_id']:
        flash('You may not approve a savings entry you recorded yourself', 'danger')
        return redirect(url_for('savings_approvals'))
    
    if request.method == 'POST':
        decision = request.form['decision']
        comments = request.form.get('comments', '')
        rejection_reason = request.form.get('rejection_reason') if decision == 'reject' else None
        
        if decision == 'reject' and not rejection_reason:
            flash('Please provide a reason for rejection', 'danger')
            return redirect(url_for('review_savings', savings_id=savings_id))
        
        # Determine approval order
        order = {'chairperson': 1, 'secretary': 2, 'treasurer': 3}[session['role']]
        
        # Record approval
        approval_query = '''
            INSERT INTO Savings_Approval (savings_id, approver_id, approval_date, status, rejection_reason, comments, approval_order)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        '''
        db.execute_query(approval_query, (savings_id, session['user_id'], datetime.now(), 'approved' if decision == 'approve' else 'rejected', rejection_reason, comments, order))
        
        if decision == 'reject':
            db.execute_query("UPDATE Savings SET status = 'rejected' WHERE savings_id = ?", (savings_id,))
            flash('❌ Savings entry rejected', 'warning')
            db.log_audit(session['user_id'], 'SAVINGS_REJECTED', f'Savings entry {savings_id} rejected')
        else:
            # Count approvals
            count_query = "SELECT COUNT(*) as count FROM Savings_Approval WHERE savings_id = ? AND status = 'approved'"
            approvals = db.execute_query(count_query, (savings_id,), fetch_one=True)['count'] or 0
            
            if approvals >= 2:
                # Both Secretary and Chairman approved
                db.execute_query("UPDATE Savings SET status = 'approved' WHERE savings_id = ?", (savings_id,))
                
                # Update club account
                savings_data = db.execute_query("SELECT amount, member_id FROM Savings WHERE savings_id = ?", (savings_id,), fetch_one=True)
                db.execute_query(
                    "UPDATE Club_Account SET total_savings = total_savings + ?, last_updated = datetime('now')",
                    (savings_data['amount'],)
                )
                
                flash('✅ Savings entry fully approved and credited!', 'success')
                db.log_audit(session['user_id'], 'SAVINGS_APPROVED', f'Savings entry {savings_id} approved')
            else:
                db.execute_query("UPDATE Savings SET status = 'partially_approved' WHERE savings_id = ?", (savings_id,))
                flash(f'✅ Approval recorded ({approvals}/2 approvals)', 'success')
                db.log_audit(session['user_id'], 'SAVINGS_APPROVAL_PARTIAL', f'Savings entry {savings_id} partially approved')
        
        return redirect(url_for('savings_approvals'))
    
    # GET - show savings details
    query = '''
        SELECT s.*, m.first_name, m.last_name, m.email, m.phone, tr.first_name as treasurer_first, tr.last_name as treasurer_last
        FROM Savings s
        JOIN Member m ON s.member_id = m.member_id
        JOIN Member tr ON s.recorded_by = tr.member_id
        WHERE s.savings_id = ?
    '''
    savings = db.execute_query(query, (savings_id,), fetch_one=True)
    
    if not savings:
        flash('Savings entry not found', 'danger')
        return redirect(url_for('savings_approvals'))
    
    # Check if already voted
    check = "SELECT * FROM Savings_Approval WHERE savings_id = ? AND approver_id = ?"
    voted = db.execute_query(check, (savings_id, session['user_id']), fetch_one=True) is not None
    
    return render_template('review_savings.html', savings=savings, voted=voted)


@app.route('/api/savings-balance')
def api_savings_balance():
    """API endpoint to get current savings balance for a member"""
    if 'user_id' not in session:
        return jsonify({'balance': 0})
    
    query = "SELECT SUM(amount) as total FROM Savings WHERE member_id = ? AND status = 'approved'"
    result = db.execute_query(query, (session['user_id'],), fetch_one=True)
    balance = result['total'] if result and result['total'] else 0
    
    return jsonify({'balance': balance})


# ==================== LOANS ====================

@app.route('/apply-loan', methods=['GET', 'POST'])
def apply_loan():
    """Apply for a loan"""
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    # Get current approved savings for display
    savings_query = "SELECT SUM(amount) as total FROM Savings WHERE member_id = ? AND status = 'approved'"
    savings = db.execute_query(savings_query, (session['user_id'],), fetch_one=True)
    total_savings = savings['total'] if savings and savings['total'] else 0

    active_query = '''
        SELECT COUNT(*) as count FROM Loan
        WHERE member_id = ? AND outstanding > 0
    '''
    active = db.execute_query(active_query, (session['user_id'],), fetch_one=True)
    has_active_loan = bool(active and active['count'] > 0)
    max_eligible = 0 if has_active_loan else total_savings * 0.7
    
    if request.method == 'POST':
        amount = float(request.form['amount'])
        purpose = request.form['purpose']
        
        # RULE 1: Block new loan applications when there is any outstanding loan
        if has_active_loan:
            flash('<strong>❌ Not Eligible for loan until all outstanding loan is cleared!</strong>', 'danger')
            return render_template('apply_loan.html', total_savings=total_savings, max_eligible=max_eligible, has_active_loan=has_active_loan)
        
        # RULE 2: Check if amount exceeds 70% limit
        if amount > max_eligible:
            flash('<strong>❌ LOAN LIMIT EXCEEDED!</strong> Your maximum eligible loan is UGX ' + f"{max_eligible:,.2f}" + '. Please reduce your loan amount and re-apply.', 'danger')
            return render_template('apply_loan.html', total_savings=total_savings, max_eligible=max_eligible, has_active_loan=has_active_loan)
        
        # Ensure no active or pending loan exists before creating a new application
        pending_query = '''
            SELECT COUNT(*) as count FROM Loan 
            WHERE member_id = ? AND status IN ('active', 'pending', 'partially_approved', 'fully_approved')
        '''
        pending = db.execute_query(pending_query, (session['user_id'],), fetch_one=True)
        if pending and pending['count'] > 0:
            flash('<strong>❌ Not Eligible for loan until all outstanding loan is cleared!</strong>', 'danger')
            return render_template('apply_loan.html', total_savings=total_savings, max_eligible=max_eligible, has_active_loan=has_active_loan)
        
        # Create loan application
        date_issued = date.today()
        term_days, interest_rate, penalty_rate = get_loan_policy(date_issued)
        total_amount = calculate_loan_amount(amount, interest_rate)
        due_date = date_issued + timedelta(days=term_days)
        
        query = '''
            INSERT INTO Loan (member_id, amount, interest_rate, penalty_rate, date_issued, due_date, status, outstanding, purpose)
            VALUES (?, ?, ?, ?, ?, ?, 'pending', ?, ?)
        '''
        try:
            loan_id = db.execute_query(query, (session['user_id'], total_amount, interest_rate, penalty_rate, date_issued, due_date, total_amount, purpose))
            db.log_audit(session['user_id'], 'LOAN_APPLICATION', f'Applied for UGX {amount:,.2f} principal; total repayable UGX {total_amount:,.2f}', total_amount)
            flash(f'✅ Loan application submitted! Loan ID: {loan_id}', 'success')
            return redirect(url_for('dashboard'))
        except Exception as e:
            print(f"Loan application error: {e}")
            flash('❌ Failed to submit application', 'danger')
    
    return render_template('apply_loan.html', total_savings=total_savings, max_eligible=max_eligible, has_active_loan=has_active_loan)

@app.route('/pending-approvals')
def pending_approvals():
    """Show loans pending approval for executives"""
    if 'user_id' not in session or session['role'] not in ['chairperson', 'treasurer', 'secretary']:
        flash('Unauthorized', 'danger')
        return redirect(url_for('dashboard'))
    
    query = '''
        SELECT l.*, m.first_name, m.last_name,
               (SELECT COUNT(*) FROM Loan_Approval WHERE loan_id = l.loan_id AND status = 'approved') as approvals
        FROM Loan l
        JOIN Member m ON l.member_id = m.member_id
        WHERE l.status IN ('pending', 'partially_approved')
        AND l.loan_id NOT IN (
            SELECT loan_id FROM Loan_Approval WHERE approver_id = ?
        )
        ORDER BY l.date_issued ASC
    '''
    pending = db.execute_query(query, (session['user_id'],)) or []
    
    return render_template('pending_approvals.html', pending=pending)


@app.route('/review-loan/<int:loan_id>', methods=['GET', 'POST'])
def review_loan(loan_id):
    """Executive reviews a loan"""
    if 'user_id' not in session or session['role'] not in ['chairperson', 'treasurer', 'secretary']:
        flash('Unauthorized', 'danger')
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        decision = request.form['decision']
        comments = request.form.get('comments', '')
        rejection_reason = request.form.get('rejection_reason') if decision == 'reject' else None
        
        if decision == 'reject' and not rejection_reason:
            flash('Please provide a reason for rejection', 'danger')
            return redirect(url_for('review_loan', loan_id=loan_id))
        
        # Get loan details
        loan_query = "SELECT * FROM Loan WHERE loan_id = ?"
        loan = db.execute_query(loan_query, (loan_id,), fetch_one=True)
        
        # Determine approval order
        order = {'chairperson': 1, 'treasurer': 2, 'secretary': 3}[session['role']]
        
        # Record approval
        approval_query = '''
            INSERT INTO Loan_Approval (loan_id, approver_id, approval_date, status, rejection_reason, comments, approval_order)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        '''
        db.execute_query(approval_query, (loan_id, session['user_id'], datetime.now(), decision, rejection_reason, comments, order))
        
        if decision == 'reject':
            db.execute_query("UPDATE Loan SET status = 'rejected' WHERE loan_id = ?", (loan_id,))
            flash('❌ Loan rejected', 'warning')
        else:
            # Count approvals
            count_query = "SELECT COUNT(*) as count FROM Loan_Approval WHERE loan_id = ? AND status = 'approved'"
            approvals = db.execute_query(count_query, (loan_id,), fetch_one=True)['count'] or 0
            
            if approvals >= 3:
                db.execute_query("UPDATE Loan SET status = 'fully_approved' WHERE loan_id = ?", (loan_id,))
                update_club_account_disbursement(loan['amount'])
                flash('✅ Loan fully approved and club account updated!', 'success')
            else:
                db.execute_query("UPDATE Loan SET status = 'partially_approved' WHERE loan_id = ?", (loan_id,))
                flash(f'✅ Approval recorded ({approvals}/3 approvals)', 'success')
        
        db.log_audit(session['user_id'], f'LOAN_{decision.upper()}', f'Loan {loan_id} {decision}ed')
        return redirect(url_for('pending_approvals'))
    
    # GET - show loan details
    query = '''
        SELECT l.*, m.first_name, m.last_name, m.email, m.phone,
               (SELECT SUM(amount) FROM Savings WHERE member_id = l.member_id) as total_savings
        FROM Loan l
        JOIN Member m ON l.member_id = m.member_id
        WHERE l.loan_id = ?
    '''
    loan = db.execute_query(query, (loan_id,), fetch_one=True)
    
    # Check if already voted
    check = "SELECT * FROM Loan_Approval WHERE loan_id = ? AND approver_id = ?"
    voted = db.execute_query(check, (loan_id, session['user_id']), fetch_one=True) is not None
    
    return render_template('review_loan.html', loan=loan, voted=voted)


# ==================== EXPENSES ====================

@app.route('/record-expense', methods=['GET', 'POST'])
def record_expense():
    """Record club expense"""
    if 'user_id' not in session or session['role'] not in ['treasurer', 'chairperson', 'secretary']:
        flash('Only executives can record expenses', 'danger')
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        amount = float(request.form['amount'])
        category = request.form['category']
        description = request.form['description']
        receipt = request.form.get('receipt_no', f"EXP-{datetime.now().strftime('%Y%m%d%H%M%S')}")
        
        query = '''
            INSERT INTO Expense (amount, date, category, description, paid_by, receipt_no)
            VALUES (?, ?, ?, ?, ?, ?)
        '''
        db.execute_query(query, (amount, date.today(), category, description, session['user_id'], receipt))
        
        db.log_audit(session['user_id'], 'EXPENSE', f'{category}: {description}', amount)
        flash(f'✅ Expense of UGX {amount:,.2f} recorded', 'success')
        return redirect(url_for('dashboard'))
    
    return render_template('record_expense.html', today=date.today())


# ==================== REPORTS ====================

@app.route('/statement')
def member_statement():
    """Member's full financial statement"""
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    member = db.execute_query("SELECT * FROM Member WHERE member_id = ?", (session['user_id'],), fetch_one=True)
    
    # Get all savings with status
    savings = db.execute_query('''
        SELECT * FROM Savings 
        WHERE member_id = ? 
        ORDER BY date DESC
    ''', (session['user_id'],)) or []
    
    loans = db.execute_query("SELECT * FROM Loan WHERE member_id = ? ORDER BY date_issued DESC", (session['user_id'],)) or []
    fees = db.execute_query("SELECT * FROM Fee WHERE member_id = ? ORDER BY date_paid DESC", (session['user_id'],)) or []
    
    # Calculate totals
    approved_savings = db.execute_query(
        "SELECT SUM(amount) as total FROM Savings WHERE member_id = ? AND status = 'approved'",
        (session['user_id'],),
        fetch_one=True
    )
    total_approved = approved_savings['total'] if approved_savings and approved_savings['total'] else 0
    
    return render_template('member_statement.html', member=member, savings=savings, loans=loans, fees=fees, total_approved=total_approved)


@app.route('/club-account')
def club_account():
    """Club account summary for executives"""
    if 'user_id' not in session or session['role'] not in ['chairperson', 'treasurer', 'secretary']:
        flash('Unauthorized', 'danger')
        return redirect(url_for('dashboard'))
    
    # Get club account summary
    club_acct = db.execute_query("SELECT * FROM Club_Account LIMIT 1", fetch_one=True)
    
    # Get breakdown by member
    member_summary = db.execute_query('''
        SELECT 
            m.member_id,
            m.first_name,
            m.last_name,
            COALESCE(SUM(s.amount), 0) as total_savings
        FROM Member m
        LEFT JOIN Savings s ON m.member_id = s.member_id AND s.status = 'approved'
        WHERE m.role = 'member' AND m.status = 'active'
        GROUP BY m.member_id
        ORDER BY total_savings DESC
    ''') or []
    
    # Get pending savings
    pending_summary = db.execute_query('''
        SELECT 
            COUNT(*) as count,
            COALESCE(SUM(amount), 0) as total_amount
        FROM Savings
        WHERE status IN ('pending', 'partially_approved')
    ''', fetch_one=True) or {'count': 0, 'total_amount': 0}
    
    # Get loan summary
    loan_summary = db.execute_query('''
        SELECT 
            COUNT(*) as total_loans,
            COALESCE(SUM(CASE WHEN status = 'active' THEN amount ELSE 0 END), 0) as active_loans,
            COALESCE(SUM(CASE WHEN status = 'fully_approved' THEN amount ELSE 0 END), 0) as approved_loans,
            COALESCE(SUM(outstanding), 0) as total_outstanding
        FROM Loan
    ''', fetch_one=True) or {'total_loans': 0, 'active_loans': 0, 'approved_loans': 0, 'total_outstanding': 0}
    
    # Get expense summary
    expense_summary = db.execute_query('''
        SELECT 
            COUNT(*) as count,
            COALESCE(SUM(amount), 0) as total
        FROM Expense
    ''', fetch_one=True) or {'count': 0, 'total': 0}
    
    return render_template('club_account.html',
                         club_account=club_acct,
                         member_summary=member_summary,
                         pending_summary=pending_summary,
                         loan_summary=loan_summary,
                         expense_summary=expense_summary)


@app.route('/reports')
def admin_reports():
    """Admin dashboard - administrative overview only"""
    if 'user_id' not in session or session['role'] not in ['chairperson', 'treasurer', 'secretary']:
        flash('Unauthorized', 'danger')
        return redirect(url_for('dashboard'))
    
    stats = {}
    
    # Member statistics
    result = db.execute_query("SELECT COUNT(*) as count FROM Member WHERE status = 'active'", fetch_one=True)
    stats['total_members'] = result['count'] if result else 0
    
    result = db.execute_query("SELECT COUNT(*) as count FROM Member WHERE status = 'inactive'", fetch_one=True)
    stats['inactive_members'] = result['count'] if result else 0
    
    # Pending approvals
    result = db.execute_query("SELECT COUNT(*) as count FROM Savings WHERE status = 'pending'", fetch_one=True)
    stats['pending_savings'] = result['count'] if result else 0
    
    result = db.execute_query("SELECT COUNT(*) as count FROM Loan WHERE status = 'pending'", fetch_one=True)
    stats['pending_loans'] = result['count'] if result else 0
    
    result = db.execute_query("SELECT COUNT(*) as count FROM Withdrawal_Request WHERE status = 'pending'", fetch_one=True)
    stats['pending_withdrawals'] = result['count'] if result else 0
    
    result = db.execute_query("SELECT COUNT(*) as count FROM Transaction_Edit WHERE status = 'pending'", fetch_one=True)
    stats['pending_edits'] = result['count'] if result else 0
    
    # Loan statistics
    result = db.execute_query("SELECT SUM(outstanding) as total FROM Loan WHERE status = 'active'", fetch_one=True)
    stats['outstanding_loans'] = result['total'] if result and result['total'] else 0
    
    result = db.execute_query("SELECT COUNT(*) as count FROM Loan WHERE status = 'active' AND due_date < ?", (date.today(),), fetch_one=True)
    stats['defaulted_loans'] = result['count'] if result else 0
    
    # Club account summary
    club_account = db.execute_query("SELECT * FROM Club_Account LIMIT 1", fetch_one=True)
    if club_account:
        stats['club_total_savings'] = club_account['total_savings'] if club_account['total_savings'] else 0
        stats['club_total_loaned'] = club_account['total_loans_issued'] if club_account['total_loans_issued'] else 0
        stats['club_total_expenses'] = club_account['total_expenses'] if club_account['total_expenses'] else 0

    # Calculate actual total club savings from approved savings
    result = db.execute_query("SELECT SUM(amount) as total FROM Savings WHERE status = 'approved'", fetch_one=True)
    stats['total_club_savings'] = result['total'] if result and result['total'] else 0

    # Backward-compatible keys for templates
    stats['total_savings'] = stats.get('total_club_savings', 0)
    stats['total_loans'] = stats.get('club_total_loaned', 0)
    stats['total_expenses'] = stats.get('club_total_expenses', 0)
    
    # Recent expenses
    stats['recent_expenses'] = db.execute_query("SELECT * FROM Expense ORDER BY date DESC LIMIT 10") or []
    
    # Pending approvals details
    stats['pending_savings_list'] = db.execute_query('''
        SELECT s.savings_id, m.first_name, m.last_name, s.amount, s.date, s.description
        FROM Savings s
        JOIN Member m ON s.member_id = m.member_id
        WHERE s.status = 'pending'
        ORDER BY s.date DESC LIMIT 10
    ''') or []
    
    stats['pending_loans_list'] = db.execute_query('''
        SELECT l.loan_id, m.first_name, m.last_name, l.amount, l.date_issued, l.purpose
        FROM Loan l
        JOIN Member m ON l.member_id = m.member_id
        WHERE l.status = 'pending'
        ORDER BY l.date_issued DESC LIMIT 10
    ''') or []
    
    stats['pending_withdrawals_list'] = db.execute_query('''
        SELECT w.withdrawal_id, m.first_name, m.last_name, w.amount, w.request_date, w.reason
        FROM Withdrawal_Request w
        JOIN Member m ON w.requested_by_id = m.member_id
        WHERE w.status = 'pending'
        ORDER BY w.request_date DESC LIMIT 10
    ''') or []
    
    return render_template('admin_reports.html', stats=stats)


@app.route('/admin/savings-records')
def admin_savings_records():
    """Admin savings records with filter support."""
    if 'user_id' not in session or session['role'] not in ['chairperson', 'treasurer', 'secretary']:
        flash('Unauthorized', 'danger')
        return redirect(url_for('dashboard'))

    filters = {
        'member': request.args.get('member', '').strip(),
        'transaction_id': request.args.get('transaction_id', '').strip(),
        'date_from': request.args.get('date_from', '').strip(),
        'date_to': request.args.get('date_to', '').strip(),
        'year': request.args.get('year', '').strip(),
        'month': request.args.get('month', '').strip(),
        'status': request.args.get('status', '').strip(),
        'min_amount': request.args.get('min_amount', '').strip(),
        'max_amount': request.args.get('max_amount', '').strip(),
        'sort': request.args.get('sort', 'date_desc').strip()
    }

    query = '''
        SELECT s.savings_id,
               s.amount,
               s.date,
               s.description,
               s.status,
               s.transaction_id,
               m.member_id as member_code,
               m.first_name,
               m.last_name,
               s.recorded_by
        FROM Savings s
        JOIN Member m ON s.member_id = m.member_id
    '''
    where_clauses = []
    params = []

    if filters['member']:
        where_clauses.append("(m.first_name LIKE ? OR m.last_name LIKE ? OR m.member_id LIKE ? OR m.email LIKE ?)")
        member_search = f"%{filters['member']}%"
        params.extend([member_search] * 4)

    if filters['date_from']:
        where_clauses.append('s.date >= ?')
        params.append(filters['date_from'])

    if filters['date_to']:
        where_clauses.append('s.date <= ?')
        params.append(filters['date_to'])

    if filters['year']:
        where_clauses.append("strftime('%Y', s.date) = ?")
        params.append(filters['year'])

    if filters['month']:
        where_clauses.append("strftime('%m', s.date) = ?")
        params.append(filters['month'])

    if filters['status']:
        where_clauses.append('s.status = ?')
        params.append(filters['status'])

    if filters['transaction_id']:
        where_clauses.append('s.transaction_id LIKE ?')
        params.append(f"%{filters['transaction_id']}%")

    if filters['min_amount']:
        try:
            where_clauses.append('s.amount >= ?')
            params.append(float(filters['min_amount']))
        except ValueError:
            pass

    if filters['max_amount']:
        try:
            where_clauses.append('s.amount <= ?')
            params.append(float(filters['max_amount']))
        except ValueError:
            pass

    if where_clauses:
        query += ' WHERE ' + ' AND '.join(where_clauses)

    sort_map = {
        'date_desc': 's.date DESC',
        'date_asc': 's.date ASC',
        'amount_desc': 's.amount DESC',
        'amount_asc': 's.amount ASC',
        'member_asc': 'm.first_name ASC, m.last_name ASC',
        'member_desc': 'm.first_name DESC, m.last_name DESC',
        'status_asc': 's.status ASC, s.date DESC',
        'status_desc': 's.status DESC, s.date DESC'
    }
    query += ' ORDER BY ' + sort_map.get(filters['sort'], 's.date DESC')

    savings = db.execute_query(query, tuple(params)) or []

    recorders = {}
    if savings:
        recorder_ids = list({row['recorded_by'] for row in savings if row['recorded_by']})
        if recorder_ids:
            placeholders = ','.join('?' for _ in recorder_ids)
            recorder_rows = db.execute_query(
                f"SELECT member_id, first_name, last_name FROM Member WHERE member_id IN ({placeholders})",
                tuple(recorder_ids)
            ) or []
            recorders = {r['member_id']: f"{r['first_name']} {r['last_name']}" for r in recorder_rows}

    total_stats = db.execute_query(
        "SELECT COUNT(*) as count, COALESCE(SUM(amount), 0) as total FROM Savings WHERE status = 'approved'",
        fetch_one=True
    ) or {'count': 0, 'total': 0}

    filtered_total = sum(float(row['amount'] or 0) for row in savings)

    year_rows = db.execute_query(
        "SELECT DISTINCT strftime('%Y', date) as year FROM Savings ORDER BY year DESC"
    ) or []
    years = [row['year'] for row in year_rows]

    return render_template(
        'admin_savings_records.html',
        savings=savings,
        total_stats=total_stats,
        filtered_total=filtered_total,
        recorders=recorders,
        filters=filters,
        years=years,
    )


@app.route('/admin/loan-records')
def admin_loan_records():
    """Admin loan records with filtering and analytics"""
    if 'user_id' not in session or session['role'] not in ['chairperson', 'treasurer', 'secretary']:
        flash('Unauthorized', 'danger')
        return redirect(url_for('dashboard'))

    filters = {
        'member': request.args.get('member', '').strip(),
        'date_from': request.args.get('date_from', '').strip(),
        'date_to': request.args.get('date_to', '').strip(),
        'year': request.args.get('year', '').strip(),
        'month': request.args.get('month', '').strip(),
        'status': request.args.get('status', '').strip(),
        'sort': request.args.get('sort', 'date_desc').strip()
    }

    query = '''
        SELECT l.*, m.member_id as member_code, m.first_name, m.last_name
        FROM Loan l
        JOIN Member m ON l.member_id = m.member_id
    '''
    where = []
    params = []

    if filters['member']:
        where.append("(m.first_name LIKE ? OR m.last_name LIKE ? OR m.member_id LIKE ? OR m.email LIKE ?)")
        term = f"%{filters['member']}%"
        params.extend([term, term, term, term])

    if filters['date_from']:
        where.append('l.date_issued >= ?')
        params.append(filters['date_from'])

    if filters['date_to']:
        where.append('l.date_issued <= ?')
        params.append(filters['date_to'])

    if filters['year']:
        where.append("strftime('%Y', l.date_issued) = ?")
        params.append(filters['year'])

    if filters['month']:
        where.append("strftime('%m', l.date_issued) = ?")
        params.append(filters['month'])

    if filters['status']:
        where.append('l.status = ?')
        params.append(filters['status'])

    if where:
        query += ' WHERE ' + ' AND '.join(where)

    sort_map = {
        'date_desc': 'l.date_issued DESC',
        'date_asc': 'l.date_issued ASC',
        'amount_desc': 'l.amount DESC',
        'amount_asc': 'l.amount ASC',
        'outstanding_desc': 'l.outstanding DESC',
        'outstanding_asc': 'l.outstanding ASC',
        'member_asc': 'm.first_name ASC, m.last_name ASC',
        'member_desc': 'm.first_name DESC, m.last_name DESC'
    }
    query += ' ORDER BY ' + sort_map.get(filters['sort'], 'l.date_issued DESC')

    loans = db.execute_query(query, tuple(params)) or []

    total_stats = db.execute_query("SELECT COUNT(*) as count, COALESCE(SUM(amount),0) as total, COALESCE(SUM(outstanding),0) as outstanding FROM Loan", fetch_one=True) or {'count':0,'total':0,'outstanding':0}
    filtered_total = sum(float(row['outstanding'] or 0) for row in loans)

    years_rows = db.execute_query("SELECT DISTINCT strftime('%Y', date_issued) as year FROM Loan ORDER BY year DESC") or []
    years = [r['year'] for r in years_rows]

    # Analytics: monthly loans issued and repayments for selected year
    analytics_year = filters['year'] or str(date.today().year)
    loans_monthly = db.execute_query('''
        SELECT SUBSTR(date_issued,1,7) as month, COUNT(*) as count, SUM(amount) as total
        FROM Loan WHERE SUBSTR(date_issued,1,4) = ? GROUP BY month ORDER BY month
    ''', (analytics_year,)) or []

    repayments_monthly = db.execute_query('''
        SELECT SUBSTR(r.date,1,7) as month, COUNT(r.repayment_id) as count, SUM(r.amount) as total
        FROM Repayment r JOIN Loan l ON r.loan_id = l.loan_id
        WHERE SUBSTR(r.date,1,4) = ? GROUP BY month ORDER BY month
    ''', (analytics_year,)) or []

    # Build month labels and totals for chart (12 months)
    months = []
    totals_loans = []
    totals_repayments = []
    from_year = int(analytics_year)
    for m in range(1,13):
        label = f"{from_year}-{m:02d}"
        months.append(label)
        lm = next((r for r in loans_monthly if r['month'] == label), None)
        rm = next((r for r in repayments_monthly if r['month'] == label), None)
        totals_loans.append(float(lm['total']) if lm and lm['total'] else 0)
        totals_repayments.append(float(rm['total']) if rm and rm['total'] else 0)

    # CSV export support
    if request.args.get('export') == 'csv':
        si = io.StringIO()
        writer = csv.writer(si)
        writer.writerow(['Member ID', 'Member Name', 'Principal (amount_taken)', 'Total Amount', 'Outstanding', 'Status', 'Date Issued', 'Due Date', 'Purpose'])
        for l in loans:
            writer.writerow([
                l.get('member_code'),
                f"{l.get('first_name','')} {l.get('last_name','')}",
                l.get('amount_taken') if l.get('amount_taken') is not None else '',
                l.get('amount'),
                l.get('outstanding'),
                l.get('status'),
                l.get('date_issued'),
                l.get('due_date'),
                l.get('purpose') or ''
            ])
        output = make_response(si.getvalue())
        output.headers['Content-Disposition'] = f'attachment; filename=loans_{analytics_year}.csv'
        output.headers['Content-Type'] = 'text/csv'
        return output

    return render_template('admin_loan_records.html', loans=loans, total_stats=total_stats, filtered_total=filtered_total, filters=filters, years=years, chart_months=months, chart_loans=totals_loans, chart_repayments=totals_repayments, analytics_year=analytics_year)


@app.route('/admin/loan_repayments/<int:loan_id>')
def loan_repayments(loan_id):
    """Show repayment records for a loan"""
    if 'user_id' not in session or session['role'] not in ['chairperson', 'treasurer', 'secretary']:
        flash('Unauthorized', 'danger')
        return redirect(url_for('dashboard'))

    loan = db.execute_query('''
        SELECT l.*, m.first_name, m.last_name
        FROM Loan l JOIN Member m ON l.member_id = m.member_id
        WHERE l.loan_id = ?
    ''', (loan_id,), fetch_one=True)

    if not loan:
        flash('Loan not found', 'danger')
        return redirect(url_for('admin_loan_records'))

    repayments = db.execute_query('SELECT * FROM Repayment WHERE loan_id = ? ORDER BY date DESC', (loan_id,)) or []

    return render_template('loan_repayments.html', loan=loan, repayments=repayments)


@app.route('/admin/edit_repayment/<int:repayment_id>', methods=['GET', 'POST'])
def edit_repayment(repayment_id):
    """Edit a repayment record and adjust loan outstanding accordingly"""
    if 'user_id' not in session or session['role'] not in ['chairperson', 'treasurer', 'secretary']:
        flash('Unauthorized', 'danger')
        return redirect(url_for('dashboard'))

    repayment = db.execute_query('''
        SELECT r.*, l.member_id, m.first_name, m.last_name
        FROM Repayment r
        JOIN Loan l ON r.loan_id = l.loan_id
        JOIN Member m ON l.member_id = m.member_id
        WHERE r.repayment_id = ?
    ''', (repayment_id,), fetch_one=True)

    if not repayment:
        flash('Repayment record not found', 'danger')
        return redirect(url_for('admin_loan_records'))

    if request.method == 'POST':
        try:
            new_amount = float(request.form['amount'])
            new_date = request.form['date']
            receipt_no = request.form.get('receipt_no')
            description = request.form.get('description', '')

            old_amount = float(repayment['amount'])

            # Update repayment
            db.execute_query('''
                UPDATE Repayment SET amount = ?, date = ?, receipt_no = ?, description = ? WHERE repayment_id = ?
            ''', (new_amount, new_date, receipt_no, description, repayment_id))

            # Adjust loan outstanding: increase by (old - new)
            diff = old_amount - new_amount
            if diff != 0:
                db.execute_query('''
                    UPDATE Loan SET outstanding = outstanding + ? WHERE loan_id = ?
                ''', (diff, repayment['loan_id']))

            db.log_audit(session['user_id'], 'REPAYMENT_EDITED', f'Edited repayment {repayment_id} for loan {repayment["loan_id"]}', new_amount)
            flash('✅ Repayment updated', 'success')
            return redirect(url_for('loan_repayments', loan_id=repayment['loan_id']))
        except Exception as e:
            flash(f'❌ Error updating repayment: {e}', 'danger')
            return redirect(url_for('edit_repayment', repayment_id=repayment_id))

    return render_template('edit_repayment.html', repayment=repayment)


@app.route('/admin/savings-analytics', methods=['GET', 'POST'])
def savings_analytics():
    """Admin dashboard for savings analytics with monthly/yearly summaries and filters"""
    if 'user_id' not in session or session['role'] not in ['chairperson', 'treasurer', 'secretary']:
        flash('Unauthorized', 'danger')
        return redirect(url_for('dashboard'))
    
    # Get filter parameters
    filter_year = request.args.get('year', '')
    filter_month = request.args.get('month', '')
    filter_member = request.args.get('member_id', '').strip()
    summary_type = request.args.get('summary_type', 'monthly')  # monthly, yearly, member
    
    analytics = {}
    
    # Get all unique years in the database
    years_result = db.execute_query(
        "SELECT DISTINCT SUBSTR(date, 1, 4) as year FROM Savings WHERE status = 'approved' ORDER BY year DESC"
    ) or []
    analytics['available_years'] = [row['year'] for row in years_result]
    
    # Get all members for dropdown filter
    members_result = db.execute_query(
        "SELECT member_id, first_name, last_name FROM Member WHERE status = 'active' ORDER BY first_name"
    ) or []
    analytics['members'] = members_result
    
    # Monthly savings summary (current year or filtered)
    year_filter = filter_year if filter_year else datetime.now().strftime('%Y')
    monthly_query = '''
        SELECT 
            SUBSTR(date, 1, 7) as month,
            COUNT(*) as count,
            SUM(amount) as total
        FROM Savings
        WHERE status = 'approved'
        AND SUBSTR(date, 1, 4) = ?
    '''
    params = [year_filter]
    
    if filter_member:
        monthly_query += " AND member_id = ?"
        params.append(filter_member)
    
    monthly_query += " GROUP BY month ORDER BY month"
    analytics['monthly_summary'] = db.execute_query(monthly_query, params) or []
    
    # Yearly savings summary
    yearly_query = '''
        SELECT 
            SUBSTR(date, 1, 4) as year,
            COUNT(*) as count,
            SUM(amount) as total
        FROM Savings
        WHERE status = 'approved'
    '''
    if filter_member:
        yearly_query += " AND member_id = ?"
        yearly_params = [filter_member]
    else:
        yearly_params = []
    
    yearly_query += " GROUP BY year ORDER BY year DESC"
    analytics['yearly_summary'] = db.execute_query(yearly_query, yearly_params) or []
    
    # Total savings per member (all time)
    member_query = '''
        SELECT 
            m.member_id,
            m.first_name || ' ' || m.last_name as full_name,
            COUNT(*) as count,
            SUM(s.amount) as total
        FROM Savings s
        JOIN Member m ON s.member_id = m.member_id
        WHERE s.status = 'approved'
    '''
    member_params = []
    if filter_year:
        member_query += " AND SUBSTR(s.date, 1, 4) = ?"
        member_params.append(filter_year)
    
    member_query += " GROUP BY m.member_id ORDER BY total DESC"
    analytics['member_summary'] = db.execute_query(member_query, member_params) or []
    
    # Top contributing months across all time
    top_months_query = '''
        SELECT 
            SUBSTR(date, 1, 7) as month,
            COUNT(*) as count,
            SUM(amount) as total
        FROM Savings
        WHERE status = 'approved'
    '''
    if filter_member:
        top_months_query += " AND member_id = ?"
        top_month_params = [filter_member]
    else:
        top_month_params = []
    
    top_months_query += " GROUP BY month ORDER BY total DESC LIMIT 12"
    analytics['top_months'] = db.execute_query(top_months_query, top_month_params) or []
    
    # Month-over-month growth (for a specific member if selected)
    if filter_member:
        mom_query = '''
            SELECT 
                SUBSTR(date, 1, 7) as month,
                COUNT(*) as count,
                SUM(amount) as total
            FROM Savings
            WHERE status = 'approved' AND member_id = ?
            GROUP BY month
            ORDER BY month
        '''
        analytics['member_monthly'] = db.execute_query(mom_query, [filter_member]) or []
    
    # Overall statistics
    total_query = "SELECT COUNT(*) as count, SUM(amount) as total FROM Savings WHERE status = 'approved'"
    total_params = []
    if filter_year:
        total_query += " AND SUBSTR(date, 1, 4) = ?"
        total_params.append(filter_year)
    if filter_member:
        total_query += " AND member_id = ?"
        total_params.append(filter_member)
    
    total_stats = db.execute_query(total_query, total_params, fetch_one=True)
    analytics['total_count'] = total_stats['count'] if total_stats and total_stats['count'] else 0
    analytics['total_amount'] = total_stats['total'] if total_stats and total_stats['total'] else 0
    analytics['average_amount'] = analytics['total_amount'] / analytics['total_count'] if analytics['total_count'] > 0 else 0
    
    # Set selected filters in template
    analytics['filter_year'] = filter_year
    analytics['filter_month'] = filter_month
    analytics['filter_member'] = filter_member
    analytics['summary_type'] = summary_type
    
    return render_template('admin_savings_analytics.html', analytics=analytics)


@app.route('/admin/audit-history')
def audit_history():
    if 'user_id' not in session or session['role'] not in ['chairperson', 'treasurer', 'secretary']:
        flash('Unauthorized', 'danger')
        return redirect(url_for('dashboard'))

    filters = {
        'member_id': request.args.get('member_id', '').strip(),
        'action': request.args.get('action', '').strip()
    }

    query = '''
        SELECT al.*, m.first_name, m.last_name
        FROM Audit_Log al
        LEFT JOIN Member m ON al.member_id = m.member_id
        WHERE al.action != 'LOGIN'
    '''
    params = []

    if filters['member_id']:
        query += ' AND al.member_id = ?'
        params.append(filters['member_id'])

    if filters['action']:
        query += ' AND al.action LIKE ?'
        params.append(f"%{filters['action']}%")

    query += ' ORDER BY al.date DESC, al.log_id DESC LIMIT 250'

    logs = db.execute_query(query, tuple(params)) or []
    return render_template('audit_history.html', logs=logs, filters=filters)


# ==================== WITHDRAWALS ====================

@app.route('/request-withdrawal', methods=['GET', 'POST'])
def request_withdrawal():
    """Signatory initiates withdrawal request"""
    if 'user_id' not in session or session['role'] not in ['chairperson', 'treasurer', 'secretary']:
        flash('Only signatories can request withdrawals', 'danger')
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        amount = float(request.form['amount'])
        reason = request.form['reason']
        
        query = '''
            INSERT INTO Withdrawal_Request (requested_by_id, amount, reason, request_date, status)
            VALUES (?, ?, ?, ?, 'pending')
        '''
        withdrawal_id = db.execute_query(query, (session['user_id'], amount, reason, datetime.now()))
        
        db.log_audit(session['user_id'], 'WITHDRAWAL_REQUEST', f'Requested UGX {amount:,.2f}', amount)
        flash('Withdrawal request submitted for approval', 'success')
        return redirect(url_for('dashboard'))
    
    return render_template('withdrawal_request.html')


@app.route('/withdrawal-approvals')
def withdrawal_approvals():
    """Show pending withdrawal approvals"""
    if 'user_id' not in session or session['role'] not in ['chairperson', 'treasurer', 'secretary']:
        flash('Unauthorized', 'danger')
        return redirect(url_for('dashboard'))
    
    query = '''
        SELECT w.*, m.first_name, m.last_name,
               (SELECT COUNT(*) FROM Withdrawal_Approval WHERE withdrawal_id = w.withdrawal_id AND status = 'approved') as approvals
        FROM Withdrawal_Request w
        JOIN Member m ON w.requested_by_id = m.member_id
        WHERE w.status IN ('pending', 'partially_approved')
        AND w.withdrawal_id NOT IN (
            SELECT withdrawal_id FROM Withdrawal_Approval WHERE approver_id = ?
        )
        AND w.requested_by_id != ?
        ORDER BY w.request_date ASC
    '''
    pending = db.execute_query(query, (session['user_id'], session['user_id'])) or []
    
    return render_template('withdrawal_approvals.html', pending=pending)


@app.route('/review-withdrawal/<int:withdrawal_id>', methods=['GET', 'POST'])
def review_withdrawal(withdrawal_id):
    """Review withdrawal request"""
    if 'user_id' not in session or session['role'] not in ['chairperson', 'treasurer', 'secretary']:
        flash('Unauthorized', 'danger')
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        decision = request.form['decision']
        reason = request.form.get('rejection_reason') if decision == 'reject' else None
        
        order = {'chairperson': 1, 'treasurer': 2, 'secretary': 3}[session['role']]
        
        approval_query = '''
            INSERT INTO Withdrawal_Approval (withdrawal_id, approver_id, approval_date, status, rejection_reason, approval_order)
            VALUES (?, ?, ?, ?, ?, ?)
        '''
        db.execute_query(approval_query, (withdrawal_id, session['user_id'], datetime.now(), decision, reason, order))
        
        if decision == 'reject':
            db.execute_query("UPDATE Withdrawal_Request SET status = 'rejected' WHERE withdrawal_id = ?", (withdrawal_id,))
            flash('Withdrawal rejected', 'warning')
        else:
            count_query = "SELECT COUNT(*) as count FROM Withdrawal_Approval WHERE withdrawal_id = ? AND status = 'approved'"
            approvals = db.execute_query(count_query, (withdrawal_id,), fetch_one=True)['count'] or 0
            
            if approvals >= 2:
                db.execute_query("UPDATE Withdrawal_Request SET status = 'fully_approved' WHERE withdrawal_id = ?", (withdrawal_id,))
                flash('Withdrawal fully approved!', 'success')
            else:
                db.execute_query("UPDATE Withdrawal_Request SET status = 'partially_approved' WHERE withdrawal_id = ?", (withdrawal_id,))
                flash(f'Approval recorded ({approvals}/2 approvals)', 'success')
        
        db.log_audit(session['user_id'], f'WITHDRAWAL_{decision.upper()}', f'Withdrawal {withdrawal_id} {decision}ed')
        return redirect(url_for('withdrawal_approvals'))
    
    query = '''
        SELECT w.*, m.first_name, m.last_name
        FROM Withdrawal_Request w
        JOIN Member m ON w.requested_by_id = m.member_id
        WHERE w.withdrawal_id = ?
    '''
    withdrawal = db.execute_query(query, (withdrawal_id,), fetch_one=True)
    
    return render_template('review_withdrawal.html', withdrawal=withdrawal)


# ==================== ADMIN PASSWORD VERIFICATION ====================

@app.route('/admin/verify-password', methods=['POST'])
def admin_verify_password():
    """Verify admin password for sensitive operations"""
    if 'user_id' not in session or session['role'] not in ['chairperson', 'treasurer', 'secretary']:
        return jsonify({'success': False, 'message': 'Unauthorized'}), 403
    
    data = request.get_json()
    password = data.get('password')
    
    if not password:
        return jsonify({'success': False, 'message': 'Password required'}), 400
    
    # Get user's stored password hash
    user = db.execute_query("SELECT password_hash FROM Member WHERE member_id = ?", (session['user_id'],), fetch_one=True)
    
    if user and check_password_hash(user['password_hash'], password):
        return jsonify({'success': True})
    else:
        return jsonify({'success': False, 'message': 'Incorrect password'}), 401


# ==================== ADMIN EDIT TRANSACTION ====================

@app.route('/admin/edit-transaction', methods=['GET', 'POST'])
def admin_edit_transaction():
    """Treasurer initiates transaction edit - requires signatory approval"""
    if 'user_id' not in session or session['role'] != 'treasurer':
        flash('Only the treasurer can initiate transaction edits', 'danger')
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        transaction_type = request.form.get('transaction_type')
        transaction_id = request.form.get('transaction_id')
        reason = request.form.get('reason', 'No reason provided')
        
        if transaction_type == 'savings':
            savings = db.execute_query(
                "SELECT * FROM Savings WHERE savings_id = ?",
                (transaction_id,),
                fetch_one=True
            )
            if not savings:
                flash('Savings record not found', 'danger')
                return redirect(url_for('admin_edit_transaction'))
            
            new_amount = float(request.form['amount'])
            new_date = request.form['date']
            
            # Create edit request
            query = '''
                INSERT INTO Transaction_Edit 
                (initiated_by, transaction_type, transaction_id, original_amount, new_amount, 
                 original_date, new_date, reason, initiated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            '''
            edit_id = db.execute_query(query, 
                (session['user_id'], transaction_type, transaction_id, 
                 savings['amount'], new_amount, savings['date'], new_date, reason, datetime.now()))
            
            db.log_audit(session['user_id'], 'EDIT_REQUEST', f'Edit request for savings ID {transaction_id}')
            flash('✅ Edit request submitted for signatory approval', 'success')
            
        elif transaction_type == 'expense':
            expense = db.execute_query(
                "SELECT * FROM Expense WHERE expense_id = ?",
                (transaction_id,),
                fetch_one=True
            )
            if not expense:
                flash('Expense record not found', 'danger')
                return redirect(url_for('admin_edit_transaction'))
            
            new_amount = float(request.form['amount'])
            new_date = request.form['date']
            
            # Create edit request
            query = '''
                INSERT INTO Transaction_Edit 
                (initiated_by, transaction_type, transaction_id, original_amount, new_amount, 
                 original_date, new_date, reason, initiated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            '''
            edit_id = db.execute_query(query,
                (session['user_id'], transaction_type, transaction_id,
                 expense['amount'], new_amount, expense['date'], new_date, reason, datetime.now()))
            
            db.log_audit(session['user_id'], 'EDIT_REQUEST', f'Edit request for expense ID {transaction_id}')
            flash('✅ Edit request submitted for signatory approval', 'success')
            
        elif transaction_type == 'repayment':
            repayment = db.execute_query(
                "SELECT * FROM Repayment WHERE repayment_id = ?",
                (transaction_id,),
                fetch_one=True
            )
            if not repayment:
                flash('Repayment record not found', 'danger')
                return redirect(url_for('admin_edit_transaction'))
            
            new_amount = float(request.form['amount'])
            new_date = request.form['date']
            
            # Create edit request
            query = '''
                INSERT INTO Transaction_Edit 
                (initiated_by, transaction_type, transaction_id, original_amount, new_amount, 
                 original_date, new_date, reason, initiated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            '''
            edit_id = db.execute_query(query,
                (session['user_id'], transaction_type, transaction_id,
                 repayment['amount'], new_amount, repayment['date'], new_date, reason, datetime.now()))
            
            db.log_audit(session['user_id'], 'EDIT_REQUEST', f'Edit request for repayment ID {transaction_id}')
            flash('✅ Edit request submitted for signatory approval', 'success')
        
        return redirect(url_for('admin_edit_transaction'))
    
    # Get all transactions for display
    transactions = []
    
    # Get savings transactions
    savings = db.execute_query('''
        SELECT s.savings_id as id, s.amount, s.date, s.description, s.status,
               m.first_name, m.last_name, 'savings' as type
        FROM Savings s
        JOIN Member m ON s.member_id = m.member_id
        ORDER BY s.date DESC LIMIT 50
    ''')
    if savings:
        transactions.extend(savings)
    
    # Get expenses
    expenses = db.execute_query('''
        SELECT e.expense_id as id, e.amount, e.date, e.category, e.description,
               m.first_name, m.last_name, 'expense' as type
        FROM Expense e
        JOIN Member m ON e.paid_by = m.member_id
        ORDER BY e.date DESC LIMIT 50
    ''')
    if expenses:
        transactions.extend(expenses)
    
    # Get repayments
    repayments = db.execute_query('''
        SELECT r.repayment_id as id, r.amount, r.date, r.receipt_no, r.description,
               m.first_name, m.last_name, 'repayment' as type
        FROM Repayment r
        JOIN Loan l ON r.loan_id = l.loan_id
        JOIN Member m ON l.member_id = m.member_id
        ORDER BY r.date DESC LIMIT 50
    ''')
    if repayments:
        transactions.extend(repayments)
    
    # Sort all transactions by date
    transactions.sort(key=lambda x: x['date'], reverse=True)
    
    return render_template('admin_edit_transaction.html', transactions=transactions)


# ==================== TRANSACTION EDIT APPROVALS ====================

@app.route('/admin/approve-edits', methods=['GET', 'POST'])
def approve_transaction_edits():
    """Signatories approve transaction edits"""
    if 'user_id' not in session or session['role'] not in ['chairperson', 'secretary']:
        flash('Only chairperson and secretary can approve edits', 'danger')
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        edit_id = request.form.get('edit_id')
        decision = request.form.get('decision')  # 'approve' or 'reject'
        comments = request.form.get('comments', '')
        
        # Check if already approved by this user
        existing = db.execute_query('''
            SELECT * FROM Transaction_Edit_Approval 
            WHERE edit_id = ? AND approver_id = ?
        ''', (edit_id, session['user_id']), fetch_one=True)
        
        if existing:
            flash('❌ You have already voted on this edit request', 'warning')
            return redirect(url_for('approve_transaction_edits'))
        
        # Record the decision
        db.execute_query('''
            INSERT INTO Transaction_Edit_Approval 
            (edit_id, approver_id, decision, comments, approval_date)
            VALUES (?, ?, ?, ?, ?)
        ''', (edit_id, session['user_id'], decision, comments, datetime.now()))
        
        # Check if we have 2 approvals now
        approvals = db.execute_query('''
            SELECT COUNT(*) as count FROM Transaction_Edit_Approval 
            WHERE edit_id = ? AND decision = 'approve'
        ''', (edit_id,), fetch_one=True)
        
        if approvals['count'] >= 2:
            # Apply the edit
            edit = db.execute_query('SELECT * FROM Transaction_Edit WHERE edit_id = ?', (edit_id,), fetch_one=True)
            
            if edit['transaction_type'] == 'savings':
                db.execute_query('''
                    UPDATE Savings 
                    SET amount = ?, date = ? 
                    WHERE savings_id = ?
                ''', (edit['new_amount'], edit['new_date'], edit['transaction_id']))
            elif edit['transaction_type'] == 'expense':
                db.execute_query('''
                    UPDATE Expense 
                    SET amount = ?, date = ? 
                    WHERE expense_id = ?
                ''', (edit['new_amount'], edit['new_date'], edit['transaction_id']))
            elif edit['transaction_type'] == 'repayment':
                db.execute_query('''
                    UPDATE Repayment 
                    SET amount = ?, date = ? 
                    WHERE repayment_id = ?
                ''', (edit['new_amount'], edit['new_date'], edit['transaction_id']))
            
            # Mark edit as completed
            db.execute_query('UPDATE Transaction_Edit SET status = ?, completed_at = ? WHERE edit_id = ?',
                           ('approved', datetime.now(), edit_id))
            
            db.log_audit(session['user_id'], 'EDIT_APPROVED', f'Transaction edit {edit_id} approved and applied')
            flash(f'✅ Edit approved! {edit["transaction_type"].title()} has been updated', 'success')
        else:
            flash(f'✅ Your vote recorded. Waiting for 2nd signatory approval (1/2)', 'info')
        
        return redirect(url_for('approve_transaction_edits'))
    
    # Get pending edit requests
    edits = db.execute_query('''
        SELECT e.*, m.first_name, m.last_name,
               (SELECT COUNT(*) FROM Transaction_Edit_Approval WHERE edit_id = e.edit_id) as approval_count,
               (SELECT COUNT(*) FROM Transaction_Edit_Approval 
                WHERE edit_id = e.edit_id AND decision = 'approve') as approve_count
        FROM Transaction_Edit e
        JOIN Member m ON e.initiated_by = m.member_id
        WHERE e.status = 'pending'
        ORDER BY e.initiated_at DESC
    ''')
    
    return render_template('approve_edits.html', edits=edits)


# ==================== MEMBER SEARCH & DETAILS FOR ADMIN ====================

@app.route('/admin/search-member', methods=['GET', 'POST'])
def search_member():
    """Admin search for member by ID, name, or email"""
    if 'user_id' not in session or session['role'] not in ['chairperson', 'treasurer', 'secretary']:
        flash('Unauthorized', 'danger')
        return redirect(url_for('dashboard'))
    
    results = []
    search_query = ''
    
    if request.method == 'POST':
        search_query = request.form.get('search_query', '').strip()
        
        if search_query:
            # Search by member ID, name, or email
            query = '''
                SELECT member_id, first_name, last_name, email, phone, role, status, date_joined
                FROM Member
                WHERE member_id LIKE ? OR first_name LIKE ? OR last_name LIKE ? OR email LIKE ?
                ORDER BY first_name, last_name
            '''
            search_term = f'%{search_query}%'
            results = db.execute_query(query, (search_term, search_term, search_term, search_term))
    
    return render_template('search_member.html', results=results, search_query=search_query)


@app.route('/admin/member-details/<member_id>')
def member_details(member_id):
    """Admin view member's detailed account information"""
    if 'user_id' not in session or session['role'] not in ['chairperson', 'treasurer', 'secretary']:
        flash('Unauthorized', 'danger')
        return redirect(url_for('dashboard'))
    
    # Get member info (without password)
    member = db.execute_query('''
        SELECT member_id, first_name, last_name, email, phone, role, status, date_joined, joining_fee_paid
        FROM Member WHERE member_id = ?
    ''', (member_id,), fetch_one=True)
    
    if not member:
        flash('Member not found', 'danger')
        return redirect(url_for('search_member'))
    
    # Get all savings
    savings = db.execute_query('''
        SELECT * FROM Savings WHERE member_id = ? ORDER BY date DESC
    ''', (member_id,))
    
    # Get all loans
    loans = db.execute_query('''
        SELECT * FROM Loan WHERE member_id = ? ORDER BY date_issued DESC
    ''', (member_id,))
    
    # Get all fees
    fees = db.execute_query('''
        SELECT * FROM Fee WHERE member_id = ? ORDER BY date_paid DESC
    ''', (member_id,))
    
    # Get all fines
    fines = db.execute_query('''
        SELECT * FROM Fines WHERE member_id = ? ORDER BY date_paid DESC
    ''', (member_id,))
    
    # Get withdrawal requests
    withdrawals = db.execute_query('''
        SELECT * FROM Withdrawal_Request WHERE requested_by_id = ? ORDER BY request_date DESC
    ''', (member_id,))
    
    # Calculate totals
    approved_savings = db.execute_query('''
        SELECT SUM(amount) as total FROM Savings WHERE member_id = ? AND status = 'approved'
    ''', (member_id,), fetch_one=True)
    
    total_approved = approved_savings['total'] if approved_savings and approved_savings['total'] else 0
    
    outstanding_loans = db.execute_query('''
        SELECT SUM(outstanding) as total FROM Loan WHERE member_id = ? AND outstanding > 0
    ''', (member_id,), fetch_one=True)
    
    total_active_loans = outstanding_loans['total'] if outstanding_loans and outstanding_loans['total'] else 0
    loan_eligibility = 0 if total_active_loans > 0 else total_approved * 0.7
    
    return render_template('member_details.html', 
                         member=member, 
                         savings=savings,
                         loans=loans,
                         fees=fees,
                         fines=fines,
                         withdrawals=withdrawals,
                         total_approved=total_approved,
                         total_active_loans=total_active_loans,
                         loan_eligibility=loan_eligibility)


# ==================== ADMIN EDIT FUNCTIONS ====================

@app.route('/admin/delete_savings/<int:savings_id>', methods=['POST'])
def delete_savings(savings_id):
    """Admin delete savings record"""
    if 'user_id' not in session or session['role'] not in ['chairperson', 'treasurer', 'secretary']:
        flash('Unauthorized', 'danger')
        return redirect(url_for('dashboard'))
    
    savings = db.execute_query('SELECT * FROM Savings WHERE savings_id = ?', (savings_id,), fetch_one=True)
    if not savings:
        flash('Savings record not found', 'danger')
        return redirect(url_for('view_member_status'))
    
    db.execute_query('DELETE FROM Savings WHERE savings_id = ?', (savings_id,))
    db.refresh_club_total_savings()
    db.log_audit(session['user_id'], 'SAVINGS_DELETED', f'Deleted savings entry {savings_id} for member {savings["member_id"]}: {savings["description"]}', savings['amount'])
    flash('Savings record removed successfully', 'success')
    return redirect(url_for('member_details', member_id=savings['member_id']))


@app.route('/admin/expense-records')
def admin_expense_records():

    if 'user_id' not in session:
        flash('Please login first', 'danger')
        return redirect(url_for('login'))

    expenses = db.execute_query("""
        SELECT *
        FROM Expenses
        ORDER BY expense_date DESC
    """, fetch_all=True)

    return render_template(
        'admin_expense_records.html',
        expenses=expenses
    )

@app.route('/admin/edit_savings/<int:savings_id>', methods=['GET', 'POST'])
def edit_savings(savings_id):
    """Admin edit savings record"""
    if 'user_id' not in session or session['role'] not in ['chairperson', 'treasurer', 'secretary']:
        flash('Unauthorized', 'danger')
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        amount = float(request.form['amount'])
        date = request.form['date']
        description = request.form['description'].strip()
        description = description or 'Savings contribution'
        
        if 'saving' not in description.lower():
            flash('Description must include the word "saving" to keep account entries correct.', 'danger')
            return redirect(url_for('edit_savings', savings_id=savings_id))
        
        old_savings = db.execute_query('SELECT * FROM Savings WHERE savings_id = ?', (savings_id,), fetch_one=True)
        if not old_savings:
            flash('Savings record not found', 'danger')
            return redirect(url_for('view_member_status'))
        
        db.execute_query('''
            UPDATE Savings SET amount = ?, date = ?, description = ? WHERE savings_id = ?
        ''', (amount, date, description, savings_id))
        
        if old_savings['status'] == 'approved':
            db.refresh_club_total_savings()
        
        db.log_audit(
            session['user_id'],
            'SAVINGS_EDITED',
            f'Edited savings {savings_id} for member {old_savings["member_id"]}: {old_savings["amount"]} -> {amount}, description updated.',
            amount
        )
        flash('Savings record updated successfully', 'success')
        return redirect(url_for('member_details', member_id=request.form['member_id']))
    
    savings = db.execute_query('SELECT * FROM Savings WHERE savings_id = ?', (savings_id,), fetch_one=True)
    if not savings:
        flash('Savings record not found', 'danger')
        return redirect(url_for('view_member_status'))
    
    return render_template('edit_savings.html', savings=savings)

@app.route('/admin/edit_fine/<int:fine_id>', methods=['GET', 'POST'])
def edit_fine(fine_id):
    """Admin edit fine record"""
    if 'user_id' not in session or session['role'] not in ['chairperson', 'treasurer', 'secretary']:
        flash('Unauthorized', 'danger')
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        amount = request.form['amount']
        date_paid = request.form['date_paid']
        description = request.form['description']
        
        db.execute_query('''
            UPDATE Fines SET amount = ?, date_paid = ?, description = ? WHERE fine_id = ?
        ''', (amount, date_paid, description, fine_id))
        
        flash('Fine record updated successfully', 'success')
        return redirect(url_for('member_details', member_id=request.form['member_id']))
    
    fine = db.execute_query('SELECT * FROM Fines WHERE fine_id = ?', (fine_id,), fetch_one=True)
    if not fine:
        flash('Fine record not found', 'danger')
        return redirect(url_for('view_member_status'))
    
    return render_template('edit_fine.html', fine=fine)

@app.route('/admin/edit_loan/<int:loan_id>', methods=['GET', 'POST'])
def edit_loan(loan_id):
    """Admin edit loan record"""

    # =========================
    # AUTHORIZATION
    # =========================
    if 'user_id' not in session or session['role'] not in [
        'chairperson',
        'treasurer',
        'secretary'
    ]:
        flash('Unauthorized', 'danger')
        return redirect(url_for('dashboard'))

    # =========================
    # GET LOAN
    # =========================
    loan = db.execute_query(
        'SELECT * FROM Loan WHERE loan_id = ?',
        (loan_id,),
        fetch_one=True
    )

    if not loan:
        flash('Loan record not found', 'danger')
        return redirect(url_for('view_member_status'))

    # =========================
    # HANDLE POST
    # =========================
    if request.method == 'POST':

        try:

            # =========================
            # FORM VALUES
            # =========================
            amount = float(request.form.get('amount', 0))

            outstanding = float(
                request.form.get('outstanding', 0)
            )

            interest_rate = float(
                request.form.get('interest_rate', 10)
            )

            penalty_rate = float(
                request.form.get('penalty_rate', 5)
            )

            due_date = request.form.get('due_date')

            date_issued = request.form.get('date_issued')

            status = request.form.get('status', 'active')

            purpose = request.form.get(
                'purpose',
                ''
            ).strip()

            amount_taken = request.form.get('amount_taken')
            if amount_taken:
                try:
                    amount_taken = float(amount_taken)
                except (ValueError, TypeError):
                    amount_taken = None

            # =========================
            # VALIDATION
            # =========================
            if amount <= 0:
                flash(
                    '❌ Loan amount must be greater than zero',
                    'danger'
                )
                return redirect(
                    url_for(
                        'edit_loan',
                        loan_id=loan_id
                    )
                )

            if outstanding < 0:
                flash(
                    '❌ Outstanding balance cannot be negative',
                    'danger'
                )
                return redirect(
                    url_for(
                        'edit_loan',
                        loan_id=loan_id
                    )
                )

            # Allow same day or future due date
            if due_date < date_issued:
                flash(
                    '❌ Due date cannot be before issue date',
                    'danger'
                )
                return redirect(
                    url_for(
                        'edit_loan',
                        loan_id=loan_id
                    )
                )

            # =========================
            # UPDATE LOAN
            # =========================
            db.execute_query('''
                UPDATE Loan
                SET
                    amount = ?,
                    amount_taken = ?,
                    interest_rate = ?,
                    penalty_rate = ?,
                    outstanding = ?,
                    due_date = ?,
                    date_issued = ?,
                    status = ?,
                    purpose = ?
                WHERE loan_id = ?
            ''', (
                amount,
                amount_taken,
                interest_rate,
                penalty_rate,
                outstanding,
                due_date,
                date_issued,
                status,
                purpose,
                loan_id
            ))

            # =========================
            # CLUB ACCOUNT ADJUSTMENTS
            # =========================
            disbursed_statuses = [
                'active',
                'fully_approved',
                'cleared',
                'overdue'
            ]

            old_amount = float(loan['amount'])

            if (
                loan['status'] not in disbursed_statuses
                and status in disbursed_statuses
            ):

                update_club_account_disbursement(amount)

            elif (
                loan['status'] in disbursed_statuses
                and status in disbursed_statuses
            ):

                modifier = amount - old_amount

                if modifier != 0:

                    db.execute_query('''
                        UPDATE Club_Account
                        SET
                            total_savings = total_savings - ?,
                            total_loans_issued = total_loans_issued + ?,
                            last_updated = datetime('now')
                    ''', (
                        modifier,
                        modifier
                    ))

            elif (
                loan['status'] in disbursed_statuses
                and status not in disbursed_statuses
            ):

                db.execute_query('''
                    UPDATE Club_Account
                    SET
                        total_savings = total_savings + ?,
                        total_loans_issued = total_loans_issued - ?,
                        last_updated = datetime('now')
                ''', (
                    old_amount,
                    old_amount
                ))

            # =========================
            # AUDIT LOG
            # =========================
            db.log_audit(
                session['user_id'],
                'LOAN_EDITED',
                f'Edited loan {loan_id}',
                amount
            )

            flash(
                '✅ Loan record updated successfully',
                'success'
            )

            return redirect(
                url_for(
                    'member_details',
                    member_id=loan['member_id']
                )
            )

        except Exception as e:

            flash(
                f'❌ Error updating loan: {str(e)}',
                'danger'
            )

            return redirect(
                url_for(
                    'edit_loan',
                    loan_id=loan_id
                )
            )

    # =========================
    # SHOW PAGE
    # =========================
    return render_template(
        'edit_loan.html',
        loan=loan,
        member_id=loan['member_id']
    )

@app.route('/admin/add_loan/<member_id>', methods=['GET', 'POST'])
def add_loan(member_id):
    """Admin manually add a loan for a member"""
    if 'user_id' not in session or session['role'] not in ['chairperson', 'treasurer', 'secretary']:
        flash('Unauthorized', 'danger')
        return redirect(url_for('dashboard'))
    
    # Verify member exists
    member = db.execute_query('SELECT member_id, first_name, last_name FROM Member WHERE member_id = ?', (member_id,), fetch_one=True)
    if not member:
        flash('Member not found', 'danger')
        return redirect(url_for('view_member_status'))
    
    if request.method == 'POST':
        amount = float(request.form['amount'])
        amount_taken = float(request.form.get('amount_taken', amount)) or amount
        interest_rate = float(request.form.get('interest_rate', 10.0))
        penalty_rate = float(request.form.get('penalty_rate', 5.0))
        date_issued = request.form['date_issued']  
        purpose = request.form.get('purpose', 'Loan disbursement').strip()
        status = request.form.get('status', 'active')
        preview = request.form.get('preview')
        
        if amount <= 0:
            flash('❌ Loan amount must be greater than zero', 'danger')
            return render_template('add_loan.html', member=member, today=str(date.today()), amount=amount, date_issued=date_issued, purpose=purpose, status=status)

        try:
            date_issued_obj = datetime.strptime(date_issued, '%Y-%m-%d').date()
        except ValueError:
            flash('❌ Invalid issue date format', 'danger')
            return render_template('add_loan.html', member=member, today=str(date.today()), amount=amount, date_issued=date_issued, purpose=purpose, status=status)

        term_days, interest_rate, penalty_rate = get_loan_policy(date_issued_obj)
        due_date_obj = date_issued_obj + timedelta(days=term_days)
        
        # Check for active loans for this member
        active_query = '''
            SELECT COUNT(*) as count FROM Loan 
            WHERE member_id = ? AND status IN ('active', 'pending', 'partially_approved', 'fully_approved')
        '''
        active = db.execute_query(active_query, (member_id,), fetch_one=True)
        
        if active and active['count'] > 0:
            response = request.form.get('force_create')
            if not response:
                flash('⚠️ This member already has an active loan. Do you want to override?', 'warning')
                return render_template('add_loan.html', member=member, today=str(date.today()), 
                                     amount=amount, date_issued=date_issued, due_date=due_date_obj.isoformat(), 
                                     purpose=purpose, status=status, warning=True)
        
        # If preview requested, compute amortization schedule and render
        total_amount = calculate_loan_amount(amount, interest_rate)
        if preview:
            months = max(1, (term_days + 29) // 30)
            monthly = round(total_amount / months, 2)
            schedule = []
            for i in range(months):
                due = (date_issued_obj + timedelta(days=30*(i+1))).isoformat()
                schedule.append({'due_date': due, 'amount': monthly})
            return render_template('add_loan.html', member=member, today=str(date.today()), due_date=due_date_obj.isoformat(), amount=amount, amount_taken=amount_taken, interest_rate=interest_rate, penalty_rate=penalty_rate, purpose=purpose, status=status, schedule=schedule)

        # Create loan with policy-based due date and interest
        
        query = '''
            INSERT INTO Loan (member_id, amount, amount_taken, interest_rate, penalty_rate, date_issued, due_date, status, outstanding, purpose)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        '''
        try:
            loan_id = db.execute_query(query, (member_id, total_amount, amount_taken, interest_rate, penalty_rate, date_issued_obj, due_date_obj, status, total_amount, purpose))
            if status in ['active', 'fully_approved', 'cleared', 'overdue']:
                update_club_account_disbursement(total_amount)
            db.log_audit(session['user_id'], 'LOAN_CREATED_MANUAL', f'Manually created loan {loan_id} for member {member_id}: UGX {amount:,.2f} principal; total repayable UGX {total_amount:,.2f}', total_amount)
            flash(f'✅ Loan created successfully! Loan ID: {loan_id}', 'success')
            return redirect(url_for('member_details', member_id=member_id))
        except Exception as e:
            flash(f'❌ Error creating loan: {str(e)}', 'danger')
    
    default_term_days, interest_rate, penalty_rate = get_loan_policy(date.today())
    default_due_date = (date.today() + timedelta(days=default_term_days)).isoformat()
    return render_template('add_loan.html', member=member, today=str(date.today()), due_date=default_due_date)


@app.route('/admin/record_loan_repayment/<int:loan_id>', methods=['GET', 'POST'])
def record_loan_repayment(loan_id):
    """Record a loan repayment or loan deposit request depending on user role."""
    if 'user_id' not in session:
        return redirect(url_for('login'))

    allowed_roles = ['chairperson', 'treasurer', 'secretary', 'member']
    if session['role'] not in allowed_roles:
        flash('Unauthorized', 'danger')
        return redirect(url_for('dashboard'))

    loan = db.execute_query('''
        SELECT l.*, m.first_name, m.last_name
        FROM Loan l
        JOIN Member m ON l.member_id = m.member_id
        WHERE l.loan_id = ?
    ''', (loan_id,), fetch_one=True)

    if not loan:
        flash('Loan record not found', 'danger')
        return redirect(url_for('view_member_status'))

    if session['role'] == 'member' and loan['member_id'] != session['user_id']:
        flash('Unauthorized', 'danger')
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        amount = float(request.form['amount'])
        repayment_date = request.form['repayment_date']
        payment_type = request.form.get('payment_type', 'partial')
        receipt_no = request.form.get('receipt_no', '').strip()
        description = request.form.get('description', 'Loan repayment').strip()
        transaction_id = request.form.get('transaction_id', '').strip()

        if amount <= 0:
            flash('❌ Repayment amount must be greater than zero', 'danger')
            return redirect(url_for('record_loan_repayment', loan_id=loan_id))

        if amount > loan['outstanding']:
            flash('❌ Repayment amount cannot exceed outstanding loan balance', 'danger')
            return redirect(url_for('record_loan_repayment', loan_id=loan_id))

        if session['role'] == 'member':
            if not transaction_id:
                flash('Transaction ID is required', 'danger')
                return redirect(url_for('record_loan_repayment', loan_id=loan_id))

            existing = db.execute_query('SELECT request_id FROM Loan_Repayment_Request WHERE transaction_id = ?', (transaction_id,), fetch_one=True)
            if existing:
                flash('❌ This transaction ID has already been used', 'danger')
                return redirect(url_for('record_loan_repayment', loan_id=loan_id))

            db.execute_query('''
                INSERT INTO Loan_Repayment_Request
                (loan_id, member_id, amount, date, transaction_id, status, recorded_by, recorded_at, description)
                VALUES (?, ?, ?, ?, ?, 'pending', ?, ?, ?)
            ''', (loan_id, session['user_id'], amount, repayment_date, transaction_id, session['user_id'], datetime.now(), description))

            db.log_audit(session['user_id'], 'LOAN_REPAYMENT_REQUEST', f'Loan repayment request for loan {loan_id}: UGX {amount:,.2f}', amount)
            flash('✅ Loan repayment request submitted for admin approval.', 'success')
            return redirect(url_for('member_statement'))

        # Admin direct record repayment
        if payment_type == 'full' and amount < loan['outstanding']:
            flash(f'❌ Full payment should be UGX {loan["outstanding"]:,.2f}. Use partial payment if needed.', 'danger')
            return redirect(url_for('record_loan_repayment', loan_id=loan_id))

        receipt = receipt_no or f'REP-{loan_id}-{datetime.now().strftime("%Y%m%d%H%M%S")}'
        result = process_loan_repayment(loan, amount, repayment_date, payment_type, receipt, description)
        if not result['success']:
            flash(f'❌ {result["message"]}', 'danger')
            return redirect(url_for('record_loan_repayment', loan_id=loan_id))

        flash(f'✅ Repayment of UGX {amount:,.2f} recorded. Outstanding: UGX {result["new_outstanding"]:,.2f}', 'success')
        return redirect(url_for('member_details', member_id=loan['member_id']))

    return render_template('record_loan_repayment.html', loan=loan, today=str(date.today()))


@app.route('/admin/delete_loan/<int:loan_id>', methods=['POST'])
def delete_loan(loan_id):
    """Admin delete a loan record"""
    if 'user_id' not in session or session['role'] not in ['chairperson', 'treasurer', 'secretary']:
        flash('Unauthorized', 'danger')
        return redirect(url_for('dashboard'))
    
    loan = db.execute_query('SELECT * FROM Loan WHERE loan_id = ?', (loan_id,), fetch_one=True)
    if not loan:
        flash('Loan record not found', 'danger')
        return redirect(url_for('view_member_status'))
    
    member_id = loan['member_id']
    db.execute_query('DELETE FROM Loan WHERE loan_id = ?', (loan_id,))
    db.log_audit(session['user_id'], 'LOAN_DELETED', f'Deleted loan {loan_id} for member {member_id}: UGX {loan["amount"]:,.2f}', loan['amount'])
    flash('✅ Loan record deleted successfully', 'success')
    return redirect(url_for('member_details', member_id=member_id))


# ==================== JOIN REQUEST SYSTEM ====================

@app.route('/join', methods=['GET', 'POST'])
def join():
    """Public join request form"""
    if request.method == 'POST':
        first_name = request.form['first_name'].strip()
        last_name = request.form['last_name'].strip()
        email = request.form['email'].strip().lower()
        phone = request.form['phone'].strip()
        
        # Validate input
        if not all([first_name, last_name, email, phone]):
            flash('All fields are required', 'danger')
            return render_template('join.html')
        
        # Check if email already exists in members or join requests
        existing_member = db.execute_query("SELECT * FROM Member WHERE email = ?", (email,), fetch_one=True)
        existing_request = db.execute_query("SELECT * FROM Join_Request WHERE email = ?", (email,), fetch_one=True)
        
        if existing_member:
            flash('This email is already registered as a member', 'warning')
            return render_template('join.html')
        
        if existing_request:
            flash('A join request with this email already exists', 'warning')
            return render_template('join.html')
        
        # Create join request
        db.execute_query('''
            INSERT INTO Join_Request (first_name, last_name, email, phone, requested_at)
            VALUES (?, ?, ?, ?, ?)
        ''', (first_name, last_name, email, phone, datetime.now()))
        
        flash('✅ Your join request has been submitted! The administrators will review it and contact you.', 'success')
        return redirect(url_for('home'))
    
    return render_template('join.html')


@app.route('/admin/join-requests', methods=['GET', 'POST'])
def manage_join_requests():
    """Admin interface to approve/reject join requests"""
    if 'user_id' not in session or session['role'] not in ['chairperson', 'treasurer', 'secretary']:
        flash('Unauthorized', 'danger')
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        request_id = request.form.get('request_id')
        action = request.form.get('action')  # 'approve' or 'reject'
        
        join_request = db.execute_query("SELECT * FROM Join_Request WHERE request_id = ?", (request_id,), fetch_one=True)
        
        if not join_request:
            flash('Join request not found', 'danger')
            return redirect(url_for('manage_join_requests'))
        
        if action == 'approve':
            # Create member account
            
            # Generate default password
            default_password = "Member@L2009"
            password_hash = generate_password_hash(default_password)
            
            # Create member
            member_id = db.execute_query('''
                INSERT INTO Member (first_name, last_name, email, phone, password_hash, date_joined, status, role)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', (join_request['first_name'], join_request['last_name'], join_request['email'], 
                  join_request['phone'], password_hash, date.today(), 'active', 'member'))
            
            # Update join request
            db.execute_query('''
                UPDATE Join_Request SET status = ?, approved_by = ?, approved_at = ? WHERE request_id = ?
            ''', ('approved', session['user_id'], datetime.now(), request_id))
            
            db.log_audit(session['user_id'], 'MEMBER_APPROVED', f'Approved join request for {join_request["first_name"]} {join_request["last_name"]}')
            flash(f'✅ Member account created for {join_request["first_name"]} {join_request["last_name"]}! Default password: Member@L2009', 'success')
            
        elif action == 'reject':
            # Mark as rejected
            db.execute_query('''
                UPDATE Join_Request SET status = ?, approved_by = ?, approved_at = ? WHERE request_id = ?
            ''', ('rejected', session['user_id'], datetime.now(), request_id))
            
            db.log_audit(session['user_id'], 'MEMBER_REJECTED', f'Rejected join request for {join_request["first_name"]} {join_request["last_name"]}')
            flash(f'❌ Join request rejected for {join_request["first_name"]} {join_request["last_name"]}', 'warning')
        
        return redirect(url_for('manage_join_requests'))
    
    # Get all join requests
    requests = db.execute_query('''
        SELECT jr.*, m.first_name as approver_first, m.last_name as approver_last
        FROM Join_Request jr
        LEFT JOIN Member m ON jr.approved_by = m.member_id
        ORDER BY jr.requested_at DESC
    ''')
    
    return render_template('manage_join_requests.html', requests=requests)


@app.route('/admin/member-password-reset', methods=['GET', 'POST'])
def member_password_reset():
    """Admin interface to reset member passwords directly"""
    if 'user_id' not in session or session['role'] not in ['chairperson', 'treasurer', 'secretary']:
        flash('Unauthorized', 'danger')
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        member_id = request.form.get('member_id')
        
        if not member_id:
            flash('Please select a member', 'danger')
            return redirect(url_for('member_password_reset'))
        
        # Check if member exists
        member = db.execute_query("SELECT * FROM Member WHERE member_id = ?", (member_id,), fetch_one=True)
        if not member:
            flash('Member not found', 'danger')
            return redirect(url_for('member_password_reset'))
        
        # Reset password to default
        default_password = "Admin@123"
        password_hash = generate_password_hash(default_password)
        
        db.execute_query("UPDATE Member SET password_hash = ? WHERE member_id = ?", (password_hash, member_id))
        
        db.log_audit(session['user_id'], 'PASSWORD_RESET', f'Reset password for member {member["first_name"]} {member["last_name"]} (ID: {member_id})')
        flash(f'✅ Password reset successful for {member["first_name"]} {member["last_name"]}. New password: Admin@123', 'success')
        
        return redirect(url_for('member_password_reset'))
    
    # Get all active members
    members = db.execute_query("SELECT member_id, first_name, last_name, email FROM Member WHERE status = 'active' ORDER BY first_name, last_name")
    
    return render_template('member_password_reset.html', members=members)


@app.route('/admin/member-deactivate/<member_id>', methods=['POST'])
def member_deactivate(member_id):
    """Deactivate a member account"""
    if 'user_id' not in session or session['role'] not in ['chairperson', 'treasurer', 'secretary']:
        flash('Unauthorized', 'danger')
        return redirect(url_for('dashboard'))
    
    # Check if member exists and is not the current user
    member = db.execute_query("SELECT * FROM Member WHERE member_id = ?", (member_id,), fetch_one=True)
    if not member:
        flash('Member not found', 'danger')
        return redirect(url_for('dashboard'))
    
    if member_id == session['user_id']:
        flash('Cannot deactivate your own account', 'danger')
        return redirect(url_for('dashboard'))
    
    # Deactivate member
    db.execute_query("UPDATE Member SET status = 'inactive' WHERE member_id = ?", (member_id,))
    
    db.log_audit(session['user_id'], 'MEMBER_DEACTIVATED', f'Deactivated member {member["first_name"]} {member["last_name"]} (ID: {member_id})')
    flash(f'✅ Member {member["first_name"]} {member["last_name"]} has been deactivated', 'success')
    
    return redirect(url_for('view_member_status'))


@app.route('/admin/member-activate/<member_id>', methods=['POST'])
def member_activate(member_id):
    """Activate a member account"""
    if 'user_id' not in session or session['role'] not in ['chairperson', 'treasurer', 'secretary']:
        flash('Unauthorized', 'danger')
        return redirect(url_for('dashboard'))
    
    # Check if member exists
    member = db.execute_query("SELECT * FROM Member WHERE member_id = ?", (member_id,), fetch_one=True)
    if not member:
        flash('Member not found', 'danger')
        return redirect(url_for('dashboard'))
    
    # Activate member
    db.execute_query("UPDATE Member SET status = 'active' WHERE member_id = ?", (member_id,))
    
    db.log_audit(session['user_id'], 'MEMBER_ACTIVATED', f'Activated member {member["first_name"]} {member["last_name"]} (ID: {member_id})')
    flash(f'✅ Member {member["first_name"]} {member["last_name"]} has been activated', 'success')
    
    return redirect(url_for('view_member_status'))


@app.route('/admin/view-member-status')
def view_member_status():
    """View all members with their status"""
    if 'user_id' not in session or session['role'] not in ['chairperson', 'treasurer', 'secretary']:
        flash('Unauthorized', 'danger')
        return redirect(url_for('dashboard'))
    
    # Get all members with their status
    members = db.execute_query('''
        SELECT member_id, first_name, last_name, email, phone, role, status, date_joined
        FROM Member 
        ORDER BY status DESC, first_name, last_name
    ''')
    
    return render_template('view_member_status.html', members=members)


# Export Endpoints for Admin Reports
@app.route('/export-savings')
def export_savings():
    """Export all savings records to CSV"""
    if 'user_id' not in session or session['role'] not in ['chairperson', 'treasurer', 'secretary']:
        flash('Unauthorized', 'danger')
        return redirect(url_for('dashboard'))
    
    try:
        savings = db.execute_query('''
            SELECT s.*, m.first_name, m.last_name 
            FROM Savings s
            JOIN Member m ON s.member_id = m.member_id
            ORDER BY s.date DESC
        ''')
        
        # Create CSV in memory
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(['Member ID', 'Member Name', 'Amount', 'Date', 'Description', 'Status', 'Recorded By'])
        
        for row in savings:
            writer.writerow([
                row['member_id'],
                f"{row['first_name']} {row['last_name']}",
                row['amount'],
                row['date'],
                row.get('description', ''),
                row['status'],
                row.get('recorded_by', '')
            ])
        
        # Prepare response
        output.seek(0)
        response_bytes = io.BytesIO(output.getvalue().encode('utf-8'))
        response_bytes.seek(0)
        
        filename = f"Savings_Report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        return send_file(response_bytes, mimetype='text/csv', as_attachment=True, download_name=filename)
    
    except Exception as e:
        flash(f'Error exporting savings: {str(e)}', 'danger')
        return redirect(url_for('admin_reports'))


@app.route('/export-loans')
def export_loans():
    """Export all loans records to CSV"""
    if 'user_id' not in session or session['role'] not in ['chairperson', 'treasurer', 'secretary']:
        flash('Unauthorized', 'danger')
        return redirect(url_for('dashboard'))
    
    try:
        loans = db.execute_query('''
            SELECT l.*, m.first_name, m.last_name 
            FROM Loan l
            JOIN Member m ON l.member_id = m.member_id
            ORDER BY l.date_issued DESC
        ''')
        
        # Create CSV in memory
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(['Member ID', 'Member Name', 'Amount', 'Outstanding', 'Date Issued', 'Due Date', 'Status', 'Purpose'])
        
        for row in loans:
            writer.writerow([
                row['member_id'],
                f"{row['first_name']} {row['last_name']}",
                row['amount'],
                row['outstanding'],
                row['date_issued'],
                row['due_date'],
                row['status'],
                row.get('purpose', '')
            ])
        
        # Prepare response
        output.seek(0)
        response_bytes = io.BytesIO(output.getvalue().encode('utf-8'))
        response_bytes.seek(0)
        
        filename = f"Loans_Report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        return send_file(response_bytes, mimetype='text/csv', as_attachment=True, download_name=filename)
    
    except Exception as e:
        flash(f'Error exporting loans: {str(e)}', 'danger')
        return redirect(url_for('admin_reports'))


@app.route('/export-fines')
def export_fines():
    """Export all fines records to CSV"""
    if 'user_id' not in session or session['role'] not in ['chairperson', 'treasurer', 'secretary']:
        flash('Unauthorized', 'danger')
        return redirect(url_for('dashboard'))
    
    try:
        fines = db.execute_query('''
            SELECT f.*, m.first_name, m.last_name 
            FROM Fines f
            JOIN Member m ON f.member_id = m.member_id
            ORDER BY f.date_paid DESC
        ''')
        
        # Create CSV in memory
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(['Member ID', 'Member Name', 'Amount', 'Description', 'Date Paid', 'Receipt No'])
        
        for row in fines:
            writer.writerow([
                row['member_id'],
                f"{row['first_name']} {row['last_name']}",
                row['amount'],
                row.get('description', ''),
                row['date_paid'],
                row.get('receipt_no', '')
            ])
        
        # Prepare response
        output.seek(0)
        response_bytes = io.BytesIO(output.getvalue().encode('utf-8'))
        response_bytes.seek(0)
        
        filename = f"Fines_Report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        return send_file(response_bytes, mimetype='text/csv', as_attachment=True, download_name=filename)
    
    except Exception as e:
        flash(f'Error exporting fines: {str(e)}', 'danger')
        return redirect(url_for('admin_reports'))


@app.route('/export-club-financials')
def export_club_financials():
    """Export club financial summary to CSV"""
    if 'user_id' not in session or session['role'] not in ['chairperson', 'treasurer', 'secretary']:
        flash('Unauthorized', 'danger')
        return redirect(url_for('dashboard'))
    
    try:
        # Get club account details
        club_account = db.execute_query('''
            SELECT * FROM Club_Account LIMIT 1
        ''', fetch_one=True)
        
        # Get total savings
        total_savings = db.execute_query('''
            SELECT SUM(amount) as total FROM Savings WHERE status = 'approved'
        ''', fetch_one=True)
        
        # Get total loans
        total_loans = db.execute_query('''
            SELECT SUM(outstanding) as total FROM Loan WHERE status = 'active'
        ''', fetch_one=True)
        
        # Get total fines
        total_fines = db.execute_query('''
            SELECT SUM(amount) as total FROM Fines
        ''', fetch_one=True)
        
        # Create CSV in memory
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(['Club Financials Report'])
        writer.writerow(['Generated', datetime.now().strftime('%Y-%m-%d %H:%M:%S')])
        writer.writerow([])
        writer.writerow(['Account Name', club_account.get('account_name', 'N/A') if club_account else 'N/A'])
        writer.writerow(['Account Balance', club_account.get('balance', 0) if club_account else 0])
        writer.writerow([])
        writer.writerow(['Summary'])
        writer.writerow(['Total Approved Savings', total_savings.get('total', 0) or 0])
        writer.writerow(['Total Active Loans Outstanding', total_loans.get('total', 0) or 0])
        writer.writerow(['Total Pending Fines', total_fines.get('total', 0) or 0])
        
        # Prepare response
        output.seek(0)
        response_bytes = io.BytesIO(output.getvalue().encode('utf-8'))
        response_bytes.seek(0)
        
        filename = f"Club_Financials_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        return send_file(response_bytes, mimetype='text/csv', as_attachment=True, download_name=filename)
    
    except Exception as e:
        flash(f'Error exporting club financials: {str(e)}', 'danger')
        return redirect(url_for('admin_reports'))


@app.route('/export-members')
def export_members():
    """Export all members list to CSV"""
    if 'user_id' not in session or session['role'] not in ['chairperson', 'treasurer', 'secretary']:
        flash('Unauthorized', 'danger')
        return redirect(url_for('dashboard'))
    
    try:
        members = db.execute_query('''
            SELECT member_id, first_name, last_name, email, phone, role, status, date_joined
            FROM Member
            ORDER BY first_name, last_name
        ''')
        
        # Create CSV in memory
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(['Member ID', 'First Name', 'Last Name', 'Email', 'Phone', 'Role', 'Status', 'Date Joined'])
        
        for row in members:
            writer.writerow([
                row['member_id'],
                row['first_name'],
                row['last_name'],
                row['email'],
                row['phone'],
                row['role'],
                row['status'],
                row['date_joined']
            ])
        
        # Prepare response
        output.seek(0)
        response_bytes = io.BytesIO(output.getvalue().encode('utf-8'))
        response_bytes.seek(0)
        
        filename = f"Members_Report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        return send_file(response_bytes, mimetype='text/csv', as_attachment=True, download_name=filename)
    
    except Exception as e:
        flash(f'Error exporting members: {str(e)}', 'danger')
        return redirect(url_for('admin_reports'))


@app.route('/export-audit')
def export_audit():
    """Export audit log to CSV"""
    if 'user_id' not in session or session['role'] not in ['chairperson', 'treasurer', 'secretary']:
        flash('Unauthorized', 'danger')
        return redirect(url_for('dashboard'))
    
    try:
        audit_logs = db.execute_query('''
            SELECT a.*, m.first_name, m.last_name 
            FROM Audit_Log a
            JOIN Member m ON a.member_id = m.member_id
            ORDER BY a.date DESC
        ''')
        
        # Create CSV in memory
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(['Member Name', 'Action', 'Description', 'Amount', 'Date'])
        
        for row in audit_logs:
            writer.writerow([
                f"{row['first_name']} {row['last_name']}",
                row['action'],
                row['description'],
                row.get('amount', ''),
                row['date']
            ])
        
        # Prepare response
        output.seek(0)
        response_bytes = io.BytesIO(output.getvalue().encode('utf-8'))
        response_bytes.seek(0)
        
        filename = f"Audit_Log_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        return send_file(response_bytes, mimetype='text/csv', as_attachment=True, download_name=filename)
    
    except Exception as e:
        flash(f'Error exporting audit log: {str(e)}', 'danger')
        return redirect(url_for('admin_reports'))


if __name__ == '__main__':
    # Production configuration for online access
    import os

    # Get environment variables or use defaults
    host = os.environ.get('FLASK_HOST', '0.0.0.0')  # 0.0.0.0 allows access from any IP
    port = int(os.environ.get('PORT', os.environ.get('FLASK_PORT', 5000)))
    debug = os.environ.get('FLASK_DEBUG', 'True').lower() == 'true'

    print("Starting Laysco2009 Investment Club System")
    print(f"Server will be accessible at: http://{host}:{port}")
    print("Members can access from any device using your public IP or domain")
    print("Make sure to configure proper security (HTTPS, firewall) for production use")

    app.run(host=host, port=port, debug=debug)
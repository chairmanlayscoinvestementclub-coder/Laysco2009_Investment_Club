from database import Database
from datetime import datetime, timedelta
from decimal import Decimal, getcontext
import math

# Set precision for financial calculations
getcontext().prec = 10

class LoanManager:
    """Handles all loan-related business logic"""
    
    def __init__(self):
        self.db = Database()
    
    def check_eligibility(self, member_id, requested_amount):
        """Check if member is eligible for loan (70% of savings, no active loans)"""
        
        # Check for any outstanding loan balance
        active_query = "SELECT COUNT(*) as count FROM Loan WHERE member_id = ? AND outstanding > 0"
        active_result = self.db.execute_query(active_query, (member_id,), fetch_one=True)
        
        if active_result['count'] > 0:
            return {
                'eligible': False,
                'reason': 'Not Eligible for loan until all outstanding loan is cleared!'
            }
        
        # Calculate 70% of savings
        savings_query = "SELECT SUM(amount) as total FROM Savings WHERE member_id = ?"
        savings_result = self.db.execute_query(savings_query, (member_id,), fetch_one=True)
        total_savings = Decimal(str(savings_result['total'])) if savings_result['total'] else Decimal('0')
        max_eligible = total_savings * Decimal('0.70')
        
        if Decimal(str(requested_amount)) <= max_eligible:
            return {
                'eligible': True,
                'max_eligible': float(max_eligible),
                'total_savings': float(total_savings)
            }
        else:
            return {
                'eligible': False,
                'reason': f'Requested amount exceeds 70% of your savings (Max: UGX {float(max_eligible):,.2f})'
            }
    
    def apply_for_loan(self, member_id, amount, purpose):
        """Submit a loan application"""
        eligibility = self.check_eligibility(member_id, amount)
        
        if not eligibility['eligible']:
            return {'success': False, 'message': eligibility['reason']}
        
        date_issued = datetime.now().date()
        # Loan repayment period changed from 90 days to 120 days (4 months)
        due_date = date_issued + timedelta(days=120)
        
        query = '''
            INSERT INTO Loan (member_id, amount, date_issued, due_date, status, outstanding, purpose)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        '''
        params = (member_id, amount, date_issued, due_date, 'pending', amount, purpose)
        
        try:
            loan_id = self.db.execute_query(query, params)
            self.db.log_audit(member_id, 'LOAN_APPLICATION', f'Applied for UGX {amount:,.2f}', amount)
            return {'success': True, 'loan_id': loan_id, 'message': 'Application submitted'}
        except Exception as e:
            return {'success': False, 'message': str(e)}
    
    def calculate_interest(self, loan_id):
        """Calculate interest for a loan based on its age"""
        query = "SELECT * FROM Loan WHERE loan_id = ?"
        loan = self.db.execute_query(query, (loan_id,), fetch_one=True)
        
        if not loan:
            return {'success': False, 'message': 'Loan not found'}
        
        days_since = (datetime.now().date() - datetime.strptime(loan['date_issued'], '%Y-%m-%d').date()).days

        # New repayment grace period: 120 days (4 months)
        if days_since <= 120:
            return {'success': True, 'message': 'Within normal period'}

        # Penalty interest: 5% monthly compound starting after 120 days
        days_overdue = days_since - 120
        months_overdue = math.ceil(days_overdue / 30) if days_overdue > 0 else 0
        if months_overdue < 1:
            months_overdue = 1
        
        penalty_factor = Decimal('1.05') ** months_overdue
        total_owed = Decimal(str(loan['amount'])) * penalty_factor
        interest = total_owed - Decimal(str(loan['amount']))
        
        # Log the interest
        interest_query = '''
            INSERT INTO Interest_Log (loan_id, calculation_date, amount, days_overdue, description)
            VALUES (?, ?, ?, ?, ?)
        '''
        description = f"5% monthly compound penalty for {months_overdue} months overdue"
        self.db.execute_query(interest_query, (loan_id, datetime.now().date(), float(interest), days_since, description))
        
        # Update outstanding
        new_outstanding = Decimal(str(loan['outstanding'])) + interest
        update_query = "UPDATE Loan SET outstanding = ? WHERE loan_id = ?"
        self.db.execute_query(update_query, (float(new_outstanding), loan_id))
        
        self.db.log_audit(loan['member_id'], 'PENALTY_INTEREST', description, float(interest))
        
        return {
            'success': True,
            'interest': float(interest),
            'new_outstanding': float(new_outstanding),
            'months_overdue': months_overdue
        }
    
    def record_repayment(self, member_id, loan_id, amount):
        """Record a loan repayment (penalty first, then principal)"""
        # Get loan details
        loan_query = "SELECT * FROM Loan WHERE loan_id = ?"
        loan = self.db.execute_query(loan_query, (loan_id,), fetch_one=True)
        
        if not loan:
            return {'success': False, 'message': 'Loan not found'}
        
        # Get outstanding penalty
        penalty_query = "SELECT SUM(amount) as total FROM Interest_Log WHERE loan_id = ?"
        penalty_total = self.db.execute_query(penalty_query, (loan_id,), fetch_one=True)['total'] or 0
        
        penalty_paid_query = "SELECT SUM(amount) as total FROM Repayment WHERE loan_id = ? AND type = 'penalty'"
        penalty_paid = self.db.execute_query(penalty_paid_query, (loan_id,), fetch_one=True)['total'] or 0
        
        outstanding_penalty = penalty_total - penalty_paid
        remaining = Decimal(str(amount))
        
        # Apply to penalty first
        penalty_applied = min(remaining, Decimal(str(outstanding_penalty)))
        if penalty_applied > 0:
            receipt = f"PEN-{loan_id}-{datetime.now().strftime('%Y%m%d%H%M%S')}"
            self.db.execute_query('''
                INSERT INTO Repayment (loan_id, amount, date, type, receipt_no, description)
                VALUES (?, ?, ?, 'penalty', ?, ?)
            ''', (loan_id, float(penalty_applied), datetime.now().date(), receipt, 'Penalty payment'))
            remaining -= penalty_applied
        
        # Apply to principal
        if remaining > 0:
            receipt = f"PRN-{loan_id}-{datetime.now().strftime('%Y%m%d%H%M%S')}"
            self.db.execute_query('''
                INSERT INTO Repayment (loan_id, amount, date, type, receipt_no, description)
                VALUES (?, ?, ?, 'principal', ?, ?)
            ''', (loan_id, float(remaining), datetime.now().date(), receipt, 'Principal payment'))
            
            new_outstanding = Decimal(str(loan['outstanding'])) - remaining
            self.db.execute_query("UPDATE Loan SET outstanding = ? WHERE loan_id = ?", (float(new_outstanding), loan_id))
        
        self.db.log_audit(member_id, 'LOAN_REPAYMENT', f'Repaid UGX {amount:,.2f}', amount)
        
        return {
            'success': True,
            'penalty_applied': float(penalty_applied),
            'principal_applied': float(remaining),
            'receipt': receipt
        }

class WithdrawalManager:
    """Handles withdrawal requests and approvals"""
    
    def __init__(self):
        self.db = Database()
    
    def request_withdrawal(self, requested_by_id, amount, reason):
        """Signatory initiates withdrawal request"""
        # Check if user is a signatory
        user_query = "SELECT role FROM Member WHERE member_id = ?"
        user = self.db.execute_query(user_query, (requested_by_id,), fetch_one=True)
        
        if user['role'] not in ['chairperson', 'treasurer', 'secretary']:
            return {'success': False, 'message': 'Only signatories can initiate withdrawals'}
        
        query = '''
            INSERT INTO Withdrawal_Request (requested_by_id, amount, reason, request_date, status)
            VALUES (?, ?, ?, ?, 'pending')
        '''
        withdrawal_id = self.db.execute_query(query, (requested_by_id, amount, reason, datetime.now()))
        
        self.db.log_audit(requested_by_id, 'WITHDRAWAL_REQUEST', f'Requested UGX {amount:,.2f}', amount)
        
        return {'success': True, 'withdrawal_id': withdrawal_id}
    
    def approve_withdrawal(self, approver_id, withdrawal_id, decision, reason=None):
        """Remaining signatories approve/reject withdrawal"""
        # Check if approver is signatory
        user_query = "SELECT role FROM Member WHERE member_id = ?"
        user = self.db.execute_query(user_query, (approver_id,), fetch_one=True)
        
        if user['role'] not in ['chairperson', 'treasurer', 'secretary']:
            return {'success': False, 'message': 'Only signatories can approve withdrawals'}
        
        # Get withdrawal details
        withdrawal_query = "SELECT * FROM Withdrawal_Request WHERE withdrawal_id = ?"
        withdrawal = self.db.execute_query(withdrawal_query, (withdrawal_id,), fetch_one=True)
        
        # Check if this approver already voted
        check_query = "SELECT COUNT(*) as count FROM Withdrawal_Approval WHERE withdrawal_id = ? AND approver_id = ?"
        already = self.db.execute_query(check_query, (withdrawal_id, approver_id), fetch_one=True)
        
        if already['count'] > 0:
            return {'success': False, 'message': 'You have already voted on this withdrawal'}
        
        # Record approval
        approval_query = '''
            INSERT INTO Withdrawal_Approval (withdrawal_id, approver_id, approval_date, status, rejection_reason, approval_order)
            VALUES (?, ?, ?, ?, ?, ?)
        '''
        approval_order = 1  # You'd need logic to determine order
        self.db.execute_query(approval_query, (withdrawal_id, approver_id, datetime.now(), decision, reason, approval_order))
        
        if decision == 'rejected':
            self.db.execute_query("UPDATE Withdrawal_Request SET status = 'rejected' WHERE withdrawal_id = ?", (withdrawal_id,))
            self.db.log_audit(approver_id, 'WITHDRAWAL_REJECTED', f'Rejected withdrawal {withdrawal_id}')
            return {'success': True, 'message': 'Withdrawal rejected'}
        
        # Check if all approvals received
        count_query = "SELECT COUNT(*) as count FROM Withdrawal_Approval WHERE withdrawal_id = ? AND status = 'approved'"
        approvals = self.db.execute_query(count_query, (withdrawal_id,), fetch_one=True)['count']
        
        if approvals >= 2:  # Both other signatories approved
            self.db.execute_query("UPDATE Withdrawal_Request SET status = 'fully_approved' WHERE withdrawal_id = ?", (withdrawal_id,))
            self.db.log_audit(withdrawal['requested_by_id'], 'WITHDRAWAL_APPROVED', f'Withdrawal UGX {withdrawal["amount"]:,.2f} approved', withdrawal['amount'])
            return {'success': True, 'message': 'Withdrawal fully approved'}
        else:
            self.db.execute_query("UPDATE Withdrawal_Request SET status = 'partially_approved' WHERE withdrawal_id = ?", (withdrawal_id,))
            return {'success': True, 'message': f'Approval recorded ({approvals}/2)'}
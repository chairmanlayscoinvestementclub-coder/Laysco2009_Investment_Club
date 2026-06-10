import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime

class Database:
    """Complete database for Laysco2009 Investment Club"""
    
    def __init__(self, db_name=None):
        self.db_name = db_name or os.environ.get('DB_PATH', 'laysco2009.db')
        self.init_database()
        self.ensure_signatories_exist()
    
    def init_database(self):
        """Create ALL tables for the club"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            # ----- 1. MEMBER TABLE -----
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS Member (
                    member_id TEXT PRIMARY KEY,
                    first_name TEXT NOT NULL,
                    last_name TEXT NOT NULL,
                    email TEXT UNIQUE NOT NULL,
                    phone TEXT NOT NULL,
                    password_hash TEXT NOT NULL,
                    role TEXT DEFAULT 'member',
                    date_joined DATE NOT NULL,
                    status TEXT DEFAULT 'active',
                    joining_fee_paid INTEGER DEFAULT 0,
                    last_subscription_paid DATE
                )
            ''')
            
            # ----- 2. FEE TABLE (joining fee & annual subscriptions) -----
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS Fee (
                    fee_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    member_id TEXT NOT NULL,
                    fee_type TEXT NOT NULL,
                    amount DECIMAL(10,2) NOT NULL,
                    date_paid DATE NOT NULL,
                    description TEXT,
                    receipt_no TEXT UNIQUE,
                    FOREIGN KEY (member_id) REFERENCES Member(member_id)
                )
            ''')
            
            # ----- 3. SAVINGS TABLE -----
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS Savings (
                    savings_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    member_id TEXT NOT NULL,
                    amount DECIMAL(10,2) NOT NULL,
                    date DATE NOT NULL,
                    description TEXT,
                    balance_after DECIMAL(10,2) NOT NULL,
                    status TEXT DEFAULT 'pending',
                    recorded_by TEXT,
                    transaction_id TEXT UNIQUE,
                    FOREIGN KEY (member_id) REFERENCES Member(member_id),
                    FOREIGN KEY (recorded_by) REFERENCES Member(member_id)
                )
            ''')
            
            # Add transaction_id column if it doesn't exist (for existing databases)
            try:
                cursor.execute("ALTER TABLE Savings ADD COLUMN transaction_id TEXT")
                # Create unique index for transaction_id
                cursor.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_savings_transaction_id ON Savings(transaction_id)")
            except sqlite3.OperationalError as e:
                if "duplicate column name" not in str(e).lower():
                    raise  # Re-raise if it's not the expected duplicate column error

            # Add last_penalty_date column if it doesn't exist on Loan
            try:
                cursor.execute("ALTER TABLE Loan ADD COLUMN last_penalty_date DATE")
            except sqlite3.OperationalError as e:
                if "duplicate column name" not in str(e).lower():
                    raise
            
            # ----- 3B. SAVINGS APPROVAL TABLE -----
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS Savings_Approval (
                    approval_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    savings_id INTEGER NOT NULL,
                    approver_id INTEGER NOT NULL,
                    approval_date DATETIME NOT NULL,
                    status TEXT NOT NULL,
                    rejection_reason TEXT,
                    comments TEXT,
                    approval_order INTEGER NOT NULL,
                    FOREIGN KEY (savings_id) REFERENCES Savings(savings_id),
                    FOREIGN KEY (approver_id) REFERENCES Member(member_id),
                    UNIQUE(savings_id, approver_id)
                )
            ''')
            
            # ----- 3.5. FINES TABLE -----
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS Fines (
                    fine_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    member_id TEXT NOT NULL,
                    amount DECIMAL(10,2) NOT NULL,
                    date_paid DATE NOT NULL,
                    description TEXT,
                    receipt_no TEXT UNIQUE,
                    FOREIGN KEY (member_id) REFERENCES Member(member_id)
                )
            ''')
            
            # ----- 4. LOAN TABLE -----
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS Loan (
                    loan_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    member_id TEXT NOT NULL,
                    amount DECIMAL(10,2) NOT NULL,
                    amount_taken DECIMAL(10,2),
                    interest_rate DECIMAL(5,2) DEFAULT 10.00,
                    penalty_rate DECIMAL(5,2) DEFAULT 5.00,
                    last_penalty_date DATE,
                    date_issued DATE NOT NULL,
                    due_date DATE NOT NULL,
                    status TEXT DEFAULT 'pending',
                    outstanding DECIMAL(10,2) NOT NULL,
                    purpose TEXT,
                    FOREIGN KEY (member_id) REFERENCES Member(member_id)
                )
            ''')
            
            # Add amount_taken column if it doesn't exist (for existing databases)
            try:
                cursor.execute("ALTER TABLE Loan ADD COLUMN amount_taken DECIMAL(10,2)")
            except sqlite3.OperationalError as e:
                if "duplicate column name" not in str(e).lower():
                    raise
            
            # ----- 5. LOAN APPROVAL TABLE -----
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS Loan_Approval (
                    approval_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    loan_id INTEGER NOT NULL,
                    approver_id INTEGER NOT NULL,
                    approval_date DATETIME NOT NULL,
                    status TEXT NOT NULL,
                    rejection_reason TEXT,
                    comments TEXT,
                    approval_order INTEGER NOT NULL,
                    FOREIGN KEY (loan_id) REFERENCES Loan(loan_id),
                    FOREIGN KEY (approver_id) REFERENCES Member(member_id),
                    UNIQUE(loan_id, approver_id)
                )
            ''')
            
            # ----- 6. WITHDRAWAL REQUEST TABLE -----
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS Withdrawal_Request (
                    withdrawal_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    requested_by_id INTEGER NOT NULL,
                    amount DECIMAL(10,2) NOT NULL,
                    reason TEXT NOT NULL,
                    request_date DATETIME NOT NULL,
                    status TEXT DEFAULT 'pending',
                    FOREIGN KEY (requested_by_id) REFERENCES Member(member_id)
                )
            ''')
            
            # ----- 7. WITHDRAWAL APPROVAL TABLE -----
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS Withdrawal_Approval (
                    approval_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    withdrawal_id INTEGER NOT NULL,
                    approver_id INTEGER NOT NULL,
                    approval_date DATETIME NOT NULL,
                    status TEXT NOT NULL,
                    rejection_reason TEXT,
                    comments TEXT,
                    approval_order INTEGER NOT NULL,
                    FOREIGN KEY (withdrawal_id) REFERENCES Withdrawal_Request(withdrawal_id),
                    FOREIGN KEY (approver_id) REFERENCES Member(member_id),
                    UNIQUE(withdrawal_id, approver_id)
                )
            ''')
            
            # ----- 8. REPAYMENT TABLE -----
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS Repayment (
                    repayment_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    loan_id INTEGER NOT NULL,
                    amount DECIMAL(10,2) NOT NULL,
                    date DATE NOT NULL,
                    type TEXT NOT NULL,
                    receipt_no TEXT UNIQUE NOT NULL,
                    description TEXT,
                    FOREIGN KEY (loan_id) REFERENCES Loan(loan_id)
                )
            ''')
            
            # ----- 8B. LOAN REPAYMENT REQUEST TABLE -----
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS Loan_Repayment_Request (
                    request_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    loan_id INTEGER NOT NULL,
                    member_id TEXT NOT NULL,
                    amount DECIMAL(10,2) NOT NULL,
                    date DATE NOT NULL,
                    transaction_id TEXT UNIQUE,
                    status TEXT DEFAULT 'pending',
                    recorded_by TEXT NOT NULL,
                    recorded_at DATETIME NOT NULL,
                    description TEXT,
                    approved_by TEXT,
                    approved_at DATETIME,
                    rejection_reason TEXT,
                    comments TEXT,
                    FOREIGN KEY (loan_id) REFERENCES Loan(loan_id),
                    FOREIGN KEY (member_id) REFERENCES Member(member_id),
                    FOREIGN KEY (recorded_by) REFERENCES Member(member_id),
                    FOREIGN KEY (approved_by) REFERENCES Member(member_id)
                )
            ''')
            
            # ----- 9. INTEREST LOG TABLE -----
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS Interest_Log (
                    interest_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    loan_id INTEGER NOT NULL,
                    calculation_date DATE NOT NULL,
                    amount DECIMAL(10,2) NOT NULL,
                    days_overdue INTEGER,
                    description TEXT,
                    FOREIGN KEY (loan_id) REFERENCES Loan(loan_id)
                )
            ''')
            
            # ----- 10. EXPENSE TABLE -----
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS Expense (
                    expense_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    amount DECIMAL(10,2) NOT NULL,
                    date DATE NOT NULL,
                    category TEXT NOT NULL,
                    description TEXT NOT NULL,
                    paid_by INTEGER NOT NULL,
                    receipt_no TEXT,
                    approved_by INTEGER,
                    FOREIGN KEY (paid_by) REFERENCES Member(member_id),
                    FOREIGN KEY (approved_by) REFERENCES Member(member_id)
                )
            ''')
            
            # ----- 11. CLUB ACCOUNT TABLE (tracks club's total savings) -----
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS Club_Account (
                    account_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    total_savings DECIMAL(10,2) DEFAULT 0,
                    total_loans_issued DECIMAL(10,2) DEFAULT 0,
                    total_expenses DECIMAL(10,2) DEFAULT 0,
                    last_updated DATETIME NOT NULL
                )
            ''')
            
            # Initialize club account if not exists
            cursor.execute("SELECT COUNT(*) as count FROM Club_Account")
            if cursor.fetchone()['count'] == 0:
                cursor.execute('''
                    INSERT INTO Club_Account (total_savings, total_loans_issued, total_expenses, last_updated)
                    VALUES (0, 0, 0, datetime('now'))
                ''')
            
            # ----- 11. TRANSACTION EDIT REQUEST TABLE -----
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS Transaction_Edit (
                    edit_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    initiated_by INTEGER NOT NULL,
                    transaction_type TEXT NOT NULL,
                    transaction_id INTEGER NOT NULL,
                    original_amount DECIMAL(10,2) NOT NULL,
                    new_amount DECIMAL(10,2) NOT NULL,
                    original_date DATE NOT NULL,
                    new_date DATE NOT NULL,
                    reason TEXT NOT NULL,
                    status TEXT DEFAULT 'pending',
                    initiated_at DATETIME NOT NULL,
                    completed_at DATETIME,
                    FOREIGN KEY (initiated_by) REFERENCES Member(member_id)
                )
            ''')

            # ----- 12. TRANSACTION EDIT APPROVAL TABLE -----
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS Transaction_Edit_Approval (
                    approval_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    edit_id INTEGER NOT NULL,
                    approver_id INTEGER NOT NULL,
                    decision TEXT NOT NULL,
                    comments TEXT,
                    approval_date DATETIME NOT NULL,
                    FOREIGN KEY (edit_id) REFERENCES Transaction_Edit(edit_id),
                    FOREIGN KEY (approver_id) REFERENCES Member(member_id),
                    UNIQUE(edit_id, approver_id)
                )
            ''')

            # ----- 13. AUDIT LOG TABLE -----
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS Audit_Log (
                    log_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    member_id TEXT NOT NULL,
                    action TEXT NOT NULL,
                    description TEXT NOT NULL,
                    amount DECIMAL(10,2),
                    date DATE NOT NULL,
                    FOREIGN KEY (member_id) REFERENCES Member(member_id)
                )
            ''')
            
            # ----- 12. PASSWORD RESET REQUEST TABLE -----
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS Password_Reset_Request (
                    request_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    member_id TEXT NOT NULL,
                    requested_by TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'pending',
                    requested_at DATETIME NOT NULL,
                    new_password TEXT,
                    approved_at DATETIME,
                    FOREIGN KEY (member_id) REFERENCES Member(member_id),
                    FOREIGN KEY (requested_by) REFERENCES Member(member_id)
                )
            ''')

            # ----- 13. PASSWORD RESET APPROVAL TABLE -----
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS Password_Reset_Approval (
                    approval_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    request_id INTEGER NOT NULL,
                    approver_id TEXT NOT NULL,
                    decision TEXT NOT NULL,
                    decision_at DATETIME NOT NULL,
                    FOREIGN KEY (request_id) REFERENCES Password_Reset_Request(request_id),
                    FOREIGN KEY (approver_id) REFERENCES Member(member_id),
                    UNIQUE(request_id, approver_id)
                )
            ''')

            # ----- 15. JOIN REQUEST TABLE -----
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS Join_Request (
                    request_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    first_name TEXT NOT NULL,
                    last_name TEXT NOT NULL,
                    email TEXT UNIQUE NOT NULL,
                    phone TEXT NOT NULL,
                    requested_at DATETIME NOT NULL,
                    status TEXT DEFAULT 'pending',
                    approved_by INTEGER,
                    approved_at DATETIME,
                    FOREIGN KEY (approved_by) REFERENCES Member(member_id)
                )
            ''')

            conn.commit()
            print("Database tables created successfully.")
            print("  - Member, Fee, Savings, Savings_Approval, Loan, Loan_Approval")
            print("  - Withdrawal_Request, Withdrawal_Approval, Repayment")
            print("  - Interest_Log, Expense, Club_Account, Audit_Log")
            print("  - Password_Reset_Request, Password_Reset_Approval, Failed_Login_Attempts")
            print("  - Transaction_Edit, Transaction_Edit_Approval")
            print("  - Join_Request")
    
    def ensure_signatories_exist(self):
        """Ensure the three signatories exist in the database"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            # Check if signatories exist
            cursor.execute("SELECT COUNT(*) as count FROM Member WHERE role IN ('chairperson', 'treasurer', 'secretary')")
            result = cursor.fetchone()
            
            if result['count'] == 0:
                # Create default signatories
                import bcrypt
                default_password = bcrypt.hashpw(b'Admin@123', bcrypt.gensalt())
                
                signatories = [
                    ('Chairman', '', 'chair@laysco2009.org', '0700000001', default_password, 'chairperson'),
                    ('Treasurer', '', 'treasurer@laysco2009.org', '0700000002', default_password, 'treasurer'),
                    ('Secretary', '', 'secretary@laysco2009.org', '0700000003', default_password, 'secretary')
                ]
                
                for signatory in signatories:
                    cursor.execute('''
                        INSERT INTO Member 
                        (first_name, last_name, email, phone, password_hash, role, date_joined)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                    ''', (*signatory, datetime.now().date()))
                
                conn.commit()
                print("✅ Default signatories created:")
                print("   - chair@laysco2009.org / Admin@123")
                print("   - treasurer@laysco2009.org / Admin@123")
                print("   - secretary@laysco2009.org / Admin@123")
    
    @contextmanager
    def get_connection(self):
        """Get a database connection"""
        conn = sqlite3.connect(self.db_name)
        conn.row_factory = lambda cursor, row: dict(zip([desc[0] for desc in cursor.description], row))
        try:
            yield conn
        finally:
            conn.close()
    
    def execute_query(self, query, params=None, fetch_one=False):
        """Execute a query and return results"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, params or [])
            
            if query.strip().upper().startswith('SELECT'):
                if fetch_one:
                    row = cursor.fetchone()
                    return dict(row) if row else None
                return [dict(row) for row in cursor.fetchall()]
            else:
                conn.commit()
                return cursor.lastrowid
    
    def refresh_club_total_savings(self):
        """Recalculate club total savings from approved savings only."""
        total_row = self.execute_query(
            "SELECT COALESCE(SUM(amount), 0) as total FROM Savings WHERE status = 'approved'",
            fetch_one=True
        )
        total = total_row['total'] if total_row and total_row['total'] else 0
        self.execute_query(
            "UPDATE Club_Account SET total_savings = ?, last_updated = datetime('now')",
            (total,)
        )
    
    def log_audit(self, member_id, action, description, amount=None):
        """Add entry to audit log"""
        query = '''
            INSERT INTO Audit_Log (member_id, action, description, amount, date)
            VALUES (?, ?, ?, ?, ?)
        '''
        self.execute_query(query, (member_id, action, description, amount, datetime.now().date()))


# Test the database
if __name__ == "__main__":
    db = Database()
    print("🎉 Laysco2009 Database is ready!")
    print("")
    print("Signatories (for testing):")
    print("   - Email: chair@laysco2009.org | Password: Admin@123")
    print("   - Email: treasurer@laysco2009.org | Password: Admin@123")
    print("   - Email: secretary@laysco2009.org | Password: Admin@123")
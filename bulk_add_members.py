import sys
sys.path.append('.')
from database import Database
import bcrypt
from datetime import date

# Member data: (membership_code, name, category, 2022_saving)
members = [
    ("L001", "ODOKI DENIS", "GOLD", 1200000),
    ("L003", "OKWERA WILLY ORYEM", "GOLD", 1200000),
    ("L005", "OPIO INNOCENT", "GOLD", 1200000),
    ("L008", "OCAK MORRIS", "GOLD", 1200000),
    ("L009", "ONEN NELSON MANDELA", "SILVER", 600000),
    ("L010", "OKOT DANIEL GIDEON", "SILVER", 600000),
    ("L011", "OCEN JACOB", "SILVER", 600000),
    ("L013", "OKEMA JACOB", "SILVER", 600000),
    ("L014", "OMARA ALFRED JOE", "BRONZE", 300000),
    ("L019", "MATOVU PETER", "BRONZE", 300000),
    ("L020", "OPIYO KENNEDY", "SILVER", 600000),
    ("L024", "ONGWECH GEORGE", "SILVER", 600000),
    ("L028", "OPIYO DENIS OLWENY", "SILVER", 600000),
    ("L029", "TOLIT ADOLF", "BRONZE", 300000),
    ("L030", "OOLA STEPHEN", "BRONZE", 300000),
    ("L033", "BONGOMIN OCCIDENT", "SILVER", 600000),
    ("L035", "OLARA MORRIS", "GOLD", 1200000),
    ("L036", "AKENA PATRICK VIERA", "BRONZE", 300000),
    ("L038", "KIDEGA SIMON", "GOLD", 1200000),
    ("L041", "ONGENA IVAN", "SILVER", 600000),
    ("L043", "BODO KIZITO", "GOLD", 1200000),
]

category_monthly = {
    "GOLD": 100000,
    "PLATINUM": 75000,
    "SILVER": 50000,
    "BRONZE": 25000
}

def split_name(full_name):
    parts = full_name.split()
    if len(parts) == 1:
        return parts[0], ""
    return parts[0], " ".join(parts[1:])

db = Database()
password = "Member@2009"
salt = bcrypt.gensalt()
password_hash = bcrypt.hashpw(password.encode('utf-8'), salt).decode('utf-8')

treasurer_id = 2  # Default treasurer

for code, name, category, total_saving in members:
    first, last = split_name(name)
    email = f"{code.lower()}@laysco2009.org"  # Placeholder email
    username = code
    # Insert member
    query = '''
        INSERT INTO Member (first_name, last_name, email, phone, password_hash, date_joined, status, role)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    '''
    params = (first, last, email, '', password_hash, date(2022, 1, 1), 'active', 'member')
    try:
        member_id = db.execute_query(query, params)
        # Distribute savings monthly for 2022
        monthly = category_monthly[category]
        months = total_saving // monthly
        for m in range(1, int(months)+1):
            save_date = date(2022, m, 1)
            # Get current balance
            bal_query = "SELECT SUM(amount) as total FROM Savings WHERE member_id = ? AND status = 'approved'"
            bal_result = db.execute_query(bal_query, (member_id,), fetch_one=True)
            current_balance = bal_result['total'] if bal_result and bal_result['total'] else 0
            new_balance = current_balance + monthly
            savings_query = '''
                INSERT INTO Savings (member_id, amount, date, description, balance_after, status, recorded_by)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            '''
            desc = f"{category} monthly saving for {save_date.strftime('%B %Y')}"
            db.execute_query(savings_query, (member_id, monthly, save_date, desc, new_balance, 'approved', treasurer_id))
        print(f"✅ Added {name} ({category}) with {int(months)} monthly savings of UGX {monthly:,} in 2022.")
    except Exception as e:
        print(f"❌ Error adding {name}: {e}")

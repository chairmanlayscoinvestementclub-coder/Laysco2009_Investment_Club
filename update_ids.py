import sqlite3

conn = sqlite3.connect('laysco2009.db')
cursor = conn.cursor()

# Get mapping
cursor.execute("SELECT member_id, email, role FROM Member")
rows = cursor.fetchall()
mapping = {}
for row in rows:
    old_id = row[0]
    email = row[1]
    role = row[2]
    if role == 'chairperson':
        new_id = '0050'
    elif role == 'secretary':
        new_id = '0051'
    elif role == 'treasurer':
        new_id = '0052'
    else:
        prefix = email.split('@')[0].upper()
        new_id = prefix
    mapping[old_id] = new_id

print('Mapping:', mapping)

# Now, recreate tables with member_id TEXT

cursor.execute("PRAGMA foreign_keys = OFF")

# Member table
cursor.execute("ALTER TABLE Member RENAME TO Member_old")
cursor.execute('''
CREATE TABLE Member (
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
cursor.execute("SELECT * FROM Member_old")
rows = cursor.fetchall()
for row in rows:
    old_id = row[0]
    new_row = (mapping[old_id],) + row[1:]
    cursor.execute("INSERT INTO Member VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", new_row)
cursor.execute("DROP TABLE Member_old")

# Now for other tables
tables_with_member_id = ['Fee', 'Savings', 'Savings_Approval', 'Loan', 'Loan_Approval', 'Withdrawal_Request', 'Withdrawal_Approval', 'Repayment', 'Interest_Log', 'Password_Reset_Request', 'Password_Reset_Approval', 'Failed_Login_Attempts', 'Transaction_Edit', 'Transaction_Edit_Approval', 'Join_Request']

for table in tables_with_member_id:
    # Get create sql
    cursor.execute(f"SELECT sql FROM sqlite_master WHERE type='table' AND name='{table}'")
    create_sql = cursor.fetchone()[0]
    # Replace member_id INTEGER with member_id TEXT
    new_sql = create_sql.replace('member_id INTEGER', 'member_id TEXT')
    # Rename
    cursor.execute(f"ALTER TABLE {table} RENAME TO {table}_old")
    # Create new
    cursor.execute(new_sql)
    # Insert with mapped member_id
    cursor.execute(f"SELECT * FROM {table}_old")
    rows = cursor.fetchall()
    for row in rows:
        old_member_id = row[1]  # Assuming member_id is the second column
        new_member_id = mapping.get(old_member_id, old_member_id)  # If not in mapping, keep
        new_row = (row[0], new_member_id) + row[2:]
        placeholders = ','.join('?' for _ in new_row)
        cursor.execute(f"INSERT INTO {table} VALUES ({placeholders})", new_row)
    cursor.execute(f"DROP TABLE {table}_old")

conn.commit()
conn.close()

print('Done')
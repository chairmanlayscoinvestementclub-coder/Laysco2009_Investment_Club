import sqlite3
import hashlib

conn = sqlite3.connect('laysco2009.db')
cursor = conn.cursor()

# Check if L025 exists
cursor.execute('SELECT member_id, first_name, last_name FROM Member WHERE member_id = ?', ('L025',))
result = cursor.fetchone()

if result:
    print(f'L025 already exists: {result}')
else:
    print('L025 not found - adding member...')
    # Create a default password hash
    default_password = 'password123'
    password_hash = hashlib.sha256(default_password.encode()).hexdigest()
    
    # Add L025 member
    cursor.execute('''
        INSERT INTO Member (member_id, first_name, last_name, email, phone, password_hash, date_joined, status)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    ''', ('L025', 'ODONGPINY', 'BRIAN OLWEDO', 'l025@laysco2009.club', '256779746319', password_hash, '2022-01-12', 'inactive'))
    conn.commit()
    print('✅ L025 (ODONGPINY BRIAN OLWEDO) added successfully!')

# Now add the savings records
print('\nAdding savings records for L025...')

savings_records = [
    ('2022-01-12', 'L025', 50000.00, 'Monthly contribution(Odongpiny Brian Olwedo)'),
    ('2022-05-04', 'L025', 150000.00, 'Monthly contribution(Odongping Brian Olwedo) March and April'),
]

inserted = 0
current_balance = 0.0

for date, member_id, amount, description in savings_records:
    # Check for duplicates
    cursor.execute('''
        SELECT 1 FROM Savings 
        WHERE member_id = ? AND date = ? AND amount = ? AND description = ?
    ''', (member_id, date, amount, description))
    
    if not cursor.fetchone():
        current_balance += amount
        cursor.execute('''
            INSERT INTO Savings (member_id, amount, date, description, balance_after, status, recorded_by)
            VALUES (?, ?, ?, ?, ?, 'approved', NULL)
        ''', (member_id, amount, date, description, current_balance))
        inserted += 1
        print(f'  ✅ {date}: UGX {amount:,.2f} - {description}')

conn.commit()
conn.close()

print(f'\n✅ Total {inserted} savings records inserted for L025!')
print(f'📊 Total savings: UGX {current_balance:,.2f}')

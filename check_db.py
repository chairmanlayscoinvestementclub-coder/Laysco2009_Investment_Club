import sqlite3

conn = sqlite3.connect('laysco2009.db')
cursor = conn.cursor()

# Check admin accounts
cursor.execute('SELECT role, email FROM Member WHERE role IN ("chairperson", "treasurer", "secretary")')
admins = cursor.fetchall()
print('Admin accounts in database:')
for admin in admins:
    print(f'{admin[0]}: {admin[1]}')

# Check all members
cursor.execute('SELECT COUNT(*) FROM Member')
count = cursor.fetchone()[0]
print(f'Total members: {count}')

conn.close()
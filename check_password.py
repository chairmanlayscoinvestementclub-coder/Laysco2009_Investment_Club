import sqlite3
import bcrypt

conn = sqlite3.connect('laysco2009.db')
cursor = conn.cursor()

# Get admin password hash
cursor.execute('SELECT password_hash FROM Member WHERE role = "chairperson"')
result = cursor.fetchone()
stored_hash = result[0]

if isinstance(stored_hash, str):
    stored_hash = stored_hash.encode('utf-8')

print('Testing passwords for chairperson account:')

# Test Admin@123
test1 = bcrypt.checkpw('Admin@123'.encode('utf-8'), stored_hash)
print(f'Admin@123: {test1}')

# Test Member@2009
test2 = bcrypt.checkpw('Member@2009'.encode('utf-8'), stored_hash)
print(f'Member@2009: {test2}')

conn.close()
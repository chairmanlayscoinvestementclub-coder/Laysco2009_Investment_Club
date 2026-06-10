from database import Database
import bcrypt

db = Database()

# Check admin accounts
admins = db.execute_query('SELECT member_id, first_name, last_name, email, password_hash FROM Member WHERE role IN ("chairperson", "treasurer", "secretary")')
print('Admin accounts:')
for admin in admins:
    print(f'{admin["role"]}: {admin["email"]} - Password hash exists: {bool(admin["password_hash"])}')

# Test password verification
if admins:
    stored_hash = admins[0]['password_hash']
    if isinstance(stored_hash, str):
        stored_hash = stored_hash.encode('utf-8')

    test_password = 'Admin@123'
    result = bcrypt.checkpw(test_password.encode('utf-8'), stored_hash)
    print(f'Password "Admin@123" valid: {result}')

    test_password2 = 'Member@2009'
    result2 = bcrypt.checkpw(test_password2.encode('utf-8'), stored_hash)
    print(f'Password "Member@2009" valid: {result2}')
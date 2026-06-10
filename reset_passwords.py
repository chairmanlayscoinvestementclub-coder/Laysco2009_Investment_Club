import bcrypt
from database import Database

# Default password
default_password = 'Admin@123'
salt = bcrypt.gensalt()
hashed_password = bcrypt.hashpw(default_password.encode('utf-8'), salt)

db = Database()

# Update all members' passwords
db.execute_query('UPDATE Member SET password_hash = ?', (hashed_password.decode('utf-8'),))

print("✅ All member passwords have been reset to 'Admin@123'")
print("You can now log in with any member's email and password 'Admin@123'")
import sqlite3
from werkzeug.security import generate_password_hash, check_password_hash

conn = sqlite3.connect('laysco2009.db')
conn.row_factory = sqlite3.Row
cursor = conn.cursor()

print("="*70)
print("🔍 LOGIN DEBUGGING - CHECKING PASSWORD HASHES")
print("="*70)

# Get some admin and member accounts
print("\n1️⃣  ADMIN ACCOUNT PASSWORDS:")
print("-" * 70)
admins = cursor.execute(
    "SELECT member_id, first_name, email, password_hash FROM Member WHERE role IN ('chairperson', 'treasurer', 'secretary') LIMIT 1"
).fetchall()

for admin in admins:
    print(f"Member ID: {admin['member_id']}")
    print(f"Email: {admin['email']}")
    print(f"First Name: {admin['first_name']}")
    print(f"Password Hash: {admin['password_hash'][:50]}...")
    
    # Try checking a password
    test_password = "Admin@123"
    try:
        result = check_password_hash(admin['password_hash'], test_password)
        print(f"✅ Password check ('{test_password}'): {result}")
    except Exception as e:
        print(f"❌ Error checking password: {e}")

print("\n2️⃣  MEMBER ACCOUNT PASSWORDS:")
print("-" * 70)
members = cursor.execute(
    "SELECT member_id, first_name, email, phone, password_hash FROM Member WHERE member_id LIKE 'L%' LIMIT 1"
).fetchall()

for member in members:
    print(f"Member ID: {member['member_id']}")
    print(f"Name: {member['first_name']}")
    print(f"Email: {member['email']}")
    print(f"Phone: {member['phone']}")
    print(f"Password Hash: {member['password_hash'][:50]}...")
    
    # Try checking a password
    test_password = "Member@2009"
    try:
        result = check_password_hash(member['password_hash'], test_password)
        print(f"✅ Password check ('{test_password}'): {result}")
    except Exception as e:
        print(f"❌ Error checking password: {e}")

print("\n3️⃣  SIMULATING LOGIN QUERIES:")
print("-" * 70)

# Test email login for admin
print("\nTest 1: Admin login with email")
admin_email = "chair@laysco2009.org"
query = "SELECT * FROM Member WHERE email = ? AND status = 'active'"
result = cursor.execute(query, (admin_email.lower(),)).fetchone()
if result:
    print(f"✅ Query found member: {result['member_id']} - {result['first_name']}")
else:
    print(f"❌ Query found no member")

# Test phone login for member
print("\nTest 2: Member login with phone")
member_phone = "256778304125"
query = "SELECT * FROM Member WHERE phone = ? AND status = 'active' AND member_id LIKE 'L%'"
result = cursor.execute(query, (member_phone,)).fetchone()
if result:
    print(f"✅ Query found member: {result['member_id']} - {result['first_name']}")
else:
    print(f"❌ Query found no member")

# Test email login for member
print("\nTest 3: Member login with email")
member_email = "l001@laysco2009.org"
query = "SELECT * FROM Member WHERE email = ? AND status = 'active'"
result = cursor.execute(query, (member_email.lower(),)).fetchone()
if result:
    print(f"✅ Query found member: {result['member_id']} - {result['first_name']}")
else:
    print(f"❌ Query found no member")

print("\n" + "="*70)
conn.close()

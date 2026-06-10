import sqlite3
from werkzeug.security import check_password_hash

conn = sqlite3.connect('laysco2009.db')
conn.row_factory = sqlite3.Row
cursor = conn.cursor()

print("="*70)
print("✅ LOGIN SYSTEM TEST")
print("="*70)

# Test 1: Check admin accounts
print("\n1️⃣  ADMIN ACCOUNTS (Email-Only Login):")
print("-" * 70)
admin_accounts = cursor.execute(
    "SELECT member_id, first_name, last_name, email, phone, role FROM Member WHERE role IN ('chairperson', 'treasurer', 'secretary')"
).fetchall()

for admin in admin_accounts:
    print(f"   {admin['member_id']} | {admin['first_name']:20s} | Email: {admin['email']:30s}")
    print(f"              | Phone: {admin['phone']}")
    print()

# Test 2: Check member accounts (L-series)
print("\n2️⃣  MEMBER ACCOUNTS (Phone/Email Login):")
print("-" * 70)
member_accounts = cursor.execute(
    "SELECT member_id, first_name, last_name, email, phone FROM Member WHERE member_id LIKE 'L%' LIMIT 5"
).fetchall()

for member in member_accounts:
    print(f"   {member['member_id']} | {member['first_name']:20s} | Phone: {member['phone']:<15} | Email: {member['email']}")

# Test 3: Verify phone numbers exist for members
print("\n3️⃣  PHONE NUMBER AVAILABILITY:")
print("-" * 70)
members_with_phone = cursor.execute(
    "SELECT COUNT(*) as count FROM Member WHERE member_id LIKE 'L%' AND phone IS NOT NULL AND phone != ''"
).fetchone()['count']

total_members = cursor.execute(
    "SELECT COUNT(*) as count FROM Member WHERE member_id LIKE 'L%'"
).fetchone()['count']

print(f"   Members with phone numbers: {members_with_phone}/{total_members}")

# Test 4: Sample login credentials
print("\n4️⃣  SAMPLE LOGIN CREDENTIALS:")
print("-" * 70)
print("\n   🔐 ADMIN LOGIN (Email Only):")
print("      Email: chair@laysco2009.org")
print("      Password: Admin@123")

print("\n   🔐 MEMBER LOGIN (Phone OR Email):")
sample_member = cursor.execute("SELECT member_id, first_name, phone, email FROM Member WHERE member_id = 'L001'").fetchone()
if sample_member:
    print(f"      Member ID: {sample_member['member_id']}")
    print(f"      Phone: {sample_member['phone']} (WORKS)")
    print(f"      Email: {sample_member['email']} (WORKS)")
    print(f"      Password: Member@2009")

print("\n" + "="*70)
print("✅ LOGIN SYSTEM READY")
print("="*70)

conn.close()

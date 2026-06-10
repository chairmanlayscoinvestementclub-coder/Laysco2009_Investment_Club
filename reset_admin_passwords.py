import sqlite3
from werkzeug.security import generate_password_hash

conn = sqlite3.connect('laysco2009.db')
cursor = conn.cursor()

print("="*70)
print("🔧 RESETTING ADMIN PASSWORDS")
print("="*70)

# New admin password
admin_password = "Admin@123"
password_hash = generate_password_hash(admin_password)

print(f"\nGenerating new password hash for: {admin_password}")
print(f"Hash: {password_hash[:50]}...\n")

# Update admin accounts
admin_accounts = [
    ('0050', 'Chairperson'),
    ('0051', 'Secretary'),
    ('0052', 'Treasurer'),
]

for member_id, role in admin_accounts:
    cursor.execute(
        "UPDATE Member SET password_hash = ? WHERE member_id = ?",
        (password_hash, member_id)
    )
    print(f"✅ Updated {member_id} ({role}) password")

conn.commit()
conn.close()

print("\n" + "="*70)
print("✅ ADMIN PASSWORDS RESET SUCCESSFULLY")
print("="*70)
print("\nAdmin Login Credentials:")
print("  Email: chair@laysco2009.org")
print("  Password: Admin@123")
print("\nMember Login Credentials:")
print("  Phone: 256778304125 or Email: l001@laysco2009.org")
print("  Password: Member@2009")
print("="*70)

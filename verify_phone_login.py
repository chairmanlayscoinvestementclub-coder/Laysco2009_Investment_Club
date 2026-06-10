import sqlite3

conn = sqlite3.connect('laysco2009.db')
cursor = conn.cursor()

# Get sample members to verify phone numbers
cursor.execute('''
    SELECT member_id, first_name, last_name, phone FROM Member 
    WHERE member_id IN ('L001', 'L025', 'L009', 'L035', 'L013', 'L038') 
    ORDER BY member_id
''')

rows = cursor.fetchall()
print("="*70)
print("✅ PHONE NUMBERS VERIFICATION")
print("="*70)
print(f"{'Member ID':<12} | {'Name':<40} | {'Phone Number':<15}")
print("-"*70)
for row in rows:
    member_id, first_name, last_name, phone = row
    name = f"{first_name} {last_name}"
    print(f"{member_id:<12} | {name:<40} | {phone:<15}")

# Count members with phone numbers
cursor.execute('SELECT COUNT(*) as total FROM Member WHERE phone IS NOT NULL AND phone != ""')
total_with_phone = cursor.fetchone()[0]

cursor.execute('SELECT COUNT(*) as total FROM Member')
total_members = cursor.fetchone()[0]

print("\n" + "="*70)
print(f"Members with phone numbers: {total_with_phone}/{total_members}")
print("="*70)

conn.close()

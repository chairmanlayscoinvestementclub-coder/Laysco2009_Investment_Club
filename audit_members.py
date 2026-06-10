import sqlite3
import re

conn = sqlite3.connect('laysco2009.db')
cursor = conn.cursor()

# Get all members currently in database
cursor.execute('SELECT member_id FROM Member ORDER BY member_id')
db_members = set(row[0] for row in cursor.fetchall())

print("="*70)
print("AUDIT: CHECKING ALL MEMBERS IN SAVINGS FILES")
print("="*70)

# 2022 members
members_2022 = {'L001', 'L002', 'L003', 'L005', 'L007', 'L008', 'L009', 'L010', 
                'L011', 'L013', 'L014', 'L015', 'L016', 'L018', 'L019', 'L020', 
                'L024', 'L025', 'L026', 'L028', 'L029', 'L030', 'L032', 'L033', 
                'L035', 'L036', 'L038', 'L041', 'L043'}

# 2024 members  
members_2024 = {'L001', 'L005', 'L008', 'L009', 'L011', 'L013', 'L014', 'L015',
                'L020', 'L024', 'L033', 'L035', 'L036', 'L038', 'L041', 'L043',
                'L046'}  # L046 maps to L015

# 2025 members
members_2025 = {'L009', 'L013', 'L014', 'L020', 'L035', 'L038', 'L041', 'L043'}

print(f"\n📊 MEMBER STATISTICS:")
print(f"   Total unique members in database: {len(db_members)}")
print(f"   Members in 2022 data: {len(members_2022)}")
print(f"   Members in 2024 data: {len(members_2024)}")  
print(f"   Members in 2025 data: {len(members_2025)}")

# Check for missing members
all_years = members_2022 | members_2024 | members_2025
all_years.discard('L046')  # Remove L046 since it maps to L015

missing_from_db = all_years - db_members
print(f"\n❌ Missing from database: {missing_from_db if missing_from_db else 'NONE'}")

# Check each year
print("\n" + "="*70)
print("2022 SAVINGS DATA STATUS")
print("="*70)
missing_2022 = members_2022 - db_members
in_db_2022 = members_2022 & db_members
print(f"✅ In Database ({len(in_db_2022)}): {', '.join(sorted(in_db_2022))}")
if missing_2022:
    print(f"❌ Missing ({len(missing_2022)}): {', '.join(sorted(missing_2022))}")

print("\n" + "="*70)
print("2024 SAVINGS DATA STATUS")
print("="*70)
members_2024_real = (members_2024 - {'L046'}) | {'L015'}  # Convert L046 to L015
missing_2024 = members_2024_real - db_members
in_db_2024 = members_2024_real & db_members
print(f"✅ In Database ({len(in_db_2024)}): {', '.join(sorted(in_db_2024))}")
if missing_2024:
    print(f"❌ Missing ({len(missing_2024)}): {', '.join(sorted(missing_2024))}")

print("\n" + "="*70)
print("2025 SAVINGS DATA STATUS")
print("="*70)
missing_2025 = members_2025 - db_members
in_db_2025 = members_2025 & db_members
print(f"✅ In Database ({len(in_db_2025)}): {', '.join(sorted(in_db_2025))}")
if missing_2025:
    print(f"❌ Missing ({len(missing_2025)}): {', '.join(sorted(missing_2025))}")

print("\n" + "="*70)
print("📋 MEMBERS ACTIVE IN DIFFERENT PERIODS:")
print("="*70)
only_2022 = members_2022 - members_2024 - members_2025
only_2024 = members_2024 - members_2022 - members_2025
only_2025 = members_2025 - members_2022 - members_2024
in_2022_and_2024 = (members_2022 & members_2024) - members_2025
in_2022_and_2025 = (members_2022 & members_2025) - members_2024
in_2024_and_2025 = (members_2024 & members_2025) - members_2022
in_all_three = members_2022 & members_2024 & members_2025

print(f"\nActive in all 3 years (2022-2025): {len(in_all_three)}")
if in_all_three:
    print(f"  {', '.join(sorted(in_all_three))}")

print(f"\nActive in 2022 & 2024 (inactive in 2025): {len(in_2022_and_2024)}")
if in_2022_and_2024:
    print(f"  {', '.join(sorted(in_2022_and_2024))}")

print(f"\nActive in 2022 & 2025 (skipped 2024): {len(in_2022_and_2025)}")
if in_2022_and_2025:
    print(f"  {', '.join(sorted(in_2022_and_2025))}")

print(f"\nActive in 2024 & 2025 (new/rejoined): {len(in_2024_and_2025)}")
if in_2024_and_2025:
    print(f"  {', '.join(sorted(in_2024_and_2025))}")

print(f"\nActive only in 2022 (inactive): {len(only_2022)}")
if only_2022:
    for mid in sorted(only_2022):
        cursor.execute('SELECT first_name, last_name FROM Member WHERE member_id = ?', (mid,))
        res = cursor.fetchone()
        name = f"{res[0]} {res[1]}" if res else "Unknown"
        print(f"  {mid}: {name}")

conn.close()

print("\n" + "="*70)
print("✅ AUDIT COMPLETE")
print("="*70)

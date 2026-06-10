import sqlite3
import re
from datetime import datetime
import hashlib

conn = sqlite3.connect('laysco2009.db')
cursor = conn.cursor()

# Extract all data from load_2022_savings.py
raw_data = """
Date 	Reference	Description	Members ID	Debit (Ugx)
07 December 2021	income	Cash deposit (Membership)	cash	875,000.00
18 December 2021	income	Monthly contribution	L005	100,000.00
23 December 2021	income	Monthly contribution( Jan,Feb,March)	L011	150,000.00
18 December 2021	income	Monthly contribution(Olara morris) Jan 2022	L035	100,000.00
12 January 2022	income	Monthly contribution( ocak morris) Jan 2022	L008	100,000.00
12 January 2022	income	Monthly contribution	L025	50,000.00
18 January 2022	income	Monthly contribution	L018	50,000.00
19 January 2022	income	Monthly contribution	L020	50,000.00
25 January 2022	Expense	Account maintenance fees	Expense	
25 January 2022	Expense	Govt excise duty	Expense	
29 January 2022	income	Monthly contribution	L013	50,000.00
04 February 2022	income	Monthly contribution	L002	50,000.00
04 February 2022	income	Monthly contribution	L033	50,000.00
05 February 2022	income	Monthly contribution	L016	50,000.00
05 February 2022	income	Monthly contribution	L003	100,000.00
08 February 2022	income	Monthly contribution	L010	50,000.00
08 February 2022	income	Monthly contribution (Opiyo Emmy) Jan	L026	25,000.00
08 February 2022	income	Monthly contribution(Olanya Richard) Jan	L007	25,000.00
09 February 2022	income	Monthly contribution(Ongwech George ) Jan	L024	50,000.00
09 February 2022	income	Monthly contribution(Matovu Peter)  Jan	L019	25,000.00
10 February 2022	income	Monthly contribution(Omara alfred Joe) Jan	L014	25,000.00
10 February 2022	income	Monthly contribution(Ooola Stephen) Jan	L030	25,000.00
10 February 2022	income	Monthly contribution(Alban odong)	L032	50,000.00
18 February 2022	Income	Monthly contribution(Kidega Simon) Feb	L038	105,000.00
24 February 2022	income	Monthly contribution(Viera Patrick) Feb	L036	25,000.00
01 June 2022	income	Monthly contribution(Ooola Stephen) Feb,March, April with fine	L030	90,000.00
07 May 2022	income	Monthly contribution(Toolit Adolf)FineJan,Feb,March , April	L029	115,000
15 March 2022	income	Monthly contribution(Opiyo emmy  )and fine Feb	L026	30,000
23 March 2022	income	Monthly contribution(Opio Innocent  ) March	L005	100,000.00
26 March 2022	income	Monthly contribution(Odoki Denis  ) March	L001	100,000.00
16 May 2022	income	Monthly contribution(Opiyo Denis olweny)Jan,Feb,March , April	L028	150,000.00
17 May 2022	income	Monthly contribution(ongena Ivan)  March	L041	150,000.00
04 May 2022	income	Monthly contribution( Odongping Brian Olwedo) March and April 	L025	150,000.00
04 May 2022	income	Monthly contribution(Olara morris) Fine Feb, March	L035	10,000
02 July 2022	income	Monthly contribution(Bodo kizito  ) Jan to July	L043	700,000.00
11 June 2022	income	Monthly contribution(Alban odong)	L032	55,000.00
11 July 2022	income	Monthly contribution(Alban odong)	L032	110,000.00
10 August 2022	income	Monthly contribution(Alban odong)	L032	50,000.00
08 October 2022	income	Monthly contribution(Alban odong)	L032	50,000.00
10 November 2022	income	Monthly contribution(Alban odong)	L032	50,000.00
"""

# Member ID to name mapping (extracted from descriptions)
member_names = {
    'L001': 'Odoki Denis',
    'L002': 'Oneka Samuel',
    'L003': 'Okwera Willy',
    'L004': 'Edward Otika',
    'L005': 'Opio Innocent Yesse',
    'L007': 'Olanya Richard',
    'L008': 'Ocak Morris',
    'L009': 'Onen Nelson Mandela',
    'L010': 'Okot Daniel Gideon',
    'L011': 'Ocen Jacob',
    'L013': 'Okema Jacob',
    'L014': 'Omara Alfred Joe',
    'L015': 'Okello Jacob Okema',
    'L016': 'Toorac Ronald Fred',
    'L018': 'Omoya Charles Oyet',
    'L019': 'Matovu Peter',
    'L020': 'Opiyo Kennedy',
    'L024': 'Ongwech George',
    'L025': 'Odongpiny Brian Olwedo',
    'L026': 'Opiyo Emmy',
    'L028': 'Opiyo Denis Olweny',
    'L029': 'Toolit Adolf',
    'L030': 'Ooola Stephen',
    'L032': 'Alban Odong',
    'L033': 'Bongomin Occident',
    'L035': 'Olara Morris',
    'L036': 'Akena Patrick Viera',
    'L038': 'Kidega Simon',
    'L041': 'Ongena Ivan',
    'L043': 'Bodo Kizito',
}

# Parse the raw data
transactions = {}
for line in raw_data.strip().split('\n')[1:]:
    parts = [p.strip() for p in line.split('\t')]
    if len(parts) >= 4 and parts[1].lower() == 'income' and parts[3]:
        member_id = parts[3]
        if member_id in member_names:
            date_str = parts[0]
            try:
                date_obj = datetime.strptime(date_str, '%d %B %Y')
                date_iso = date_obj.date().isoformat()
                description = parts[2]
                amount_str = parts[4] if len(parts) > 4 else '0'
                amount = float(amount_str.replace(',', ''))
                
                if member_id not in transactions:
                    transactions[member_id] = []
                transactions[member_id].append((date_iso, amount, description))
            except:
                pass

print("="*60)
print("CHECKING FOR MISSING MEMBERS FROM 2022 SAVINGS")
print("="*60)

# Check which members exist and which are missing
missing_members = []
existing_members = []

for member_id in sorted(transactions.keys()):
    cursor.execute('SELECT member_id, first_name, last_name FROM Member WHERE member_id = ?', (member_id,))
    result = cursor.fetchone()
    if result:
        existing_members.append(member_id)
    else:
        missing_members.append(member_id)

print(f"\n✅ Existing members: {len(existing_members)}")
if existing_members:
    print(f"   {', '.join(existing_members)}")

print(f"\n❌ Missing members: {len(missing_members)}")
if missing_members:
    print(f"   {', '.join(missing_members)}")

# Add missing members
password_hash = hashlib.sha256('password123'.encode()).hexdigest()

print("\n" + "="*60)
print("ADDING MISSING MEMBERS")
print("="*60)

for member_id in missing_members:
    name = member_names.get(member_id, 'Unknown')
    name_parts = name.split()
    first_name = name_parts[0]
    last_name = ' '.join(name_parts[1:]) if len(name_parts) > 1 else ''
    
    # Get first transaction date for date_joined
    first_date = transactions[member_id][0][0] if transactions[member_id] else '2022-01-01'
    
    try:
        cursor.execute('''
            INSERT INTO Member (member_id, first_name, last_name, email, phone, password_hash, date_joined, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (member_id, first_name, last_name, f'{member_id}@laysco2009.club', '', password_hash, first_date, 'inactive'))
        print(f"✅ Added: {member_id} - {name}")
    except Exception as e:
        print(f"❌ Error adding {member_id}: {e}")

conn.commit()

# Now load savings for all members
print("\n" + "="*60)
print("LOADING SAVINGS RECORDS")
print("="*60)

total_inserted = 0
for member_id in sorted(transactions.keys()):
    member_records = transactions[member_id]
    inserted = 0
    total_amount = 0
    current_balance = 0.0
    
    # Get starting balance from before 2022
    cursor.execute('''
        SELECT MAX(balance_after) FROM Savings 
        WHERE member_id = ? AND status = 'approved' AND date < '2022-01-01'
    ''', (member_id,))
    result = cursor.fetchone()
    current_balance = float(result[0]) if result and result[0] else 0.0
    
    for date_iso, amount, description in sorted(member_records):
        # Check for duplicates
        cursor.execute('''
            SELECT 1 FROM Savings 
            WHERE member_id = ? AND date = ? AND amount = ? 
        ''', (member_id, date_iso, amount))
        
        if not cursor.fetchone():
            current_balance += amount
            total_amount += amount
            try:
                cursor.execute('''
                    INSERT INTO Savings (member_id, amount, date, description, balance_after, status, recorded_by)
                    VALUES (?, ?, ?, ?, ?, 'approved', NULL)
                ''', (member_id, amount, date_iso, description, current_balance))
                inserted += 1
                total_inserted += 1
            except Exception as e:
                print(f"  Error inserting for {member_id}: {e}")
    
    if inserted > 0:
        print(f"{member_id} ({member_names.get(member_id, 'Unknown')}): {inserted} records, Total: UGX {total_amount:,.2f}")

conn.commit()
conn.close()

print("\n" + "="*60)
print(f"✅ COMPLETE! Total {total_inserted} savings records loaded")
print("="*60)

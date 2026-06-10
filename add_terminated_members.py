import database
from datetime import datetime

db = database.Database()

# Members to add
members_to_add = [
    {'member_id': 'L002', 'first_name': 'Samuel', 'last_name': 'Oneka', 'email': 'samuel.oneka@example.com', 'phone': '0700000002'},
    {'member_id': 'L007', 'first_name': 'Richard', 'last_name': 'Olanya', 'email': 'richard.olanya@example.com', 'phone': '0700000007'},
    {'member_id': 'L018', 'first_name': 'Charles', 'last_name': 'Omoya', 'email': 'charles.omoya@example.com', 'phone': '0700000018'},
]

# Default password hash (for 'password')
default_hash = '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/LewdBPj6fMJyUqQwO'  # bcrypt hash for 'password'

for member in members_to_add:
    # Check if already exists
    existing = db.execute_query("SELECT member_id FROM Member WHERE member_id = ?", (member['member_id'],))
    if existing:
        print(f"Member {member['member_id']} already exists")
        continue
    
    # Insert
    insert_query = """
    INSERT INTO Member (member_id, first_name, last_name, email, phone, password_hash, date_joined, status)
    VALUES (?, ?, ?, ?, ?, ?, ?, 'active')
    """
    date_joined = datetime.now().strftime('%Y-%m-%d')
    db.execute_query(insert_query, (
        member['member_id'], member['first_name'], member['last_name'], 
        member['email'], member['phone'], default_hash, date_joined
    ))
    print(f"Added member {member['member_id']}: {member['first_name']} {member['last_name']}")

print("Members added successfully")
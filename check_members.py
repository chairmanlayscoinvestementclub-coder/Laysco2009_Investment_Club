from database import Database
db = Database()
result = db.execute_query('SELECT COUNT(*) as count FROM Member', fetch_one=True)
print(f'Members in database: {result["count"]}')

# Also show first few members
members = db.execute_query('SELECT member_id, first_name, last_name, email FROM Member LIMIT 5')
print('First 5 members:')
for member in members:
    print(f'  {member["member_id"]}: {member["first_name"]} {member["last_name"]} - {member["email"]}')
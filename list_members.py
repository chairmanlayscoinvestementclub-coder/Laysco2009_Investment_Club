from database import Database

db = Database()
members = db.execute_query('SELECT member_id, first_name, last_name, email, role FROM Member')
print('Members:')
for m in members:
    print(f'{m["member_id"]}: {m["first_name"]} {m["last_name"]} - {m["email"]} ({m["role"]})')
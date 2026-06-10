import database

db = database.Database()

result = db.execute_query("SELECT * FROM Member WHERE member_id IN ('L002', 'L007', 'L018')")
if result:
    for member in result:
        print(f"Found: {member['member_id']} - {member['first_name']} {member['last_name']} - Status: {member['status']}")
else:
    print("Members not found")
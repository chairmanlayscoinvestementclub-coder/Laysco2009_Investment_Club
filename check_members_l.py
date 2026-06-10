import database

db = database.Database()

result = db.execute_query("SELECT member_id FROM Member WHERE member_id LIKE 'L%' LIMIT 5")
if result:
    print("Sample L members:", [row['member_id'] for row in result])
else:
    print("No L members found")

result = db.execute_query("SELECT COUNT(*) as count FROM Member", fetch_one=True)
total_members = result['count'] if result else 0
print(f"Total members: {total_members}")
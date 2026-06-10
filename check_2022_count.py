import database

db = database.Database()

result = db.execute_query("SELECT COUNT(*) as count FROM Savings WHERE SUBSTR(date, 1, 4) = '2022'", fetch_one=True)
count_2022 = result['count'] if result else 0

result = db.execute_query("SELECT COUNT(*) as count FROM Savings", fetch_one=True)
total = result['count'] if result else 0

print(f"2022 savings records: {count_2022}")
print(f"Total savings records: {total}")
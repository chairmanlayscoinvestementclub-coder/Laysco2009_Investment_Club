from database import Database

db = Database()
savings = db.execute_query('SELECT * FROM Savings WHERE member_id = 5 ORDER BY date DESC LIMIT 1')
print('Type of savings:', type(savings))
print('Savings:', savings)
if savings:
    print('Type of first item:', type(savings[0]))
    print('First item:', savings[0])
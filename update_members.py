import sqlite3

conn = sqlite3.connect('laysco2009.db')
cur = conn.cursor()

# Update savings member_id
cur.execute('UPDATE Savings SET member_id = "L004" WHERE member_id = "L045"')
cur.execute('UPDATE Savings SET member_id = "L015" WHERE member_id = "L046"')

# Delete duplicate members
cur.execute('DELETE FROM Member WHERE member_id = "L045"')
cur.execute('DELETE FROM Member WHERE member_id = "L046"')

conn.commit()

print('Updated savings and deleted duplicate members.')

# Check
print('Remaining members:')
rows = cur.execute('SELECT member_id, first_name, last_name FROM Member WHERE member_id IN ("L004", "L015", "L016", "L044", "L045", "L046") ORDER BY member_id').fetchall()
for row in rows:
    print(row)

print('Savings counts:')
rows = cur.execute('SELECT member_id, COUNT(*) as cnt FROM Savings WHERE member_id IN ("L004", "L015", "L016", "L044", "L045", "L046") GROUP BY member_id ORDER BY member_id').fetchall()
for row in rows:
    print(row)

conn.close()
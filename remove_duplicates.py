import database

db = database.Database()

# First, check for duplicates
check_query = """
SELECT member_id, date, amount, COUNT(*) as count
FROM Savings
GROUP BY member_id, date, amount
HAVING COUNT(*) > 1
ORDER BY member_id, date
"""

duplicates = db.execute_query(check_query)
if duplicates:
    print(f"Found {len(duplicates)} duplicate groups:")
    for dup in duplicates:
        print(f"Member {dup['member_id']}: {dup['date']} - UGX {dup['amount']} - {dup['count']} times")
else:
    print("No duplicates found")

# Now, remove duplicates, keeping the one with smallest savings_id
delete_query = """
DELETE FROM Savings 
WHERE savings_id NOT IN (
    SELECT MIN(savings_id) 
    FROM Savings 
    GROUP BY member_id, date, amount
)
"""

try:
    result = db.execute_query(delete_query)
    print(f"Deleted {result.rowcount if hasattr(result, 'rowcount') else 'unknown'} duplicate records")
except Exception as e:
    print(f"Error deleting duplicates: {e}")

# Check total after
total_query = "SELECT COUNT(*) as count FROM Savings"
total = db.execute_query(total_query, fetch_one=True)
print(f"Total savings records after cleanup: {total['count'] if total else 0}")
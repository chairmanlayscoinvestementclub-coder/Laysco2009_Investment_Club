import database

# Initialize the database connection
db = database.Database()

# Check for any remaining 2022 savings
check_query = """
SELECT COUNT(*) as count FROM Savings
WHERE SUBSTR(date, 1, 4) = '2022'
"""

try:
    result = db.execute_query(check_query, fetch_one=True)
    count = result['count'] if result else 0
    print(f"Remaining 2022 savings records: {count}")
    
    # Also check total savings
    total_query = "SELECT COUNT(*) as count FROM Savings"
    total_result = db.execute_query(total_query, fetch_one=True)
    total = total_result['count'] if total_result else 0
    print(f"Total savings records: {total}")
except Exception as e:
    print(f"Error checking: {e}")
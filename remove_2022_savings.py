import database

# Initialize the database connection
db = database.Database()

# Delete all savings records for the year 2022
delete_query = """
DELETE FROM Savings
WHERE SUBSTR(date, 1, 4) = '2022'
"""

try:
    # Execute the delete query
    result = db.execute_query(delete_query)
    print(f"Successfully deleted {result.rowcount if hasattr(result, 'rowcount') else 'unknown number of'} savings records for 2022.")
except Exception as e:
    print(f"Error deleting 2022 savings: {e}")
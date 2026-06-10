import sqlite3
from datetime import datetime

def migrate_fines():
    conn = sqlite3.connect('laysco2009.db')
    cursor = conn.cursor()

    # Get all savings records where description contains 'fine'
    cursor.execute("SELECT savings_id, member_id, amount, date, description FROM Savings WHERE description LIKE '%fine%'")
    fines = cursor.fetchall()

    for fine in fines:
        savings_id, member_id, amount, date, description = fine

        # Insert into Fines table
        cursor.execute("""
            INSERT INTO Fines (member_id, amount, date_paid, description)
            VALUES (?, ?, ?, ?)
        """, (member_id, amount, date, description))

        # Delete from Savings
        cursor.execute("DELETE FROM Savings WHERE savings_id = ?", (savings_id,))

    conn.commit()
    conn.close()
    print(f"Migrated {len(fines)} fine records to Fines table.")

if __name__ == "__main__":
    migrate_fines()
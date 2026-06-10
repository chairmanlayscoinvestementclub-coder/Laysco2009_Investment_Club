import sqlite3

DB_PATH = 'laysco2009.db'

DUPLICATE_QUERY = '''
SELECT member_id, date, amount, COUNT(*) as count
FROM Savings
WHERE SUBSTR(date, 1, 4) = '2022'
GROUP BY member_id, date, amount
HAVING COUNT(*) > 1
ORDER BY member_id, date, amount
'''

DELETE_DUPLICATES_QUERY = '''
DELETE FROM Savings
WHERE savings_id NOT IN (
    SELECT MIN(savings_id)
    FROM Savings
    WHERE SUBSTR(date, 1, 4) = '2022'
    GROUP BY member_id, date, amount
)
AND SUBSTR(date, 1, 4) = '2022'
'''

COUNT_2022_QUERY = "SELECT COUNT(*) as count FROM Savings WHERE SUBSTR(date, 1, 4) = '2022'"


def main():
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()

        print('Checking 2022 savings for duplicate entries...')
        cur.execute(DUPLICATE_QUERY)
        duplicates = cur.fetchall()

        if duplicates:
            print(f'Found {len(duplicates)} duplicate groups in 2022:')
            for dup in duplicates:
                print(f"  Member {dup['member_id']} | Date {dup['date']} | Amount UGX {dup['amount']} | Count {dup['count']}")
        else:
            print('No duplicate 2022 savings entries found.')

        cur.execute(COUNT_2022_QUERY)
        before_count = cur.fetchone()['count']
        print(f'2022 savings record count before cleanup: {before_count}')

        print('Removing duplicate 2022 savings entries while keeping one record per member/date/amount...')
        cur.execute(DELETE_DUPLICATES_QUERY)
        removed = cur.rowcount
        conn.commit()

        cur.execute(COUNT_2022_QUERY)
        after_count = cur.fetchone()['count']

        print(f'Removed {removed} duplicate savings records from 2022.')
        print(f'2022 savings record count after cleanup: {after_count}')

        if duplicates and before_count - after_count != removed:
            print('Warning: expected removed count does not match change in total count.')


if __name__ == '__main__':
    main()

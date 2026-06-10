from database import Database


def main():
    db = Database()
    invalid_savings = db.execute_query(
        "SELECT * FROM Savings WHERE description IS NULL OR TRIM(description) = '' OR LOWER(description) NOT LIKE '%saving%'"
    )

    if not invalid_savings:
        print('No invalid savings entries found.')
        return

    print(f'Found {len(invalid_savings)} invalid savings entries. Removing them...')
    for entry in invalid_savings:
        savings_id = entry['savings_id']
        member_id = entry['member_id']
        amount = entry['amount']
        description = entry['description'] or ''

        print(f' - Removing savings_id={savings_id} for member={member_id} amount=UGX {amount}')
        db.execute_query('DELETE FROM Savings WHERE savings_id = ?', (savings_id,))
        db.log_audit(
            member_id,
            'INVALID_SAVINGS_REMOVED',
            f'Removed invalid savings entry {savings_id} for member {member_id}: {description.strip()}',
            amount
        )

    db.refresh_club_total_savings()
    print('Club total savings refreshed from approved entries.')


if __name__ == '__main__':
    main()

import sqlite3
from datetime import datetime

LEGACY_MEMBER_MAP = {
    'L046': 'L015',
}

SAVING_ENTRIES = [
    ('05-Feb-25', 'L013', 75000.00, 'Monthly contribution(Okema Jacob )'),
    ('06-Feb-25', 'L041', 100000.00, 'Monthly contribution(Ongena Ivan)'),
    ('01-Mar-25', 'L013', 75000.00, 'Monthly contribution(Okema Jacob )'),
    ('10-Mar-25', 'L020', 300000.00, 'Monthly contribution(Opiyo kennedy)'),
    ('22-Mar-25', 'L014', 225000.00, 'Monthly contribution(Omara alfred Joe)'),
    ('26-Mar-25', 'L013', 75000.00, 'Monthly contribution(Okema Jacob )'),
    ('10-Apr-25', 'L038', 400000.00, 'Monthly contribution( kidega Simon)'),
    ('12-Apr-25', 'L009', 200000.00, 'Monthly contribution(Onen Nelson Mandela)'),
    ('07-May-25', 'L035', 400000.00, 'Monthly contribution and 25k fine(OLARA MORRIS )'),
    ('09-May-25', 'L043', 400000.00, 'Monthly contribution( Bodo Kizito)'),
    ('31-May-25', 'L013', 150000.00, 'Monthly contribution(Okema Jacob )'),
    ('18-Jun-25', 'L014', 100000.00, 'Monthly contribution(Omara alfred Joe)'),
    ('23-Jun-25', 'L013', 75000.00, 'Monthly contribution(Okema Jacob )'),
    ('09-Aug-25', 'L013', 75000.00, 'Monthly contribution(Okema Jacob )'),
    ('25-Aug-25', 'L013', 75000.00, 'Monthly contribution(Okema Jacob )'),
    ('01-Sep-25', 'L035', 400000.00, 'Monthly contribution and 15k fine(OLARA MORRIS )'),
    ('27-Sep-25', 'L013', 75000.00, 'Monthly contribution(Okema Jacob )'),
    ('16-Oct-25', 'L013', 150000.00, 'Monthly contribution(Okema Jacob )'),
    ('04-Nov-25', 'L013', 75000.00, 'Monthly contribution(Okema Jacob )'),
    ('19-Nov-25', 'L013', 75000.00, 'Monthly contribution(Okema Jacob )'),
    ('20-Nov-25', 'L014', 125000.00, 'Monthly contribution(Omara alfred Joe)'),
    ('05-Dec-25', 'L013', 75000.00, 'Monthly contribution(Okema Jacob )'),
    ('08-Dec-25', 'L009', 100000.00, 'Monthly contribution(Onen Nelson Mandela)'),
    ('08-Dec-25', 'L035', 200000.00, 'Monthly contribution(OLARA MORRIS )'),
    ('15-Dec-25', 'L035', 400000.00, 'Monthly contribution and 15k fine(OLARA MORRIS )'),
]


def parse_date(input_date: str) -> str:
    return datetime.strptime(input_date, '%d-%b-%y').date().isoformat()


def normalize_member_id(member_id: str) -> str:
    if member_id:
        return LEGACY_MEMBER_MAP.get(member_id, member_id)
    raise ValueError('Member ID is required for 2025 savings.')


def load_savings(db_path='laysco2009.db'):
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    balances = {}
    for _, member_id, _, _ in SAVING_ENTRIES:
        normalized_member_id = normalize_member_id(member_id)
        if normalized_member_id not in balances:
            row = cursor.execute(
                "SELECT MAX(balance_after) FROM Savings WHERE member_id = ? AND status = 'approved' AND date < '2025-01-01'",
                (normalized_member_id,),
            ).fetchone()
            balances[normalized_member_id] = float(row[0]) if row and row[0] is not None else 0.0

    inserted = 0
    for entry in sorted(SAVING_ENTRIES, key=lambda x: (parse_date(x[0]), x[1], x[2])):
        date_text, raw_member_id, amount, description = entry
        member_id = normalize_member_id(raw_member_id)
        date_iso = parse_date(date_text)

        existing = cursor.execute(
            'SELECT 1 FROM Savings WHERE member_id = ? AND date = ? AND amount = ? AND description = ?',
            (member_id, date_iso, amount, description),
        ).fetchone()
        if existing:
            continue

        current_balance = balances.get(member_id, 0.0)
        new_balance = current_balance + amount
        cursor.execute(
            '''INSERT INTO Savings (member_id, amount, date, description, balance_after, status, recorded_by)
               VALUES (?, ?, ?, ?, ?, 'approved', NULL)''',
            (member_id, amount, date_iso, description, new_balance),
        )
        balances[member_id] = new_balance
        inserted += 1

    conn.commit()
    conn.close()
    return inserted


if __name__ == '__main__':
    inserted_count = load_savings()
    print(f'Inserted {inserted_count} savings rows for 2025.')

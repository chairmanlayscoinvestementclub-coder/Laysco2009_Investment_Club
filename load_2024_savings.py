import sqlite3
from datetime import datetime

LEGACY_MEMBER_MAP = {
    # Old member IDs have been migrated; use current active IDs here.
    'L046': 'L015',
}

SAVING_ENTRIES = [
    ('08-Jan-24', 'L033', 100000.00, 'Monthly contribution (Bongomin Occident )'),
    ('10-Jan-24', 'L014', 25000.00, 'Monthly contribution(Omara alfred Joe)'),
    ('25-Jan-24', 'L036', 50000.00, 'Monthly contribution(Akena Patrick viera )'),
    ('05-Feb-24', 'L009', 100000.00, 'Monthly contribution(Onen Nelson Mandela)'),
    ('05-Feb-24', 'L013', 75000.00, 'Monthly contribution(Okema Jacob )'),
    ('10-Feb-24', 'L014', 25000.00, 'Monthly contribution(Omara alfred Joe)'),
    ('10-Feb-24', 'L020', 500000.00, 'Monthly contribution(Opiyo kennedy)'),
    ('24-Feb-24', 'L036', 50000.00, 'Monthly contribution(Akena Patrick viera )'),
    ('26-Feb-24', 'L024', 100000.00, 'Monthly contribution(Ongwech George )'),
    ('02-Mar-24', 'L014', 25000.00, 'Monthly contribution(Omara alfred Joe)'),
    ('04-Mar-24', 'L008', 200000.00, 'Monthly contribution( ocak morris)'),
    ('04-Mar-24', 'L046', 95000.00, 'Monthly contribution(Okello Jacob Okema )'),
    ('05-Mar-24', 'L001', 100000.00, 'Monthly contribution(Odoki Denis)'),
    ('07-Mar-24', 'L013', 75000.00, 'Monthly contribution(Okema Jacob )'),
    ('09-Mar-24', 'L033', 100000.00, 'Monthly contribution (Bongomin Occident )'),
    ('21-Mar-24', 'L005', 300000.00, 'Monthly contribution (Opio Innocent)'),
    ('23-Mar-24', 'L036', 50000.00, 'Monthly contribution(Akena Patrick viera )'),
    ('26-Mar-24', None, 75000.00, 'Monthly contribution(Okema Jacob )'),
    ('03-Apr-24', 'L008', 100000.00, 'Monthly contribution( ocak morris)'),
    ('06-Apr-24', 'L014', 25000.00, 'Monthly contribution(Omara alfred Joe)'),
    ('11-Apr-24', 'L043', 400000.00, 'Monthly contribution( Bodo Kizito)'),
    ('18-Apr-24', 'L011', 200000.00, 'Monthly contribution( Ocen Jacob)'),
    ('22-Apr-24', 'L008', 100000.00, 'Monthly contribution( ocak morris)'),
    ('22-Apr-24', 'L038', 300000.00, 'Monthly contribution( kidega Simon)'),
    ('02-May-24', 'L008', 100000.00, 'Monthly contribution( ocak morris)'),
    ('06-May-24', 'L013', 75000.00, 'Monthly contribution(Okema Jacob )'),
    ('06-May-24', 'L014', 25000.00, 'Monthly contribution(Omara alfred Joe)'),
    ('07-May-24', 'L035', 400000.00, 'Monthly contribution(OLARA MORRIS )'),
    ('11-May-24', 'L008', 100000.00, 'Monthly contribution( ocak morris)'),
    ('11-May-24', 'L033', 50000.00, 'Monthly contribution (Bongomin Occident )'),
    ('13-May-24', 'L009', 150000.00, 'Monthly contribution(Onen Nelson Mandela)'),
    ('27-May-24', 'L013', 75000.00, 'Monthly contribution(Okema Jacob )'),
    ('30-May-24', 'L046', 100000.00, 'Monthly contribution(Okello Jacob Okema )'),
    ('04-Jun-24', 'L014', 25000.00, 'Monthly contribution(Omara alfred Joe)'),
    ('10-Jun-24', 'L008', 100000.00, 'Monthly contribution( ocak morris)'),
    ('10-Jun-24', 'L036', 50000.00, 'Monthly contribution(Akena Patrick viera )'),
    ('19-Jun-24', 'L036', 50000.00, 'Monthly contribution(Akena Patrick viera )'),
    ('05-Jul-24', 'L013', 75000.00, 'Monthly contribution(Okema Jacob )'),
    ('10-Jul-24', 'L009', 50000.00, 'Monthly contribution(Onen Nelson Mandela)'),
    ('10-Jul-24', 'L015', 50000.00, 'Monthly contribution(Okello Jacob Okema )'),
    ('10-Jul-24', 'L014', 25000.00, 'Monthly contribution(Omara alfred Joe)'),
    ('11-Jul-24', 'L008', 100000.00, 'Monthly contribution( ocak morris)'),
    ('22-Jul-24', 'L041', 100000.00, 'Monthly contribution(Ongena Ivan) '),
    ('03-Aug-24', 'L014', 25000.00, 'Monthly contribution(Omara alfred Joe)'),
    ('06-Aug-24', 'L038', 130000.00, 'Monthly contribution( kidega Simon)'),
    ('08-Aug-24', 'L036', 50000.00, 'Monthly contribution(Akena Patrick viera )'),
    ('13-Aug-24', 'L008', 100000.00, 'Monthly contribution( ocak morris)'),
    ('16-Aug-24', 'L013', 75000.00, 'Monthly contribution(Okema Jacob )'),
    ('03-Sep-24', 'L041', 250000.00, 'Monthly contribution(Ongena Ivan) '),
    ('04-Sep-24', 'L014', 25000.00, 'Monthly contribution(Omara alfred Joe)'),
    ('05-Sep-24', 'L033', 200000.00, 'Monthly contribution (Bongomin Occident )'),
    ('06-Sep-24', 'L013', 75000.00, 'Monthly contribution(Okema Jacob )'),
    ('28-Sep-24', 'L008', 100000.00, 'Monthly contribution( ocak morris)'),
    ('01-Oct-24', 'L013', 75000.00, 'Monthly contribution(Okema Jacob )'),
    ('03-Oct-24', 'L014', 25000.00, 'Monthly contribution(Omara alfred Joe)'),
    ('03-Oct-24', 'L005', 400000.00, 'Monthly contribution (Opio Innocent)'),
    ('10-Oct-24', 'L011', 95800.00, 'Monthly contribution( Ocen Jacob)'),
    ('14-Oct-24', 'L041', 200000.00, 'Monthly contribution(Ongena Ivan) '),
    ('15-Oct-24', 'L020', 700000.00, 'Monthly contribution(Opiyo kennedy)'),
    ('04-Nov-24', 'L014', 25000.00, 'Monthly contribution(Omara alfred Joe)'),
    ('07-Nov-24', 'L041', 200000.00, 'Monthly contribution(Ongena Ivan) '),
    ('08-Nov-24', 'L013', 75000.00, 'Monthly contribution(Okema Jacob )'),
    ('11-Nov-24', 'L043', 73465.00, 'Monthly contribution( Bodo Kizito)'),
    ('10-Dec-24', 'L043', 200000.00, 'Monthly contribution( Bodo Kizito)'),
    ('14-Dec-24', 'L035', 800000.00, 'Monthly contribution(OLARA MORRIS )'),
    ('17-Dec-24', 'L013', 75000.00, 'Monthly contribution(Okema Jacob )'),
    ('18-Dec-24', 'L008', 150000.00, 'Monthly contribution( ocak morris)'),
]


def parse_date(input_date: str) -> str:
    return datetime.strptime(input_date, '%d-%b-%y').date().isoformat()


def normalize_member_id(member_id: str, description: str) -> str:
    if member_id:
        return LEGACY_MEMBER_MAP.get(member_id, member_id)
    upper_desc = description.upper()
    if 'OKEMA JACOB' in upper_desc:
        return 'L013'
    raise ValueError(f'Unable to infer member ID for description: {description}')


def load_savings(db_path='laysco2009.db'):
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    balances = {}
    for _, raw_member_id, _, description in SAVING_ENTRIES:
        member_id = normalize_member_id(raw_member_id, description)
        if member_id not in balances:
            row = cursor.execute(
                "SELECT MAX(balance_after) FROM Savings WHERE member_id = ? AND status = 'approved' AND date < '2024-01-01'",
                (member_id,),
            ).fetchone()
            balances[member_id] = float(row[0]) if row and row[0] is not None else 0.0

    inserted = 0
    for entry in sorted(SAVING_ENTRIES, key=lambda x: (parse_date(x[0]), x[1] or '', x[2])):
        date_text, raw_member_id, amount, description = entry
        member_id = normalize_member_id(raw_member_id, description)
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
    print(f'Inserted {inserted_count} savings rows for 2024.')

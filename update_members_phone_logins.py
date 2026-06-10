import sqlite3
from datetime import date
from werkzeug.security import generate_password_hash

DEFAULT_PASSWORD = "Member@2009"

MEMBERS = [
    ("L001", "ODOKI DENIS", "256778304125"),
    ("L002", "ONEKA SAMUEL", "256782645194"),
    ("L003", "OKWERA WILLY ORYEM", "256775193175"),
    ("L004", "OTIKA EDWARD", "256775284429"),
    ("L005", "OPIO INNOCENT", "256771885170"),
    ("L006", "RUBANGAPEWANY JOEL HILLARY ONONO", "256781300160"),
    ("L007", "OLANYA RICHARD", "256774990639"),
    ("L008", "OCAK MORRIS CHRISTOPHER", "256784466110"),
    ("L009", "NELSON MANDELA", "256771923064"),
    ("L010", "OKOT DANIEL GIDEON", "256785902520"),
    ("L011", "OCEN JACOB", "256786840876"),
    ("L012", "OTIM KENNETH", "256783097853"),
    ("L013", "OKEMA JACOB", "256772506024"),
    ("L014", "OMARA ALFRED JOE", "256785546746"),
    ("L015", "OKELLO JACOB OKEMA", "256783924426"),
    ("L016", "TORAC RONALD FRED", "256772443373"),
    ("L017", "OTIM ROBERT OCHORA", "256773530691"),
    ("L018", "OMOYA CHARLES OYET", "256775850881"),
    ("L019", "MATOVU PETER", "256777204299"),
    ("L020", "OPIYO KENNEDY", "256779753548"),
    ("L021", "OKELLO OSCAR STEWARD", "256774680909"),
    ("L022", "ACAYE ANDREW", "256783932430"),
    ("L023", "ODONG NICHOLAS OKOT", "256704338989"),
    ("L024", "ONGWECH GEORGE", "256783998889"),
    ("L025", "ODONGPINY BRIAN OLWEDO", "256779746319"),
    ("L026", "OPIYO EMMY", "256775040821"),
    ("L027", "OKELLO DAVID DANIEL", "256789614694"),
    ("L028", "OPIYO DENIS OLWENY", "256780321422"),
    ("L029", "TOLIT ADOLF", "256703699744"),
    ("L030", "OOLA STEPHEN", "256785641495"),
    ("L031", "OKORI DENIS", "256787079283"),
    ("L032", "ODONG ALBAN", "256788819682"),
    ("L033", "BONGOMIN OCIDENT", "256756243075"),
    ("L034", "ONEN CEASER", "256774534237"),
    ("L035", "OLARA MORRIS", "256779940143"),
    ("L036", "AKENA PATRICK VIERA", "256772896396"),
    ("L037", "OTIM KELVIN KENNEDY", "256784728292"),
    ("L038", "KIDEGA SIMON", "256751803851"),
    ("L039", "ODONG JACOB", "256784325836"),
    ("L040", "OKELLO RONALD", "256782025914"),
    ("L041", "ONGENA IVAN", "256703153978"),
    ("L042", "TOOLIT MARK EMMANUEL", "256777003192"),
    ("L043", "BODO KIZITO", "256788525311"),
]


def normalize_phone(phone: str) -> str:
    phone = phone.strip().replace(' ', '').replace('-', '')
    if phone.startswith('+'):
        phone = phone[1:]
    return phone


def split_name(full_name: str) -> tuple[str, str]:
    parts = full_name.strip().split()
    if len(parts) == 1:
        return parts[0], ''
    return parts[0], ' '.join(parts[1:])


def main() -> None:
    conn = sqlite3.connect('laysco2009.db')
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    for member_id, full_name, phone in MEMBERS:
        first_name, last_name = split_name(full_name)
        phone_value = normalize_phone(phone)
        password_hash = generate_password_hash(DEFAULT_PASSWORD)

        existing = cur.execute('SELECT member_id FROM Member WHERE member_id = ?', (member_id,)).fetchone()
        if existing:
            cur.execute(
                '''
                UPDATE Member
                SET first_name = ?, last_name = ?, phone = ?, password_hash = ?
                WHERE member_id = ?
                ''',
                (first_name, last_name, phone_value, password_hash, member_id)
            )
            print(f'Updated {member_id}: {first_name} {last_name} ({phone_value})')
        else:
            email = f"{member_id.lower()}@laysco2009.org"
            cur.execute(
                '''
                INSERT INTO Member (member_id, first_name, last_name, email, phone, password_hash, date_joined, status, role)
                VALUES (?, ?, ?, ?, ?, ?, ?, 'active', 'member')
                ''',
                (member_id, first_name, last_name, email, phone_value, password_hash, date.today())
            )
            print(f'Inserted {member_id}: {first_name} {last_name} ({phone_value})')

    conn.commit()
    conn.close()
    print('\nAll member phone numbers and default passwords have been updated.')


if __name__ == '__main__':
    main()

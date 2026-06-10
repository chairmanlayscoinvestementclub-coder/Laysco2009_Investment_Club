import database
from datetime import datetime

# Initialize the database connection
db = database.Database()

# Raw data from Excel
raw_data = """
Date 	Reference	Description	Members ID	Debit (Ugx)
07 December 2021	income	Cash deposit (Membership)	cash	875,000.00
18 December 2021	income	Monthly contribution	L005	100,000.00
23 December 2021	income	Monthly contribution( Jan,Feb,March)	L011	150,000.00
18 December 2021	income	Monthly contribution(Olara morris) Jan 2022	L035	100,000.00
12 January 2022	income	Monthly contribution( ocak morris) Jan 2022	L008	100,000.00
12 January 2022	income	Monthly contribution	L025	50,000.00
18 January 2022	income	Monthly contribution	L018	50,000.00
19 January 2022	income	Monthly contribution	L020	50,000.00
25 January 2022	Expense	Account maintenance fees	Expense	
25 January 2022	Expense	Govt excise duty	Expense	
29 January 2022	income	Monthly contribution	L013	50,000.00
04 February 2022	income	Monthly contribution	L002	50,000.00
04 February 2022	income	Monthly contribution	L033	50,000.00
05 February 2022	income	Monthly contribution	L016	50,000.00
05 February 2022	income	Monthly contribution	L003	100,000.00
08 February 2022	income	Monthly contribution	L010	50,000.00
08 February 2022	income	Monthly contribution (Opiyo Emmy) Jan	L026	25,000.00
08 February 2022	income	Monthly contribution(Olanya Richard) Jan	L007	25,000.00
09 February 2022	income	Monthly contribution(Ongwech George ) Jan	L024	50,000.00
09 February 2022	income	Monthly contribution(Matovu Peter)  Jan	L019	25,000.00
10 February 2022	income	Monthly contribution(Omara alfred Joe) Jan	L014	25,000.00
10 February 2022	income	Monthly contribution(Ooola Stephen) Jan	L030	25,000.00
10 February 2022	income	Monthly contribution(Alban odong)	L032	50,000.00
18 February 2022	Income	Monthly contribution(Kidega Simon) Feb	L038	105,000.00
24 February 2022	income	Monthly contribution(Viera Patrick) Feb	L036	25,000.00
25 February 2022	Expense	Account maintenance fees		
25 February 2022	Expense	Govt excise duty		
02 March 2022	income	Monthly contribution(Opio Innocent Yesse)  Feb	L005	100,000.00
03 March 2022	income	Monthly contribution(Omoya charles oyet)  Feb	L018	50,000.00
04 March 2022	income	Monthly contribution(Ongwech George) Feb	L024	50,000.00
04 March 2022	Income	Monthly contribution(Matovu Peter)  Feb	L019	25,000.00
05 March 2022	income	Monthly contribution(occident) Feb	L033	50,000.00
05 March 2022	income	Monthly contribution(Toorac ronald fred) Feb	L016	50,000.00
05 March 2022	income	Monthly contribution(Edward otika) Feb	L004	100,000.00
09 March 2022	income	Monthly contribution(Ocak morris) Feb	L008	100,000.00
09 March 2022	income	Monthly contribution(oneka Samuel) Feb	L002	50,000
09 March 2022	income	Monthly contribution(Opiyo kennedy) Feb	L020	50,000.00
10 March 2022	Income	Monthly contribution(Omara alfred Joe) Feb	L014	25,000.00
14 March 2022	income	Monthly contribution(ocen Jacob) April to Sept 2022	L011	300,000
15 March 2022	income	Monthly contribution(Opiyo emmy  )and fine Feb	L026	30,000
23 March 2022	income	Monthly contribution(Opio Innocent  ) March	L005	100,000.00
25 March 2022	Expense	Account maintenance fees		
25 March 2022	Expense	Govt excise duty		
26 March 2022	income	Monthly contribution(Odoki Denis  ) March	L001	100,000.00
28 March 2022	income	Monthly contribution(Ocak Morris   ) March	L008	100,000.00
29 March 2022	income	Monthly contribution(Akena Patrick viera   ) March	L036	25,000.00
01 April 2022	income	Monthly contribution(Okema Jacob  ) March	L013	50,000.00
05 April 2022	income	Monthly contribution (Bongomin Occident ) March	L033	50,000.00
05 April 2022	income	Monthly contribution(oneka Samuel)  March	L002	50,000.00
07 April 2022	income	Monthly contribution(Okot Daniel Gideon)  March	L010	50,000.00
09 April 2022	income	Monthly contribution(Edward otika) March	L004	100,000.00
11 April 2022	income	Monthly contribution(Matovu Peter)  March	L019	25,000.00
16 April 2022	Expense	Cash withdraw to cater for investment club lauch	Expense	
25 April 2022	income	Monthly contribution(Okwera Willy)  Feb ,March,April	L003	300,000.00
26 April 2022	Expense	Account maintenance fees		
26 April 2022	Expense	Govt excise duty		
26 April 2022	income	Monthly contribution(Okello Jacob okema  ) March,April,Fine	L015	55000
27 April 2022	income	Monthly contribution(Okema Jacob  ) April	L013	50,000.00
27 April 2022	income	Monthly contribution(Akena Patrick viera   ) April	L036	25,000.00
29 April 2022	income	Monthly contribution(oneka Samuel)  April	L002	50,000.00
03 May 2022	income	Monthly contribution(Olara morris) Feb,March,April and May	L035	400,000.00
03 May 2022	income	Monthly contribution(Omoya charles oyet)  March,April, May June	L018	200,000
03 May 2022	income	Monthly contribution(Opio Innocent  ) April	L005	100,000.00
04 May 2022	income	Monthly contribution(Olara morris) Fine Feb, March	L035	10,000
04 May 2022	income	Monthly contribution( Odongping Brian Olwedo) March and April 	L025	150,000.00
05 May 2022	income	Monthly contribution(Omoya charles oyet) Fine  March	L018	5,000.00
06 May 2022	income	Monthly contribution(Ocak morris) April	L008	100,000.00
06 May 2022	income	Monthly contribution(Edward otika) April	L004	100,000.00
06 May 2022	income	Monthly contribution(Kidega Simon) Feb, March, April	L038	310,000.00
07 May 2022	income	Monthly contribution(Toolit Adolf)FineJan,Feb,March , April	L029	115,000
09 May 2022	income	Monthly contribution (Bongomin Occident ) April	L033	50,000
09 May 2022	income	Monthly contribution(Okot Daniel Gideon)  April 	L010	50,000.00
10 May 2022	income	Monthly contribution(Matovu Peter)  April	L019	25,000
11 May 2022	income	Monthly contribution(Opiyo Kenedy ) March,April,May &June	L020	200,000.00
16 May 2022	income	Monthly contribution(Opiyo Denis olweny)Jan,Feb,March , April	L028	150,000.00
17 May 2022	income	Monthly contribution(ongena Ivan)  March	L041	150,000.00
17 May 2022	income	Monthly contribution(Okwera Willy) Fine for Feb ,March,	L003	10,000.00
21 May 2022	income	Monthly contribution(Ocak morris) May	L008	100,000.00
24 May 2022	income	Monthly contribution(Akena Patrick viera   ) May	L036	25,000.00
24 May 2022	income	Monthly contribution(Okwera Willy) May	L003	100,000.00
25 May 2022	Expense	Account maintenance fees		
25 May 2022	Expense	Govt excise duty		
27 May 2022	income	Monthly contribution(Okema Jacob  ) May	L013	50,000.00
27 May 2022	income	Monthly contribution(Opio Innocent  ) May	L005	100,000.00
31 May 2022	Income 	interest 		16,552
01 June 2022	income	Monthly contribution(Ooola Stephen) Feb,March, April with fine	L030	90,000.00
06 June 2022	income	Monthly contribution(Toorac ronald fred) March,April	L016	100,000.00
07 June 2022	income	Monthly contribution (Bongomin Occident ) May	L033	50,000.00
08 June 2022	income	Monthly contribution(Toolit Adolf) May	L029	25,000
10 June 2022	income	Monthly contribution(Matovu Peter) May	L019	25,000
10 June 2022	income	Monthly contribution(Onen Nelson Mandela) Jan with fine	L009	55,000
10 June 2022	income	Monthly contribution(Okot Daniel Gideon)  April	L010	50,000.00
10 June 2022	income	Monthly contribution(Ongwech George) March 	L024	50,000.00
11 June 2022	income	Monthly contribution(Edward otika) May	L004	100,000.00
11 June 2022	income	Monthly contribution(Alban odong)	L032	55,000.00
11 June 2022	Expense	Govt excise duty		
11 June 2022	income	Monthly contribution(ongena Ivan)  April	L041	50,000.00
11 June 2022	Expense	Statement Charges 		
13 June 2022	income	Monthly contribution(Omoya charles oyet)  July,August,Sept	L018	300,000.00
15 June 2022	income	Monthly contribution(Olanya Richard) 	L007	30,000.00
23 June 2022	income	Monthly contribution(Olanya Richard) 	L007	50,000.00
25 June 2022	Expense	Govt excise duty		
25 June 2022	Expense	Account maintenance fees		
25 June 2022	income	Monthly contribution(Akena Patrick viera   ) June 	L036	25,000.00
27 June 2022	income	Monthly contribution(Okema Jacob  ) June	L013	50,000.00
27 June 2022	income	Monthly contribution(Ocak morris) June 	L008	100,000.00
27 June 2022	income	Monthly contribution(Okwera Willy) June 	L003	100,000.00
28 June 2022	income	Monthly contribution(Edward otika) June 	L004	100,000.00
30 June 2022	income	interest 		8,888.00
02 July 2022	income	Monthly contribution(Opio Innocent  ) June 	L005	100,000.00
02 July 2022	income	Monthly contribution(Bodo kizito  ) Jan to July	L043	700,000.00
02 July 2022	income	Monthly contribution(Bodo kizito  ) Membership 	Membership 	25,000.00
04 July 2022	income	Monthly contribution(ongena Ivan)  May 	L041	50,000.00
10 June 2022	income	Monthly contribution(Matovu Peter) June	L019	25,000
07 July 2022	income	Monthly contribution(Ongwech George) April 	L024	50,000.00
07 July 2022	income	Monthly contribution(Toolit Adolf) June	L029	25,000.00
08 July 2022	income	Monthly contribution(Okot Daniel Gideon)  May	L010	50,000.00
11 July 2022	income	Monthly contribution(Edward otika) 	L004	5,000.00
11 July 2022	income	Monthly contribution(oneka Samuel)  May	L002	50,000.00
11 July 2022	income	Monthly contribution(Alban odong)	L032	110,000.00
11 July 2022	income	Monthly contribution (Bongomin Occident ) June	L033	50,000.00
11 July 2022	income	Monthly contribution(oneka Samuel)  June	L002	50,000.00
11 July 2022	income	Monthly contribution(Onen Nelson Mandela) Feb	L009	50,000.00
12 July 2022	income	Monthly contribution(oneka Samuel)  May fine	L002	5,000.00
25 July 2022	Expense	Purchase of Stamp	Expense	
25 July 2022	Expense	Govt excise duty		
25 July 2022	Expense	Account maintenance fees		
25 July 2022	Expense	Purchase of Airtime July(Trea,Cord&Sec)		
27 July 2022	income	Monthly contribution (Bongomin Occident ) July	L033	50,000.00
28 July 2022	income	Monthly contribution(oneka Samuel)  June  fine	L002	5,000.00
30 July 2022	income	Monthly contribution(Opio Innocent  ) July 	L005	100,000.00
01 August 2022	income	Monthly contribution(Okello Jacob okema  ) May , June ,July, fine 	L015	100,000.00
01 August 2022	income	Monthly contribution(Okwera Willy) July	L003	100,000.00
01 August 2022	income	interest 		10,741.00
04 August 2022	income	Monthly contribution(Akena Patrick viera   ) July	L036	25,000.00
05 August 2022	income	Monthly contribution(Toorac ronald fred) May, June	L016	100,000.00
05 August 2022	income	Monthly contribution(Matovu Peter) July	L019	25,000
08 August 2022	income	Monthly contribution(Ocak morris) July 	L008	100,000.00
08 August 2022	income	Monthly contribution(Okot Daniel Gideon)  June	L010	50,000.00
08 August 2022	income	Monthly contribution(Opiyo emmy  ) March	L026	25,000.00
09 August 2022	income	Monthly contribution(Edward otika) July 	L004	100,000.00
10 August 2022	income	Monthly contribution(Opiyo Kenedy ) July $ August 	L020	100,000.00
10 August 2022	income	Monthly contribution(Okema Jacob  ) July 	L013	50,000.00
10 August 2022	income	Monthly contribution(Alban odong)	L032	50,000.00
10 August 2022	income	Monthly contribution(Onen Nelson Mandela) march and fine 2months 	L009	60,000.00
11 August 2022	income	Monthly contribution(Ooola Stephen) May	L030	25,000.00
11 August 2022	income	Monthly contribution(Omara alfred Joe) March 	L014	25,000.00
17 August 2022	income	Monthly contribution(Okello Jacob okema  ) August	L015	10,000.00
18 August 2022	income	Monthly contribution(oneka Samuel)  July  fine	L002	5,000.00
18 August 2022	income	Monthly contribution(oneka Samuel)  July	L002	50,000.00
24 August 2022	income	Monthly contribution(Akena Patrick viera   ) August 	L036	25,000.00
25 August 2022	Expense	Govt excise duty		
25 August 2022	Expense	Account maintenance fees		
25 August 2022	income	Monthly contribution(Olara morris) June,July, August,Sept,Oct ,Nov,Dec	L035	720,000.00
26 August 2022	income	Monthly contribution (Bongomin Occident ) August 	L033	50,000.00
27 August 2022	income	Monthly contribution(Okwera Willy) August 	L003	100,000.00
30 August 2022	income	Monthly contribution(Odoki Denis  ) April 	L001	100,000.00
30 August 2022	income	Monthly contribution(Kidega Simon) May , June & July	L038	315,000.00
30 August 2022	income	Monthly contribution(Opiyo Denis olweny) May , June	L028	100,000.00
30 August 2022	Expense	Govt excise duty		
30 August 2022	Expense	Bank Charges 		
31 August 2022	income 	interest		13,015.00
02 September 2022	income	Monthly contribution(ongena Ivan)  june	L041	50,000.00
02 September 2022	income	Monthly contribution(Ongwech George)  	L024	50,000.00
03 September 2022	income	Monthly contribution(Opio Innocent  ) August 	L005	100,000.00
05 September 2022	income	Monthly contribution(Okema Jacob  ) August	L013	50,000.00
05 September 2022	income	Monthly contribution(Ocak morris) August 	L008	100,000.00
06 September 2022	income	Monthly contribution(Edward otika) July 	L004	100,000.00
08 September 2022	income	Monthly contribution(Okot Daniel Gideon)  July, August 	L010	100,000.00
09 September 2022	income	Monthly contribution(Omara alfred Joe) April 	L014	25,000.00
10 September 2022	income	Monthly contribution(Olanya Richard) 	L007	70,000.00
10 September 2022	income	Monthly contribution(Toolit Adolf) June	L029	50,000.00
12 September 2022	income	Monthly contribution(Onen Nelson Mandela) April 	L009	50,000.00
10 September 2022	income	Monthly contribution(Matovu Peter) August 	L019	25,000
10 September 2022	income	Monthly contribution(Bodo kizito  ) August	L043	100,000.00
12 September 2022	income	Monthly contribution(Kidega Simon) August 	L038	100,000.00
10 September 2022	Expense	Govt excise duty		
10 September 2022	Expense	Cash deposit Charges 		
10 September 2022	income 	Cash deposit Charges 		2,300.00
24 September 2022	income	Monthly contribution(Akena Patrick viera   ) September 	L036	25,000.00
26 September 2022	Expense	Govt excise duty		
26 September 2022	Expense	Account maintenance fees		
27 September 2022	income	Monthly contribution(Olanya Richard) 	L007	30,000.00
28 September 2022	income	Monthly contribution(Opio Innocent  ) September 	L005	100,000.00
28 September 2022	Expense	Cash deposit Charges 		
28 September 2022	Expense	Cash deposit Charges 		
29 September 2022	income	Monthly contribution(Ongwech George)  	L024	160,000.00
30 September 2022	income	interest		28,268.00
04 October 2022	income	Monthly contribution(Toolit Adolf) September	L029	25,000.00
06 October 2022	income	Monthly contribution(ongena Ivan)	L041	50,000.00
06 October 2022	income	Monthly contribution (Bongomin Occident ) September,oct	L033	100,000.00
07 October 2022	income	Monthly contribution(Olanya Richard)	L007	30,000.00
08 October 2022	income	Monthly contribution(Ocak morris) September	L008	100,000.00
08 October 2022	income	Monthly contribution(Olanya Richard)	L007	25,000.00
08 October 2022	income	Monthly contribution(Omara alfred Joe) May	L014	25,000.00
08 October 2022	income	Monthly contribution(Alban odong)	L032	50,000.00
10 October 2022	income	Monthly contribution(Bodo kizito ) Sept, Oct,Nov& December	L043	400,000
10 October 2022	income	Monthly contribution(Matovu Peter) Sept	L019	25,000
11 October 2022	income	Monthly contribution(Okot Daniel Gideon) September	L010	50,000.00
13 October 2022	income	Monthly contribution(Onen Nelson Mandela) May	L009	50,000.00
15 October 2022	income	Monthly contribution(Odoki Denis )	L001	200,000.00
19 October 2022	income	Monthly contribution(Ooola Stephen)	L030	60,000.00
25 October 2022	Expense	Govt excise duty		
25 October 2022	Expense	Account maintenance fees		
29 October 2022	income	Monthly contribution(Opio Innocent ) October	L005	100,000.00
31 October 2022	income	Monthly contribution(ocen Jacob) October to dec 2022	L011	150,000.00
31 October 2022	income	interest		31,510.00
31 October 2022	income	Monthly contribution(Opiyo Kenedy )	L020	210,000.00
01 November 2022	income	Monthly contribution(Akena Patrick viera ) September	L036	25,000.00
02 November 2022	income	Monthly contribution(Toolit Adolf) Oct, Nov ,Dec & Jan 2023	L029	105,000.00
03 November 2022	income	Monthly contribution(Opiyo Denis olweny)July, August	L028	100,000.00
05 November 2022	income	Monthly contribution(Omara alfred Joe) June	L014	25,000.00
07 November 2022	income	Monthly contribution(ongena Ivan)	L041	50,000.00
09 November 2022	income	Monthly contribution(Okot Daniel Gideon) 0ctober	L010	50,000.00
09 November 2022	income	Monthly contribution(Matovu Peter) October	L019	25,000.00
09 November 2022	income	Monthly contribution(Olanya Richard)	L007	30,000.00
9 November 2022	income	Monthly contribution(Okot Daniel Gideon) 0ctober	L010	10,000.00
10 November 2022	income	Monthly contribution(Ocak morris) December	L008	100,000.00
10 November 2022	income	Monthly contribution(Okema Jacob ) Sep & Oct	L013	105,000.00
10 November 2022	income	Monthly contribution(Alban odong)	L032	50,000.00
10 November 2022	income	Monthly contribution(Toorac ronald fred) July & August	L016	100,000.00
12 November 2022	income	Monthly contribution(Onen Nelson Mandela) June	L009	50,000.00
12 November 2022	income	Monthly contribution(Ooola Stephen)	L030	25,000.00
12 November 2022	income	Monthly contribution(Okwera Willy) September	L003	205,000.00
14 November 2022	income	Monthly contribution(Edward otika)	L004	200,000.00
14 November 2022	income	Monthly contribution(Edward otika)	L004	10,000.00
25 November 2022	Expense	Govt excise duty		
25 November 2022	Expense	Account maintenance fees		
29 November 2022	income	Monthly contribution(ongena Ivan)	L041	100,000.00
29 November 2022	income	Monthly contribution(Opiyo Denis olweny)Sept, Oct	L028	100,000.00
30 November 2022	income	interest		35,729.00
03 December 2022	income	Monthly contribution(Akena Patrick viera )	L036	25,000.00
05 December 2022	income	Monthly contribution(Omara alfred Joe) July	L014	25,000.00
06 December 2022	income	Monthly contribution (Bongomin Occident ) November, December	L033	100,000.00
09 December 2022	income	Loan repayment &interest_Okello Jacob Okema		110,000.00
10 December 2022	income	Monthly contribution(Matovu Peter) November	L019	25,000.00
13 December 2022	income	Monthly contribution(Kidega Simon) Sept, Oct &Nov	L038	310,000.00
13 December 2022	income	Monthly contribution(Onen Nelson Mandela) July	L009	50,000.00
13 December 2022	income	Monthly contribution(Ooola Stephen)	L030	25,000.00
16 December 2022	income	Monthly contribution(Okema Jacob ) Nov &Dec	L013	105,000.00
20 December 2022	Loan	Loan to Okello Jacob Okema		
20 December 2022	income	Okello Jacob Okema	L015	90,000.00
22 December 2022	income	Monthly contribution(Akena Patrick viera )	L036	25,000.00
24 December 2022	Loan	Loan to Akena Patrick viera		
27 December 2022	Expense	Govt excise duty		
27 December 2022	Expense	Account maintenance fees		
30 December 2022	income	Monthly contribution(ongena Ivan)	L041	50,000.00
31 December 2022	income	interest		39,376.00
"""

lines = raw_data.strip().split('\n')
headers = lines[0].split('\t')
data_lines = lines[1:]

inserted_count = 0

for line in data_lines:
    parts = line.split('\t')
    if len(parts) < 5:
        continue  # Skip incomplete lines
    
    date_str = parts[0].strip()
    reference = parts[1].strip()
    description = parts[2].strip()
    member_id = parts[3].strip()
    amount_str = parts[4].strip()
    
    # Filter for savings: reference == 'income' and description starts with 'Monthly contribution' and member_id starts with 'L'
    if reference.lower() == 'income' and description.lower().startswith('monthly contribution') and member_id.startswith('L'):
        try:
            # Check if member exists
            member_check = db.execute_query("SELECT member_id FROM Member WHERE member_id = ?", (member_id,))
            if not member_check:
                print(f"Member {member_id} not found, skipping: {line}")
                continue
            
            # Parse date
            date_obj = datetime.strptime(date_str, '%d %B %Y')
            date_formatted = date_obj.strftime('%Y-%m-%d')
            
            # Parse amount
            amount = float(amount_str.replace(',', ''))
            
            # Insert into Savings
            insert_query = """
            INSERT INTO Savings (member_id, amount, date, description, balance_after, status)
            VALUES (?, ?, ?, ?, ?, 'approved')
            """
            db.execute_query(insert_query, (member_id, amount, date_formatted, description, amount))
            inserted_count += 1
            if inserted_count % 10 == 0:
                print(f"Inserted {inserted_count} so far...")
        except Exception as e:
            print(f"Error parsing/inserting line: {line} - {e}")
            continue

print(f"Total savings records inserted: {inserted_count}")
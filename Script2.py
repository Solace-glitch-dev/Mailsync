import pathlib
import os
from dotenv import load_dotenv
import shutil 
import hashlib
import json
import turso_serverless

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")
DATABASE_TOKEN = os.getenv("DATABASE_TOKEN")


new_uids = []
emails = []
previous_uids = []

if(os.path.exists("previous_uids.txt")):
   with open("previous_uids.txt","r") as f:
       a = f.readlines()
       for i in a:
        i = int(i) #Python automatically removes leading and trailing spaces alongside with \n \r typa stuff
        previous_uids.append(i)
else:
    with open("previous_uids.txt","w"):
        pass

#Loading data from the database
conn = turso_serverless.connect(DATABASE_URL,auth_token=DATABASE_TOKEN)
if previous_uids:
    placeholders = ",".join("?" for _ in previous_uids)
    rows = conn.execute(f"SELECT uid,mail FROM Rawdata WHERE uid NOT IN ({placeholders})", previous_uids).fetchall()

    new_uids = [row[0] for row in rows]
    emails = [row[1] for row in rows]






approved_events = []
rejected_events = []

#Loop which iterates through the loaded events and prompts the user for approval
for i,j in enumerate(emails):
        item = json.loads(j)
        print(item["Subject"] , "\n" , item["Venue"] , "\n" , item["Date"], item["Summary"], "\n" )
        input_approval = input("Do you approve this event? (Y/N): ")

        input_approval = input_approval.strip().lower()
        if input_approval == 'y':
            print("Event approved.")
            approved_events.append(new_uids[i])
        elif input_approval == 'n':
            print("Event not approved.")
            rejected_events.append(new_uids[i])

            #loop for invalid input
        else:
            while input_approval not in ['y', 'n']:
                print("Invalid input. Please enter 'Y' for yes or 'N' for no.")
                input_approval = input("Do you approve this event? (Y/N): ")

                input_approval = input_approval.strip().lower()
                if input_approval == 'y':
                            print("Event approved.")
                            approved_events.append(item)
                elif input_approval == 'n':
                            print("Event not approved.")
                            rejected_events.append(item)

"""with open('Approved_Events.json', 'w', encoding = "utf-8") as approved_file:
    json.dump(approved_events, approved_file, indent=4, ensure_ascii=False)

with open('Rejected_Events.json', 'w', encoding = "utf-8") as rejected_file:
    json.dump(rejected_events, rejected_file, indent=4, ensure_ascii=False)

    try:
        conn = _mysql_connector.connect(
                host="127.0.0.1",
                port=3306,
                user="Hassaan",
                password="MuslimLegion210"
                database="campus_events"



          )

    except _mysql_connector.Error as e:
            print(f"Error connecting to MySQL: {e}")
            exit(1)"""

            










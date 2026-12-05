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

isempty = 0
new_uids = []
emails = []
previous_uids = []

if(os.path.exists("previous_uids.txt")):
    with open("previous_uids.txt","r") as f:
        isempty = not bool(f.read(1))
        if isempty:
            with open("previous_uids.txt","a") as f:
                f.write("-1\n")
    
    with open("previous_uids.txt","r") as f:
        a = f.readlines()
        for i in a:
            i = int(i) #Python automatically removes leading and trailing spaces alongside with \n \r typa stuff
            previous_uids.append(i)
         
else:
    with open("previous_uids.txt","w") as f:
        f.write("-1\n")

#Loading data from the database
conn = turso_serverless.connect(DATABASE_URL,auth_token=DATABASE_TOKEN)
if previous_uids:
    placeholders = ",".join("?" for _ in previous_uids)
    rows = conn.execute(f"SELECT uid,mail FROM Rawdata WHERE uid NOT IN ({placeholders})", previous_uids).fetchall()

    new_uids = [row[0] for row in rows]
    emails = [row[1] for row in rows]

approved_uids = []
rejected_uids = []
approved_events = []

#Loop which iterates through the loaded events and prompts the user for approval
for i,j in enumerate(emails):
        item = json.loads(j)
        print(item["Subject"] , "\n" , item["Venue"] , "\n" , item["Date"], item["Summary"], "\n" )
        input_approval = input("Do you approve this event? (Y/N): ")

        input_approval = input_approval.strip().lower()
        if input_approval == 'y':
            print("Event approved.")
            approved_uids.append(new_uids[i])
            approved_events.append(item)
        elif input_approval == 'n':
            print("Event not approved.")
            rejected_uids.append(new_uids[i])

            #loop for invalid input
        else:
            while input_approval not in ['y', 'n']:
                print("Invalid input. Please enter 'Y' for yes or 'N' for no.")
                input_approval = input("Do you approve this event? (Y/N): ")

                input_approval = input_approval.strip().lower()
                if input_approval == 'y':
                            print("Event approved.")
                            approved_uids.append(new_uids[i])
                            approved_events.append(item)
                elif input_approval == 'n':
                            print("Event not approved.")
                            rejected_uids.append(new_uids[i])


update_uids = input("Is it alright to update stored uids?(y/n): ").strip().lower()

if not(os.path.exists("rejected_uids.txt")):
     with open("rejected_uids.txt", "w"):
          pass

if update_uids == 'y':
    with open("previous_uids.txt", "a") as f:
        for i in approved_uids:
            f.write(f"{i}\n")
    with open("rejected_uids.txt", "a") as f:
        for i in rejected_uids:
            f.write(f"{i}\n")
elif update_uids == "n":
    with open("intermediate_approved_uids.txt", "w") as f:
        for i in approved_uids:
            f.write(f"{i}\n")
    with open("intermediate_rejected_uids.txt", "w") as f:
        for i in rejected_uids:
            f.write(f"{i}\n")
else:
    while update_uids not in ["y","n"]:
        update_uids = input("Is it alright to update stored uids?(y/n): ").strip().lower()
        if update_uids == 'y':
            with open("previous_uids.txt", "a") as f:
                for i in approved_uids:
                    f.write(f"{i}\n")
            with open("rejected_uids.txt", "a") as f:
                for i in rejected_uids:
                    f.write(f"{i}\n")
        elif update_uids == "n":
            with open("intermediate_approved_uids.txt", "a") as f:
                for i in approved_uids:
                    f.write(f"{i}\n")
            with open("intermediate_rejected_uids.txt", "w") as f:
                for i in rejected_uids:
                    f.write(f"{i}\n")

if update_uids == "y":
    for j, i in enumerate(approved_events):
        uid = int(approved_uids[j])
        Subject = i["Subject"]
        Date = i["Date"]
        Venue = i["Venue"]
        Summary = i["Summary"]
        Tag = i["Tag"]
        anything_else = " "
        print(uid , "-", Subject, "-", Date, "-", Venue, "-", Summary, "-", Tag, "-", anything_else)
        #conn.execute(f"INSERT INTO ApprovedData VALUES(?,?,?,?)")
    
     

          
             
to_delete = input("Are you sure you want to delete the data above 100 rows from the DataBase? (y/n) ").strip().lower()
if to_delete == "y":
    pass

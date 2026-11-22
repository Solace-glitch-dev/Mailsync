import pathlib 
import shutil 
import hashlib
import json
import _mysql_connector




# Load the events from the JSON file
with open('Events_to_upload.json', 'r', encoding = "utf-8") as file:
    loaded_events = json.load(file)

approved_events = []
rejected_events = []

#Loop which iterates through the loaded events and prompts the user for approval
for item in loaded_events:
        print(item["Subject"] , "-" , item["Venue"] , "-" , item["Event_Date"]  )
        input_approval = input("Do you approve this event? (Y/N): ")

        input_approval = input_approval.strip().lower()
        if input_approval == 'y':
            print("Event approved.")
            approved_events.append(item)
        elif input_approval == 'n':
            print("Event not approved.")
            rejected_events.append(item)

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

with open('Approved_Events.json', 'w', encoding = "utf-8") as approved_file:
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
            exit(1)

             










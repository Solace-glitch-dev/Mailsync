import pathlib 
import shutil 
import hashlib
import json





with open('Events_to_upload.json', 'r', encoding = "utf-8") as file:
    loaded_events = json.load(file)

approved_events = []
rejected_events = []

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

                
                


             










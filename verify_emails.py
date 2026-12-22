import os
from datetime import datetime
import json
from dotenv import load_dotenv
import firebase_admin
from firebase_admin import credentials, db

load_dotenv()

FIREBASE_DB_URL = os.getenv("FIREBASE_DB_URL")
FIREBASE_CRED_PATH = "DB_KEY.json"
    
cred = credentials.Certificate(FIREBASE_CRED_PATH)
firebase_admin.initialize_app(cred, {"databaseURL": FIREBASE_DB_URL})

root_ref = db.reference("/")
raw_ref = db.reference("Rawdata")

# 1. Fetch all pending entries from /Rawdata
raw_snapshot = raw_ref.get() or {}

if not raw_snapshot:
    print("No pending entries in /Rawdata.")
    exit(0)

approved_items = {}
rejected_items = {}

# 2. Authenticate/review each item in memory (nothing is modified in Firebase yet)
for uid_key, mail_data in raw_snapshot.items():
    uid_str = str(uid_key)
    item = json.loads(mail_data) if isinstance(mail_data, str) else mail_data

    print(
        f"[{uid_str}] {item.get('Subject')}\n"
        f"Venue: {item.get('Venue')}\n"
        f"Legacy Date: {item.get('Date')}\n"
        f"Actual Event Date: {item.get('EventDate', '-1')}\n"
        f"Event Start Time: {item.get('StartTime', '-1')}\n"
        f"Time Zone: {item.get('TimeZone', '-1')}\n"
        f"Registration Deadline: {item.get('RegistrationDeadline', '-1')}\n"
        f"Summary: {item.get('Summary')}\n"
    )
    input_approval = input("Do you approve this event? (Y/N): ").strip().lower()

    while input_approval not in ["y", "n"]:
        print("Invalid input. Please enter 'Y' for yes or 'N' for no.")
        input_approval = input("Do you approve this event? (Y/N): ").strip().lower()

    structured_payload = {
        "Subject": item.get("Subject", "-1"),
        "Date": item.get("Date", "-1"),
        "Venue": item.get("Venue", "-1"),
        "Summary": item.get("Summary", ""),
        "Tag": item.get("Tag", "other"),
        "EventDate": item.get("EventDate", "-1"),
        "StartTime": item.get("StartTime", "-1"),
        "TimeZone": item.get("TimeZone", "-1"),
        "RegistrationDeadline": item.get("RegistrationDeadline", "-1"),
        "anything_else": " "
    }

    if input_approval == "y":
        print("Event approved.\n")
        structured_payload["VerifiedAt"] = datetime.now().strftime("%Y-%m-%d")
        approved_items[uid_str] = structured_payload
    else:
        print("Event rejected.\n")
        rejected_items[uid_str] = structured_payload

# 3. Final confirmation before executing the atomic commit
confirm = input(f"Commit {len(approved_items)} to VerifiedData, {len(rejected_items)} to RejectedData, and clear Rawdata? (y/n): ").strip().lower()
while confirm not in ["y", "n"]:
    confirm = input("Invalid input. Commit changes to Firebase? (y/n): ").strip().lower()

if confirm == "y":
    multi_path_updates = {}

    # Stage approved entries into /VerifiedData/<uid>
    for uid_str, payload in approved_items.items():
        multi_path_updates[f"VerifiedData/{uid_str}"] = payload
        print(f"[VERIFIED] {uid_str} - {payload['Subject']} - {payload['Date']}")

    # Stage rejected entries into /RejectedData/<uid>
    for uid_str, payload in rejected_items.items():
        multi_path_updates[f"RejectedData/{uid_str}"] = payload
        print(f"[REJECTED] {uid_str} - {payload['Subject']}")

    # Delete ONLY the processed UIDs from /Rawdata (safer than wiping the entire /Rawdata root)
    for uid_str in raw_snapshot.keys():
        multi_path_updates[f"Rawdata/{uid_str}"] = None

    # Execute all writes and deletions as a single atomic transaction
    root_ref.update(multi_path_updates)
    print(f"\nSuccess: {len(approved_items)} moved to /VerifiedData, {len(rejected_items)} moved to /RejectedData, and processed entries cleared from /Rawdata.")
else:
    print("Aborted. No changes were made to Firebase; /Rawdata remains intact.")

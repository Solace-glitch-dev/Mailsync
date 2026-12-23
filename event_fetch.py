import os
import json
from datetime import datetime
from imap_tools import MailBox, AND, NOT
from google import genai
from google.genai import types
import firebase_admin
from firebase_admin import credentials, db

USERNAME = os.getenv("USERNAME")
PASSWORD = os.getenv("PASSWORD")
GEMINI_API = os.getenv("GEMINI_API_KEY")
FOLDER = "Processed"
FIREBASE_DB_URL = os.getenv("FIREBASE_DB_URL")
FIREBASE_CREDENTIALS_JSON = os.getenv("FIREBASE_CREDENTIALS_JSON")

EXISTING_FIELDS = ("Subject", "Date", "Venue", "Tag", "Summary")
STRUCTURED_FIELDS = ("EventDate", "StartTime", "TimeZone", "RegistrationDeadline")


def validate_extracted_data(data):
    if not isinstance(data, dict):
        raise ValueError("Model response must be a JSON object")

    missing_existing = [field for field in EXISTING_FIELDS if field not in data]
    if missing_existing:
        raise ValueError(f"Missing required fields: {', '.join(missing_existing)}")

    result = {}
    for field in (*EXISTING_FIELDS, *STRUCTURED_FIELDS):
        value = data.get(field, "-1") if field in STRUCTURED_FIELDS else data[field]
        if not isinstance(value, str):
            raise ValueError(f"Field {field} must be a string")
        if field in STRUCTURED_FIELDS and not value.strip():
            value = "-1"
        result[field] = value

    for field in ("EventDate", "RegistrationDeadline"):
        value = result[field]
        if value != "-1":
            try:
                datetime.strptime(value, "%Y-%m-%d")
            except ValueError as exc:
                raise ValueError(f"Field {field} must be YYYY-MM-DD or '-1'") from exc
            if len(value) != 10:
                raise ValueError(f"Field {field} must be YYYY-MM-DD or '-1'")

    value = result["StartTime"]
    if value != "-1":
        try:
            datetime.strptime(value, "%H:%M")
        except ValueError as exc:
            raise ValueError("Field StartTime must be HH:MM or '-1'") from exc
        if len(value) != 5:
            raise ValueError("Field StartTime must be HH:MM or '-1'")

    return result

if not firebase_admin._apps:
    cred_dict = json.loads(FIREBASE_CREDENTIALS_JSON)
    cred = credentials.Certificate(cred_dict)
    firebase_admin.initialize_app(cred, {"databaseURL": FIREBASE_DB_URL})


def fetch_email():
    responses_by_uid = {}
    client = genai.Client(api_key=GEMINI_API)

    instructions = '''You are an information extraction assistant. Given an email's content (and optional metadata), extract key details and return a single valid JSON object matching this exact schema:

{
  "Subject": "string",
  "Date": "string",
  "Venue": "string",
  "Tag": "event | competition | scholarship | hackathon| tournament, other",
  "Summary": "string",
  "EventDate": "string",
  "StartTime": "string",
  "TimeZone": "string",
  "RegistrationDeadline": "string"
}

Field rules:
1. "Subject": Write a clear, concise, and accurate subject line reflecting the email's core content. Clean up noisy prefixes (such as "Re:", "Fwd:") or vague original subjects if needed.
2. "Date": Extract the primary event date, deadline, or relevant date mentioned in the email (preferably in ISO format YYYY-MM-DD or clear explicit date/time as written if no exact date is given). If no date or deadline is present, output the exact string "-1".
3. "Venue": Extract the physical location, room/building, or online platform/link if specified as the venue. If no venue is mentioned or applicable, output the exact string "-1".
4. "Tag": Choose strictly ONE value from ["event", "competition", "scholarship","hackathon","tournament", "other"] in lowercase:
- "event": webinars, workshops, seminars, conferences, meetups, talks, or sessions.
- "competition": contests, challenges, or awards with entry/judging.
- "hackathon": hackathons.
-"tournament": tournaments.
- "scholarship": grants, fellowships, financial aid, stipends, or funding opportunities.
- "other": anything that does not fit the above categories.
If multiple categories apply, choose the primary focus of the email.
5. "Summary": Write a factual, complete, and concise summary covering all key details (who, what, when, where, key requirements/deadlines, and action items) without adding outside information or speculation.
6. "EventDate": The actual date the event takes place, normalized to YYYY-MM-DD. Never put a registration or submission deadline here. Use "-1" unless the actual event date is explicitly identifiable.
7. "StartTime": The explicitly stated event starting time, normalized to 24-hour HH:MM only when unambiguous. Never infer it; otherwise use "-1".
8. "TimeZone": Only an explicitly mentioned, unambiguous timezone. Prefer a recognized timezone identifier when safely determinable. Never assume Pakistan or NUST timezone; otherwise use "-1".
9. "RegistrationDeadline": The explicitly stated registration closing date, normalized to YYYY-MM-DD when unambiguous; otherwise use "-1".

Output constraints:
- Output ONLY raw, valid JSON. Do not include markdown code fences (```), explanations, or extra text.
- Rely strictly on facts stated in the email; never invent dates, venues, or requirements.
- Return every schema field as a string. Keep "Date"'s existing meaning as the primary event date, deadline, or other relevant date; do not use it as a substitute for "EventDate".
- If the email text is empty or unreadable, still return valid JSON with "-1" for missing fields and "other" for "Tag".'''

    with MailBox("imap.gmail.com").login(USERNAME, PASSWORD, "Inbox") as mb:
        criteria = AND(
            NOT(text="lost"), NOT(text="Lost"), NOT(text="Found"), NOT(text="found"),
            NOT(text="Security alert"), NOT(text="Khappa"), NOT(text="Assignment"),
            NOT(text="Verification"), NOT(text="Hiring"), NOT(text="Internship"),
            NOT(text="Intern"), NOT(text="Survey"), NOT(text="Makeup")
        )
        if not mb.folder.exists(FOLDER):
            mb.folder.create(FOLDER)

        for msg in mb.fetch(criteria=criteria, limit=5, reverse=True, mark_seen=False):
            try:
                try:
                    print("Working on model 1.")
                    response = client.models.generate_content(
                        model="gemini-3.5-flash",
                        contents=msg.text,
                        config=types.GenerateContentConfig(
                            system_instruction=instructions,
                            response_mime_type="application/json",
                            temperature=0.0,
                        ),
                    )
                except Exception:
                    print("Working on model 2.")
                    response = client.models.generate_content(
                        model="gemini-3.6-flash",
                        contents=msg.text,
                        config=types.GenerateContentConfig(
                            system_instruction=instructions,
                            response_mime_type="application/json",
                            temperature=0.0,
                        ),
                    )
                print(response.text, "\n")
                # Parse into a Python dict so Firebase stores native JSON nodes, not an escaped string
                parsed_response = json.loads(response.text)
                responses_by_uid[str(msg.uid)] = validate_extracted_data(parsed_response)

            except Exception as e:
                print(f"Failed to process UID {msg.uid}: {e}")

    # Batch-write all extracted entries to Realtime Database in a single network call
    if responses_by_uid:
        ref = db.reference("Rawdata")
        ref.update(responses_by_uid)
        #mb.move(list(responses_by_uid.keys()), FOLDER)
        print(f"Upserted {len(responses_by_uid)} entries to Firebase Realtime Database.")


fetch_email()

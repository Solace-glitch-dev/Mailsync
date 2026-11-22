import hashlib
import libsql
import os
from imap_tools import MailBox, AND, NOT

from google import genai
from google.genai import types
import json


USERNAME = os.getenv("USERNAME")
PASSWORD = os.getenv("PASSWORD")
GEMINI_API = os.getenv("GEMINI_API_KEY")
DATABASE_URL = os.getenv("DATABASE_URL")
DATABASE_TOKEN = os.getenv("DATABASE_TOKEN")
FOLDER = "Processed"


def fetch_email():
    uids = []
    responses_by_uid = {}
    with MailBox("imap.gmail.com").login(USERNAME, PASSWORD, "Inbox") as mb:
        criteria = AND(NOT(text="lost"),NOT(text="Lost"),NOT(text="Found"),NOT(text="found"),NOT(text="Security alert"),NOT(text="Khappa"),
                       NOT(text="Assignment"), NOT(text="Verification"),NOT(text="Hiring"),NOT(text="Internship"),NOT(text="Intern"),NOT(text="Survey")
                       )
        if not mb.folder.exists(FOLDER):
            mb.folder.create(FOLDER)
        for msg in mb.fetch(criteria=criteria, limit =5, reverse=True, mark_seen=False):
            text = msg.text
            client = genai.Client(api_key=GEMINI_API)
            
        
            instructions = '''You are an information extraction assistant. Given an email's content (and optional metadata), extract key details and return a single valid JSON object matching this exact schema:

                        {
                        "Subject": "string",
                        "Date": "string",
                        "Venue": "string",
                        "Tag": "event | competition | scholarship | other",
                        "Summary": "string"
                        }

                        Field rules:
                        1. "Subject": Write a clear, concise, and accurate subject line reflecting the email's core content. Clean up noisy prefixes (such as "Re:", "Fwd:") or vague original subjects if needed.
                        2. "Date": Extract the primary event date, deadline, or relevant date mentioned in the email (preferably in ISO format YYYY-MM-DD or clear explicit date/time as written if no exact date is given). If no date or deadline is present, output the exact string "-1".
                        3. "Venue": Extract the physical location, room/building, or online platform/link if specified as the venue. If no venue is mentioned or applicable, output the exact string "-1".
                        4. "Tag": Choose strictly ONE value from ["event", "competition", "scholarship", "other"] in lowercase:
                        - "event": webinars, workshops, seminars, conferences, meetups, talks, or sessions.
                        - "competition": hackathons, contests, challenges, tournaments, or awards with entry/judging.
                        - "scholarship": grants, fellowships, financial aid, stipends, or funding opportunities.
                        - "other": anything that does not fit the above categories.
                        If multiple categories apply, choose the primary focus of the email.
                        5. "Summary": Write a factual, complete, and concise summary covering all key details (who, what, when, where, key requirements/deadlines, and action items) without adding outside information or speculation.

                        Output constraints:
                        - Output ONLY raw, valid JSON. Do not include markdown code fences (```), explanations, or extra text.
                        - Rely strictly on facts stated in the email; never invent dates, venues, or requirements.
                        - If the email text is empty or unreadable, still return valid JSON with "-1" for missing fields and "other" for "Tag"..'''
            
            
            try:
                try:
                    print("Working on model 1.")
                    response = client.models.generate_content(
                    model='gemini-3.5-flash',
                    contents=msg.text,
                    config=types.GenerateContentConfig(
                    system_instruction=instructions,
                    response_mime_type="application/json",
                    temperature=0.0,
                    ))
                    print(response.text, "\n")
                    
                                
                except:
                        print("Working on model 2.")
                        response = client.models.generate_content(
                        model='gemini-3.6-flash',
                        contents=msg.text,
                        config=types.GenerateContentConfig(
                        system_instruction=instructions,
                        response_mime_type="application/json",
                        temperature=0.0,))
                        print(response.text, "\n")
                responses_by_uid[msg.uid] = response.text

            except:
                print("Both models didn't work.")

            uids.append(msg.uid)

     
            mb.move(msg.uid, FOLDER)

        conn = libsql.connect(database=os.environ["DATABASE_URL"],
                              auth_token=os.environ["DATABASE_TOKEN"])
        
        for i in uids:
            uid_int = int(i)
            raw_val = responses_by_uid[i]
            payload_str = raw_val if isinstance(raw_val, str) else json.dumps(raw_val)

            conn.execute("""
            INSERT INTO raw_data (id, column_2)
            VALUES (?, ?)
            ON CONFLICT(id) DO UPDATE SET
            column_2 = excluded.column_2
            """,
            (uid_int, payload_str),)
        conn.commit()
        conn.close()

        """os.makedirs("output", exist_ok=True)
        with open("output/emails.json","w") as f:
            json.dump(responses_by_uid, f,)"""
        
        
                        
fetch_email()

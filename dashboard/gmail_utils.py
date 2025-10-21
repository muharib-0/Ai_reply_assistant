import os.path
import base64
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from email.mime.text import MIMEText
import base64

# Define the scopes (must be the same as gmail_auth.py)
SCOPES = [
    'https://www.googleapis.com/auth/gmail.readonly',
    'https://www.googleapis.com/auth/gmail.modify'
]

# Path to your token file
TOKEN_PATH = 'token.json'
CREDS_PATH = 'credentials.json'

def get_gmail_service():
    """
    Authenticates with the Gmail API and returns a service object.
    """
    creds = None
    # Check if token.json exists
    if os.path.exists(TOKEN_PATH):
        creds = Credentials.from_authorized_user_file(TOKEN_PATH, SCOPES)

    # If there are no (valid) credentials available, refresh or return None
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            try:
                print("Refreshing Gmail token...")
                creds.refresh(Request())
                # Save the refreshed credentials
                with open(TOKEN_PATH, 'w') as token:
                    token.write(creds.to_json())
            except Exception as e:
                print(f"Error refreshing token: {e}")
                return None
        else:
            # This should not happen in the web app. 
            # Run gmail_auth.py first.
            print("No valid token. Run gmail_auth.py first.")
            return None

    try:
        service = build('gmail', 'v1', credentials=creds)
        return service
    except Exception as e:
        print(f"Error building Gmail service: {e}")
        return None
    



def create_and_send_reply(service, original_msg_id, reply_body):
    """
    Creates and sends a reply to a specific email.
    """
    try:
        # 1. Get the original message to reply to
        original_msg = service.users().messages().get(
            userId='me', 
            id=original_msg_id, 
            format='metadata'
        ).execute()

        headers = original_msg['payload']['headers']

        # 2. Find the required headers for threading
        subject = next(h['value'] for h in headers if h['name'] == 'Subject')
        to_email = next(h['value'] for h in headers if h['name'] == 'From')
        original_msg_header_id = next(h['value'] for h in headers if h['name'] == 'Message-ID')
        thread_id = original_msg['threadId']

        # 3. Get your own email address (to set the 'From' field)
        my_email = service.users().getProfile(userId='me').execute()['emailAddress']

        # 4. Create the reply message
        message = MIMEText(reply_body)
        message['to'] = to_email
        message['from'] = my_email
        message['subject'] = subject if subject.startswith("Re: ") else f"Re: {subject}"
        message['In-Reply-To'] = original_msg_header_id
        message['References'] = original_msg_header_id

        # 5. Base64 encode the message
        raw_message = base64.urlsafe_b64encode(message.as_bytes()).decode()

        send_body = {
            'raw': raw_message,
            'threadId': thread_id
        }

        # 6. Send the email
        service.users().messages().send(userId='me', body=send_body).execute()
        print(f"Reply sent to {to_email}")
        return True

    except Exception as e:
        print(f"Error sending email: {e}")
        return False    
    


def get_email_body(payload):
    """
    Recursively searches the Gmail API payload for the 'text/plain' body.
    Decodes it from base64.
    """
    body = ""

    # A payload can have a 'body' or 'parts'
    if 'parts' in payload:
        for part in payload['parts']:
            # Recursively search in parts
            body = get_email_body(part)
            if body:  # Found it in a sub-part
                return body
    elif 'body' in payload and payload['body'].get('data'):
        # This part has a body, check if it's plain text
        if payload.get('mimeType') == 'text/plain':
            try:
                data = payload['body']['data']
                # Decode from base64url
                decoded_data = base64.urlsafe_b64decode(data.encode('ASCII'))
                body = decoded_data.decode('utf-8')
                return body
            except Exception as e:
                print(f"Error decoding body: {e}")
                return ""

    # If we're at the top level of a multipart message,
    # it might not have a mimeType, but its parts do.
    # If we found no 'text/plain' part, return empty.
    return body    
import os.path
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

# Define the scopes. This asks for permission to read/write emails.
# For security, we're only asking to read, modify (mark as read), and send.
SCOPES = [
    'https://www.googleapis.com/auth/gmail.readonly',
    'https://www.googleapis.com/auth/gmail.modify',
    'https://www.googleapis.com/auth/gmail.send'
]

def main():
    """Shows basic usage of the Gmail API.
    Lists the user's Gmail labels.
    """
    creds = None
    # The file token.json stores the user's access and refresh tokens.
    if os.path.exists('token.json'):
        creds = Credentials.from_authorized_user_file('token.json', SCOPES)

    # If there are no (valid) credentials available, let the user log in.
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            print("Refreshing expired token...")
            creds.refresh(Request())
        else:
            print("No valid token found. Starting authorization flow...")
            # Note: We set port=8080 to match what we set in the Google Cloud Console.
            flow = InstalledAppFlow.from_client_secrets_file(
                'credentials.json', SCOPES)
            creds = flow.run_local_server(port=8080)

        # Save the credentials for the next run
        with open('token.json', 'w') as token:
            token.write(creds.to_json())
        print("Token saved to token.json")

    try:
        # Build the Gmail service
        service = build('gmail', 'v1', credentials=creds)

        # Call the Gmail API to test
        results = service.users().labels().list(userId='me').execute()
        labels = results.get('labels', [])

        if not labels:
            print('No labels found.')
        else:
            print('\n--- Google Authentication Successful! ---')
            print('Your app can now access Gmail.')
            print('Labels found:')
            for label in labels:
                print(f"- {label['name']}")

        print("\nSetup complete. You can now close this script and run your Django server.")

    except Exception as e:
        print(f'An error occurred: {e}')

if __name__ == '__main__':
    main()
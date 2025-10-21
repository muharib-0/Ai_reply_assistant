from .models import Message
from django.shortcuts import render
from django.http import JsonResponse
import google.generativeai as genai
import os, json
from dotenv import load_dotenv
from django.shortcuts import redirect
from .models import Message  # Make sure this is imported
from .gmail_utils import get_gmail_service # Import our new function
import base64
from .gmail_utils import create_and_send_reply
from .gmail_utils import  get_email_body

# Load environment variables
load_dotenv()

# Configure Gemini
genai.configure(api_key=os.getenv("GEMINI_API_KEY"))

 # Make sure this is imported at the top

def dashboard_view(request):
    # This is the line that was missing!
    # It fetches all messages from the database to display them.
    all_messages = Message.objects.all().order_by('-created_at')[:5]

    context = {
        'messages': all_messages
    }
    return render(request, "dashboard/dashboard.html", context)

def classify_message_importance(snippet):
    """
    Uses Gemini to classify if an email snippet is important and needs a reply.
    """
    try:
        # We use a very specific prompt to get a "YES" or "NO" answer
        prompt = (
            "Analyze the following email snippet. Does it ask a direct question, "
            "request a specific action, or seem to require a reply? "
            "Answer with only the single word 'YES' or 'NO'.\n\n"
            f"Snippet: \"{snippet}\""
        )

        model = genai.GenerativeModel("models/gemini-pro-latest")
        response = model.generate_content(prompt)

        # Clean up the response
        classification = response.text.strip().upper()

        if "YES" in classification:
            print(f"Classification: IMPORTANT")
            return True
        else:
            print(f"Classification: NOT IMPORTANT")
            return False

    except Exception as e:
        print(f"Error in classification: {e}")
        return False # Default to not important if AI fails

def generate_reply(request):
    if request.method == "POST":
        try:
            data = json.loads(request.body)
            message_id = data.get("messageId")

            if not message_id:
                return JsonResponse({"error": "Message ID not provided"}, status=400)

            message_obj = Message.objects.get(id=message_id)

            # --- 1. CLASSIFY FIRST ---
            # Only classify if it hasn't been classified before
            if message_obj.is_important is None:
                print(f"Classifying message {message_id}...")
                is_important = classify_message_importance(message_obj.content)
                message_obj.is_important = is_important
                message_obj.save()

            # --- 2. CHECK IF IMPORTANT ---
            if not message_obj.is_important:
                print("Message is not important, not generating reply.")
                return JsonResponse({"status": "not_important", "message": "AI classified this as not needing a reply."})

            # --- 3. GENERATE REPLY (if important) ---
            print(f"Generating reply for important message {message_id}...")
            model = genai.GenerativeModel("models/gemini-pro-latest")
            prompt = (
               "You are an AI assistant writing an email reply. "
                "Your task is to generate *only* the email body text for a polite, professional reply. "
                "Do not include a subject line. "
                "Do not provide multiple options. "
                "Do not add any prefix text like 'Here is the draft:'.\n\n"
                "Here is the email snippet you are replying to:\n"
                f"\"{message_obj.full_content}\"\n\n"
                "Generate *only* the reply text."
            )
            response = model.generate_content(prompt)
            ai_reply_text = response.text

            message_obj.ai_reply = ai_reply_text
            message_obj.save()

            return JsonResponse({"reply": ai_reply_text, "messageId": message_id})

        except Message.DoesNotExist:
            return JsonResponse({"error": "Message not found in database"}, status=404)
        except Exception as e:
            print("❌ ERROR:", e)
            return JsonResponse({"error": str(e)}, status=500)

    return JsonResponse({"error": "Invalid request"}, status=400)


def fetch_emails(request):
    print("Attempting to fetch emails...")
    service = get_gmail_service()

    if not service:
        print("Failed to get Gmail service.")
        return redirect('dashboard')

    try:
        results = service.users().messages().list(
            userId='me', 
            labelIds=['INBOX'], 
            q="is:unread",
            maxResults=5
        ).execute()

        messages = results.get('messages', [])

        if not messages:
            print("No unread messages found.")
        else:
            print(f"Found {len(messages)} unread messages.")
            for msg_summary in messages:
                msg_id = msg_summary['id']
                thread_id = msg_summary['threadId']

                if not Message.objects.filter(gmail_message_id=msg_id).exists():

                    msg = service.users().messages().get(userId='me', id=msg_id, format='full').execute()

                    sender = ""
                    for header in msg['payload']['headers']:
                        if header['name'] == 'From':
                            sender = header['value']
                            break

                    snippet = msg['snippet']
                    full_content = get_email_body(msg['payload'])
                    # --- WE REMOVED THE CLASSIFIER AND TIME.SLEEP ---

                    Message.objects.create(
                        source='email',
                        sender=sender,
                        content=snippet,
                        full_content=full_content,
                        is_important=None,  # <-- Save as "Not Classified Yet"
                        gmail_message_id=msg_id,
                        gmail_thread_id=thread_id
                    )
                    print(f"Saved email from {sender}")

                service.users().messages().modify(
                    userId='me', 
                    id=msg_id, 
                    body={'removeLabelIds': ['UNREAD']}
                ).execute()

    except Exception as e:
        print(f"An error occurred fetching emails: {e}")

    return redirect('dashboard')


def send_email_reply(request):
    if request.method == "POST":
        try:
            data = json.loads(request.body)
            message_id = data.get('messageId')

            msg = Message.objects.get(id=message_id)

            if not msg.ai_reply:
                return JsonResponse({"error": "No AI reply generated for this message."}, status=400)
            if not msg.gmail_message_id:
                return JsonResponse({"error": "Cannot find original Gmail message ID."}, status=400)

            service = get_gmail_service()
            if not service:
                return JsonResponse({"error": "Could not connect to Gmail service."}, status=500)

            # Send the email
            success = create_and_send_reply(service, msg.gmail_message_id, msg.ai_reply)

            if success:
                # Mark as replied in our database
                msg.replied = True
                msg.save()
                return JsonResponse({"status": "success", "message": "Reply sent!"})
            else:
                return JsonResponse({"error": "Failed to send email via Gmail API."}, status=500)

        except Message.DoesNotExist:
            return JsonResponse({"error": "Message not found."}, status=404)
        except Exception as e:
            return JsonResponse({"error": str(e)}, status=500)

    return JsonResponse({"error": "Invalid request method"}, status=400)
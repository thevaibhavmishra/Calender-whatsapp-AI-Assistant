# Main backend application entry point
from fastapi import FastAPI, HTTPException, Request, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse, Response
import os
from dotenv import load_dotenv
import re
import html
from datetime import datetime

from auth import get_auth_url, get_token_from_code
from calendar_service import (
    get_calendar_events, 
    create_calendar_event, 
    parse_meeting_request, 
    build_event_payload
)
from ai_service import chat_with_ai

load_dotenv()

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Get public URL from environment
PUBLIC_URL = os.getenv('PUBLIC_URL', 'http://localhost:8000')

# Session storage
sessions = {}
pending_auth = {}
pending_meetings = {}

@app.get("/")
def home():
    return {"status": "WhatsApp Meeting Assistant Running", "url": PUBLIC_URL}

@app.get("/auth/login")
def login(phone: str = None):
    """Start Microsoft OAuth login"""
    state = phone if phone else '12345'
    auth_url = get_auth_url(state_value=state)
    
    if phone:
        pending_auth[phone] = True
    
    return RedirectResponse(auth_url)

@app.get("/auth/callback")
def callback(code: str, state: str = None):
    """Handle Microsoft OAuth callback"""
    token_data = get_token_from_code(code)
    
    user_id = token_data.get('id_token_claims', {}).get('preferred_username')
    if not user_id:
        user_id = token_data.get('id_token_claims', {}).get('oid', 'user_default')
    
    sessions[user_id] = {
        'access_token': token_data['access_token'],
        'refresh_token': token_data.get('refresh_token')
    }
    
    # If WhatsApp auth
    if state and 'whatsapp' in state.lower():
        phone_number = state.replace(' ', '+')
        sessions[phone_number] = sessions[user_id]
        pending_auth.pop(phone_number, None)
        
        print(f"✅ Linked '{phone_number}' to user {user_id}")
        print(f"📝 Active sessions: {list(sessions.keys())}")
        
        # Send confirmation via Twilio
        try:
            from twilio.rest import Client
            
            account_sid = os.getenv('TWILIO_ACCOUNT_SID')
            auth_token = os.getenv('TWILIO_AUTH_TOKEN')
            twilio_number = os.getenv('TWILIO_WHATSAPP_NUMBER', 'whatsapp:+14155238886')
            
            client = Client(account_sid, auth_token)
            
            confirmation_msg = """✅ Authentication Successful!

Your Microsoft account is now connected to this WhatsApp number.

Try asking me:
- "What's my next meeting?"
- "Do I have meetings today?"
- "Am I free at 3pm tomorrow?"
- "Schedule team standup tomorrow at 10am"

I'm ready to help! 🤖"""
            
            client.messages.create(
                from_=twilio_number,
                to=phone_number,
                body=confirmation_msg
            )
            
            print(f"📤 Sent confirmation message to {phone_number}")
            
        except Exception as e:
            print(f"❌ Failed to send confirmation: {str(e)}")
        
        # Redirect to WhatsApp
        clean_number = phone_number.replace('whatsapp:', '').replace('+', '')
        whatsapp_url = f"https://wa.me/{clean_number}"
        
        return Response(
            content=f"""
            <html>
                <head>
                    <meta http-equiv="refresh" content="2;url={whatsapp_url}">
                    <meta name="viewport" content="width=device-width, initial-scale=1">
                    <style>
                        body {{
                            font-family: Arial, sans-serif;
                            text-align: center;
                            padding: 50px 20px;
                            background: linear-gradient(135deg, #25D366 0%, #128C7E 100%);
                        }}
                        .container {{
                            background: white;
                            padding: 40px;
                            border-radius: 15px;
                            max-width: 500px;
                            margin: 0 auto;
                            box-shadow: 0 10px 40px rgba(0,0,0,0.2);
                        }}
                        h1 {{ color: #25D366; margin-bottom: 20px; }}
                        .success {{ font-size: 60px; margin-bottom: 20px; }}
                        p {{ font-size: 18px; color: #666; }}
                        .redirect {{ margin-top: 20px; font-size: 14px; }}
                        a {{ color: #25D366; text-decoration: none; font-weight: bold; }}
                    </style>
                </head>
                <body>
                    <div class="container">
                        <div class="success">✅</div>
                        <h1>Authentication Successful!</h1>
                        <p>Redirecting you back to WhatsApp...</p>
                        <p class="redirect">If not redirected, <a href="{whatsapp_url}">click here</a></p>
                    </div>
                </body>
            </html>
            """,
            media_type="text/html"
        )
    
    return Response(content="✅ Authenticated! You can close this page.", media_type="text/html")

@app.post("/webhook/whatsapp")
async def whatsapp_webhook(
    From: str = Form(...),
    Body: str = Form(...),
    ProfileName: str = Form(None)
):
    """Handle incoming WhatsApp messages"""
    
    phone_number = From
    user_message = Body.strip()
    
    print(f"📱 Message from {phone_number}: {user_message}")
    
    # Check authentication
    if phone_number not in sessions:
        auth_url = f"{PUBLIC_URL}/auth/login?phone={phone_number}"
        
        response_msg = f"""👋 Welcome to your AI Meeting Assistant!

To get started, authenticate your Microsoft account:

{auth_url}

After authentication, ask me about your meetings or schedule new ones!"""
        
        return Response(
            content=f'<?xml version="1.0" encoding="UTF-8"?><Response><Message>{response_msg}</Message></Response>',
            media_type='application/xml'
        )
    
    # User is authenticated
    print(f"✅ User authenticated")
    
    try:
        access_token = sessions[phone_number]['access_token']
        
        # Check if confirming a pending meeting
        if user_message.lower() in ['yes', 'confirm', 'y', 'ok', '✅']:
            if phone_number in pending_meetings:
                print(f"📅 Creating confirmed meeting...")
                event_payload = pending_meetings[phone_number]
                
                try:
                    created_event = create_calendar_event(access_token, event_payload)
                    
                    start_time = datetime.fromisoformat(event_payload['start']['dateTime'].replace('Z', '+00:00'))
                    
                    response_msg = f"""✅ Meeting Created Successfully!

📅 {event_payload['subject']}
🕐 {start_time.strftime('%A, %B %d at %I:%M %p')}

The meeting has been added to your calendar!"""
                    
                    if event_payload.get('attendees'):
                        response_msg += "\n\nInvitations have been sent to all attendees."
                    
                    del pending_meetings[phone_number]
                    
                    return Response(
                        content=f'<?xml version="1.0" encoding="UTF-8"?><Response><Message>{html.escape(response_msg)}</Message></Response>',
                        media_type='application/xml'
                    )
                    
                except Exception as e:
                    print(f"❌ Failed to create meeting: {str(e)}")
                    response_msg = f"Sorry, failed to create meeting: {str(e)[:200]}"
                    del pending_meetings[phone_number]
                    
                    return Response(
                        content=f'<?xml version="1.0" encoding="UTF-8"?><Response><Message>{html.escape(response_msg)}</Message></Response>',
                        media_type='application/xml'
                    )
        
        # Check if canceling pending meeting
        if user_message.lower() in ['no', 'cancel', 'n', '❌']:
            if phone_number in pending_meetings:
                del pending_meetings[phone_number]
                return Response(
                    content='<?xml version="1.0" encoding="UTF-8"?><Response><Message>❌ Meeting creation cancelled.</Message></Response>',
                    media_type='application/xml'
                )
        
        # Check if requesting a meeting link
        link_match = re.match(r'link\s+(\d+)', user_message.lower())
        
        if link_match:
            print(f"🔗 Link request for meeting #{link_match.group(1)}")
            meeting_num = int(link_match.group(1))
            
            events = get_calendar_events(access_token)
            now = datetime.utcnow()
            
            today_events = []
            upcoming_events = []
            
            for event in events:
                event_start = datetime.fromisoformat(event['start'].replace('Z', '+00:00'))
                is_today = event_start.date() == now.date()
                is_future = event_start > now
                
                if is_today and is_future:
                    today_events.append(event)
                elif is_future:
                    upcoming_events.append(event)
            
            all_events = today_events + upcoming_events[:10]
            
            if 1 <= meeting_num <= len(all_events):
                event = all_events[meeting_num - 1]
                link = event.get('webLink', '')
                
                if link:
                    response_msg = f"""🔗 Meeting Link

📅 {event['subject']}

{link}

Tap the link above to join!"""
                else:
                    response_msg = f"Sorry, no link available for: {event['subject']}"
            else:
                response_msg = f"Meeting #{meeting_num} not found. You have {len(all_events)} upcoming meetings."
            
            return Response(
                content=f'<?xml version="1.0" encoding="UTF-8"?><Response><Message>{html.escape(response_msg)}</Message></Response>',
                media_type='application/xml'
            )
        
        # Check if scheduling a meeting
        schedule_keywords = ['schedule', 'create meeting', 'book', 'set up meeting', 'arrange meeting', 'create a meeting']
        
        if any(keyword in user_message.lower() for keyword in schedule_keywords):
            print(f"📅 Scheduling request detected")
            
            try:
                # Parse the request
                parsed_data = parse_meeting_request(user_message)
                event_payload = build_event_payload(parsed_data)
                
                # Format confirmation message
                start_time = datetime.fromisoformat(event_payload['start']['dateTime'].replace('Z', '+00:00'))
                end_time = datetime.fromisoformat(event_payload['end']['dateTime'].replace('Z', '+00:00'))
                
                duration_minutes = (end_time - start_time).seconds // 60
                
                confirmation_msg = f"""📅 Please Confirm Meeting Details:

📝 Title: {event_payload['subject']}
🕐 Date & Time: {start_time.strftime('%A, %B %d at %I:%M %p')}
⏱️ Duration: {duration_minutes} minutes
"""
                
                if event_payload.get('attendees'):
                    attendee_emails = [a['emailAddress']['address'] for a in event_payload['attendees']]
                    confirmation_msg += f"👥 Attendees: {', '.join(attendee_emails)}\n"
                
                confirmation_msg += "\n✅ Reply 'yes' to confirm\n❌ Reply 'no' to cancel"
                
                # Store for confirmation
                pending_meetings[phone_number] = event_payload
                
                return Response(
                    content=f'<?xml version="1.0" encoding="UTF-8"?><Response><Message>{html.escape(confirmation_msg)}</Message></Response>',
                    media_type='application/xml'
                )
                
            except Exception as e:
                print(f"❌ Parsing error: {str(e)}")
                import traceback
                traceback.print_exc()
                
                error_msg = """❌ I couldn't understand the meeting details.

Please use this format:
"Schedule [meeting name] on [date] at [time]"

Examples:
- "Schedule team sync tomorrow at 3pm"
- "Create meeting called Project Review on Jan 25 at 2:30pm for 1 hour"
- "Book client call next Monday at 10am with john@example.com"
"""
                
                return Response(
                    content=f'<?xml version="1.0" encoding="UTF-8"?><Response><Message>{html.escape(error_msg)}</Message></Response>',
                    media_type='application/xml'
                )
        
        # Normal AI chat for other queries
        print(f"💬 Processing as normal chat...")
        events = get_calendar_events(access_token)
        print(f"📅 Retrieved {len(events)} events")
        
        ai_response = chat_with_ai(user_message, events)
        print(f"🤖 AI response: {len(ai_response)} chars")
        
        # Clean markdown for WhatsApp
        ai_response = ai_response.replace('**', '').replace('*', '').replace('_', '')
        
        # Handle long messages - split if needed
        max_length = 1500
        
        if len(ai_response) <= max_length:
            return Response(
                content=f'<?xml version="1.0" encoding="UTF-8"?><Response><Message>{html.escape(ai_response)}</Message></Response>',
                media_type='application/xml'
            )
        else:
            # Split into multiple messages
            print(f"📤 Splitting long message into chunks...")
            
            from twilio.rest import Client
            
            account_sid = os.getenv('TWILIO_ACCOUNT_SID')
            auth_token = os.getenv('TWILIO_AUTH_TOKEN')
            twilio_number = os.getenv('TWILIO_WHATSAPP_NUMBER', 'whatsapp:+14155238886')
            
            client = Client(account_sid, auth_token)
            
            # Split into chunks
            chunks = [ai_response[i:i+max_length] for i in range(0, len(ai_response), max_length)]
            
            for i, chunk in enumerate(chunks):
                message_body = f"({i+1}/{len(chunks)})\n\n{chunk}"
                
                client.messages.create(
                    from_=twilio_number,
                    to=phone_number,
                    body=message_body
                )
                
                print(f"📤 Sent chunk {i+1}/{len(chunks)}")
            
            # Return empty response (already sent via API)
            return Response(
                content='<?xml version="1.0" encoding="UTF-8"?><Response></Response>',
                media_type='application/xml'
            )
        
    except Exception as e:
        print(f"❌ ERROR: {str(e)}")
        import traceback
        traceback.print_exc()
        
        error_msg = f"Sorry, I encountered an error: {str(e)[:150]}"
        
        return Response(
            content=f'<?xml version="1.0" encoding="UTF-8"?><Response><Message>{html.escape(error_msg)}</Message></Response>',
            media_type='application/xml'
        )

# Web UI endpoints (for testing)
@app.get("/api/calendar/{user_id}")
def get_calendar(user_id: str):
    if user_id not in sessions:
        raise HTTPException(401, "Not authenticated")
    
    access_token = sessions[user_id]['access_token']
    events = get_calendar_events(access_token)
    return {"events": events}

@app.post("/api/chat")
def chat(request: dict):
    user_id = request.get('user_id')
    message = request.get('message')
    
    if user_id not in sessions:
        raise HTTPException(401, "Not authenticated")
    
    access_token = sessions[user_id]['access_token']
    events = get_calendar_events(access_token)
    response = chat_with_ai(message, events)
    
    return {"response": response}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
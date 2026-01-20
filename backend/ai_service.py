# AI service module
import google.generativeai as genai
import os
from datetime import datetime

genai.configure(api_key=os.getenv('GEMINI_API_KEY'))

def chat_with_ai(user_message: str, events: list) -> str:
    """Chat with Gemini AI about calendar events"""
    
    # Categorize events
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
    
    # Format events for AI
    events_text = f"""Current Time: {datetime.now().strftime('%A, %B %d, %Y at %I:%M %p')}

=== TODAY'S MEETINGS ===
"""
    
    if today_events:
        for i, event in enumerate(today_events, 1):
            start_time = datetime.fromisoformat(event['start'].replace('Z', '+00:00'))
            
            # Shorten URL or just say "Link available"
            link_text = "🔗 Join Link" if event['webLink'] else "No link"
            
            events_text += f"{i}. {event['subject']}\n"
            events_text += f"   Time: {start_time.strftime('%I:%M %p')}\n"
            events_text += f"   Location: {event['location']}\n"
            events_text += f"   {link_text}\n\n"
    else:
        events_text += "No meetings scheduled for today\n\n"
    
    events_text += "\n=== UPCOMING MEETINGS (Next 10) ===\n"
    
    if upcoming_events:
        for i, event in enumerate(upcoming_events[:10], 1):
            start_time = datetime.fromisoformat(event['start'].replace('Z', '+00:00'))
            link_text = "🔗 Join Link" if event['webLink'] else "No link"
            
            events_text += f"{i}. {event['subject']}\n"
            events_text += f"   Time: {start_time.strftime('%a, %b %d at %I:%M %p')}\n"
            events_text += f"   Location: {event['location']}\n"
            events_text += f"   {link_text}\n\n"
    else:
        events_text += "No upcoming meetings\n"
    
    # Store full URLs separately for later use
    event_links = {}
    for i, event in enumerate(today_events + upcoming_events[:10], 1):
        if event.get('webLink'):
            event_links[i] = event['webLink']
    
    # Build AI prompt
    prompt = f"""You are a helpful WhatsApp meeting assistant.

{events_text}

User Question: "{user_message}"

Instructions:
- Be conversational and friendly
- Keep responses under 1200 characters
- Use emojis: 📅 dates, 🕐 times, 📍 locations
- When mentioning meetings, include their number (e.g., "Meeting #1")
- Format clearly with line breaks
- If user asks for a link, tell them to reply "link 1" or "link 2" etc.
- Don't include full URLs in response
"""
    
    # Call Gemini
    model = genai.GenerativeModel('gemini-2.0-flash')
    response = model.generate_content(prompt)
    
    return response.text
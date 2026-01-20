import requests
from datetime import datetime, timedelta
from dateutil import parser as date_parser
import pytz

GRAPH_API_ENDPOINT = 'https://graph.microsoft.com/v1.0'

def get_calendar_events(access_token: str, days_ahead=30):
    """Fetch calendar events from Outlook"""
    
    headers = {
        'Authorization': f'Bearer {access_token}',
        'Content-Type': 'application/json'
    }
    
    start_time = datetime.utcnow().isoformat() + 'Z'
    end_time = (datetime.utcnow() + timedelta(days=days_ahead)).isoformat() + 'Z'
    
    url = f"{GRAPH_API_ENDPOINT}/me/calendar/calendarView"
    params = {
        'startDateTime': start_time,
        'endDateTime': end_time,
        '$select': 'subject,start,end,location,webLink,bodyPreview,attendees',
        '$orderby': 'start/dateTime',
        '$top': 50
    }
    
    response = requests.get(url, headers=headers, params=params)
    
    if response.status_code != 200:
        raise Exception(f"Graph API error: {response.text}")
    
    events = response.json().get('value', [])
    
    formatted_events = []
    for event in events:
        formatted_events.append({
            'id': event['id'],
            'subject': event['subject'],
            'start': event['start']['dateTime'],
            'end': event['end']['dateTime'],
            'location': event.get('location', {}).get('displayName', 'No location'),
            'webLink': event.get('webLink', ''),
            'description': event.get('bodyPreview', '')[:150]
        })
    
    return formatted_events

def create_calendar_event(access_token: str, event_data: dict):
    """Create a new calendar event"""
    
    headers = {
        'Authorization': f'Bearer {access_token}',
        'Content-Type': 'application/json'
    }
    
    url = f"{GRAPH_API_ENDPOINT}/me/calendar/events"
    
    response = requests.post(url, headers=headers, json=event_data)
    
    if response.status_code not in [200, 201]:
        raise Exception(f"Failed to create event: {response.text}")
    
    return response.json()

def parse_meeting_request(user_message: str) -> dict:
    """Parse natural language into meeting details"""
    import re
    
    # Extract title
    title_match = re.search(r'(?:schedule|create meeting|book|set up meeting|arrange meeting)\s+(?:a\s+)?(?:meeting\s+)?(?:for\s+)?(?:called\s+)?["\']?([^"\']+?)["\']?(?:\s+on|\s+at|\s+for|\s+with|\s+tomorrow|\s+today|\s+next|$)', user_message, re.IGNORECASE)
    
    title = title_match.group(1).strip() if title_match else "New Meeting"
    
    # Extract date
    date_match = re.search(r'(?:on|at|for)\s+(tomorrow|today|next\s+\w+|(?:\d{1,2}[/-]\d{1,2}(?:[/-]\d{2,4})?)|(?:\w+\s+\d{1,2}))', user_message, re.IGNORECASE)
    
    # Extract time
    time_match = re.search(r'(?:at\s+)?(\d{1,2}(?::\d{2})?\s*(?:am|pm))', user_message, re.IGNORECASE)
    
    # Extract duration
    duration_match = re.search(r'(?:for\s+)?(\d+)\s*(?:hour|hr|minute|min)', user_message, re.IGNORECASE)
    duration_minutes = 60
    if duration_match:
        num = int(duration_match.group(1))
        if 'min' in user_message.lower():
            duration_minutes = num
        else:
            duration_minutes = num * 60
    
    # Extract attendees
    attendee_match = re.search(r'(?:with|invite)\s+([a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}(?:\s*,\s*[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,})*)', user_message, re.IGNORECASE)
    
    attendees = []
    if attendee_match:
        emails = re.findall(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}', attendee_match.group(1))
        attendees = [{"emailAddress": {"address": email}, "type": "required"} for email in emails]
    
    return {
        'title': title,
        'date_str': date_match.group(1) if date_match else None,
        'time_str': time_match.group(1) if time_match else None,
        'duration': duration_minutes,
        'attendees': attendees
    }

def build_event_payload(parsed_data: dict) -> dict:
    """Convert parsed data to Microsoft Graph API format"""
    
    now = datetime.now()
    
    # Handle date
    if parsed_data['date_str']:
        date_str = parsed_data['date_str'].lower()
        
        if date_str == 'today':
            start_date = now
        elif date_str == 'tomorrow':
            start_date = now + timedelta(days=1)
        elif 'next monday' in date_str:
            days_ahead = (0 - now.weekday() + 7) % 7 or 7
            start_date = now + timedelta(days=days_ahead)
        elif 'next tuesday' in date_str:
            days_ahead = (1 - now.weekday() + 7) % 7 or 7
            start_date = now + timedelta(days=days_ahead)
        elif 'next wednesday' in date_str:
            days_ahead = (2 - now.weekday() + 7) % 7 or 7
            start_date = now + timedelta(days=days_ahead)
        elif 'next thursday' in date_str:
            days_ahead = (3 - now.weekday() + 7) % 7 or 7
            start_date = now + timedelta(days=days_ahead)
        elif 'next friday' in date_str:
            days_ahead = (4 - now.weekday() + 7) % 7 or 7
            start_date = now + timedelta(days=days_ahead)
        else:
            try:
                start_date = date_parser.parse(parsed_data['date_str'])
            except:
                start_date = now + timedelta(days=1)
    else:
        start_date = now + timedelta(days=1)
    
    # Handle time
    if parsed_data['time_str']:
        try:
            time_obj = date_parser.parse(parsed_data['time_str'])
            start_date = start_date.replace(hour=time_obj.hour, minute=time_obj.minute, second=0, microsecond=0)
        except:
            start_date = start_date.replace(hour=10, minute=0, second=0, microsecond=0)
    else:
        start_date = start_date.replace(hour=10, minute=0, second=0, microsecond=0)
    
    # Calculate end time
    end_date = start_date + timedelta(minutes=parsed_data['duration'])
    
    # Format for API
    event_payload = {
        "subject": parsed_data['title'],
        "start": {
            "dateTime": start_date.isoformat(),
            "timeZone": "UTC"
        },
        "end": {
            "dateTime": end_date.isoformat(),
            "timeZone": "UTC"
        },
        "attendees": parsed_data['attendees']
    }
    
    return event_payload
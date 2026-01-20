from dotenv import load_dotenv
load_dotenv()

import msal
import os

CLIENT_ID = os.getenv('MS_CLIENT_ID')
CLIENT_SECRET = os.getenv('MS_CLIENT_SECRET')
TENANT_ID = os.getenv('MS_TENANT_ID', 'common')

PUBLIC_URL = os.getenv('PUBLIC_URL', 'http://localhost:8000')
REDIRECT_URI = f'{PUBLIC_URL}/auth/callback'

AUTHORITY = f"https://login.microsoftonline.com/{TENANT_ID}"
SCOPES = ["Calendars.ReadWrite", "User.Read"]  # Changed to ReadWrite

print(f"🔧 REDIRECT_URI: {REDIRECT_URI}")

def get_msal_app():
    return msal.ConfidentialClientApplication(
        CLIENT_ID,
        authority=AUTHORITY,
        client_credential=CLIENT_SECRET
    )

def get_auth_url(state_value: str = '12345'):  # Added parameter
    import urllib.parse
    
    params = {
        'client_id': CLIENT_ID,
        'response_type': 'code',
        'redirect_uri': REDIRECT_URI,
        'response_mode': 'query',
        'scope': ' '.join(SCOPES),
        'state': state_value,  # Use passed state
        'prompt': 'consent'
    }
    
    auth_url = f"{AUTHORITY}/oauth2/v2.0/authorize?" + urllib.parse.urlencode(params)
    return auth_url

def get_token_from_code(code: str):
    app = get_msal_app()
    result = app.acquire_token_by_authorization_code(
        code,
        scopes=SCOPES,
        redirect_uri=REDIRECT_URI
    )
    
    if "error" in result:
        raise Exception(f"Auth error: {result.get('error_description')}")
    
    return result
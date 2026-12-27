"""Local desktop OAuth authorization. Run from HomePrint repository."""
import json
import os
from pathlib import Path
from .google_calendar import SCOPES, GoogleCalendar, private_write

def main():
    calendar=GoogleCalendar(Path(os.environ.get('HOMEPRINT_DATA','data')))
    if not calendar.credentials.exists():
        raise SystemExit('Place your Google Desktop OAuth client JSON at '+str(calendar.credentials))
    try:
        from google_auth_oauthlib.flow import InstalledAppFlow
    except ImportError:raise SystemExit('Install dependencies: python -m pip install -r requirements-calendar.txt')
    try:
        data=json.loads(calendar.credentials.read_text(encoding='utf-8'))
        if 'installed' not in data:raise ValueError('Use Desktop app OAuth credentials, not a web client.')
        flow=InstalledAppFlow.from_client_config(data,SCOPES,autogenerate_code_verifier=True)
        creds=flow.run_local_server(host='127.0.0.1',port=0,open_browser=True,prompt='consent',access_type='offline')
        if not creds.refresh_token:raise ValueError('Google did not issue a refresh token. Authorize again.')
        if set(creds.granted_scopes or creds.scopes or [])!=set(SCOPES):raise ValueError('Google did not grant exactly the requested read-only scope.')
        private_write(calendar.token,json.loads(creds.to_json()))
    except KeyboardInterrupt:raise SystemExit('Authorization canceled; previous token unchanged.')
    except Exception as e:
        # OAuth errors may contain sensitive URLs or tokens; do not print them.
        if isinstance(e,ValueError) and str(e) in ('Use Desktop app OAuth credentials, not a web client.','Google did not issue a refresh token. Authorize again.','Google did not grant exactly the requested read-only scope.'):raise SystemExit(str(e))
        raise SystemExit('Google authorization failed. Check the desktop client, test-user access and browser consent; previous token unchanged.')
    print('Google Calendar read-only authorization saved. Open HomePrint > Calendars > Refresh calendar list.')

if __name__=='__main__':main()

# HomePrint Google Calendar setup (v0.3.0)

One Google account is sufficient if it can see the team calendar and each person's
calendar with event details. Share other calendars with that account as needed.
HomePrint requests calendar.readonly; it never creates or edits Google events.

1. Visit https://console.cloud.google.com/ and create or select a Google Cloud project.
2. Enable Google Calendar API under APIs & Services > Library.
3. Open Google Auth platform. Configure Branding, Audience and Data Access.
   Personal Google accounts generally use External. If the application is in
   Testing, add the Google account you will authorize as a test user.
4. In Clients, create an OAuth client ID of type Desktop app. Download its JSON.
   Do not use an API key, service account or Web application client.
5. From the HomePrint directory in Git Bash:

       mkdir -p data/google-calendar
       python -m pip install -r requirements-calendar.txt

   Save the downloaded Desktop client JSON as:
       data/google-calendar/credentials.json
   If HOMEPRINT_DATA is set, use that data directory instead.

6. Run:

       python -m homeprint.calendar_auth

   A browser opens for Google sign-in and consent. Choose the account that has
   access to the family's calendars. The callback uses a temporary localhost
   port. Accept only if the displayed app/project and read-only access are yours.
   The command saves data/google-calendar/token.json on success.

7. Start HomePrint if it isn't started. Open Calendars > Refresh calendar list.
   Assign the team calendar to Everyone, or the appropriate group. Assign each
   personal calendar to its recipient. Leave unrelated calendars unchecked.
   Confirm the IANA household time zone (default America/New_York).
   Choose Live Google Calendar and Save mappings.
8. Fetch next 7 days to verify that event titles, times and recipients are correct.
   Then open Today and preview a date with a known event. Existing calendar-title
   conditions will match real events; fixed weekday rules still run on weekdays
   even if a calendar event is canceled. Change those rules to calendar conditions
   when the event itself should determine whether the rule runs.

Development notes:
- Google external OAuth apps in Testing generally issue refresh tokens that expire
  after seven days for Calendar scopes. Re-run calendar_auth if required. Review
  Google's publishing/verification requirements before using this unattended.
- HomePrint still binds only to localhost. Live Today requests refresh every time;
  rule previews can reuse a complete in-memory fetch up to 60 seconds old.
  No stale or partial result is used after a fetch failure. Explicitly switch to
  Test data if you need to work offline; test mode does not use Google.
- Recurring instances are expanded by Google, canceled and self-declined events
  are skipped, and identical shared-calendar invitations are combined by UID and
  occurrence time. Timed events belong to the local day they start; all-day events
  cover all their stated dates up to the exclusive end. Readable calendar
  permissions are required; private/redacted titles cannot be matched reliably.
- Every enabled recipient needs at least one calendar mapping in live mode, to
  avoid assuming someone has no events when no calendar was fetched.
- Tokens, client credentials, calendar mappings/list and refresh status are
  separate from config.json and AI exports. Do not upload the private directory
  or commit it to Git. The data directory is already ignored by Git by default.
  For the eventual Pi move, securely transfer these private files or reauthorize;
  the current release does not change Pi-hole or expose HomePrint on a LAN.
- To reauthorize, run python -m homeprint.calendar_auth again. To disconnect,
  switch HomePrint to Test data, remove token.json locally, and revoke HomePrint
  access from your Google Account's third-party connections if desired.

Official references:
https://developers.google.com/workspace/calendar/api/quickstart/python
https://developers.google.com/workspace/calendar/api/v3/reference/events/list
https://developers.google.com/identity/protocols/oauth2

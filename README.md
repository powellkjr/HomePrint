# HomePrint 0.1 starter
Python 3.10+, no third-party dependencies. Run from this directory:

    python3 -m homeprint

Open http://127.0.0.1:8088. On a Pi, use an SSH tunnel from your computer: `ssh -L 8088:127.0.0.1:8088 user@pi-address`. This prototype has no authentication or CSRF protection; do not expose it to the LAN or internet yet. It does not change Pi-hole settings.

Generate a Thursday preview using 2026-12-31 and paste examples/events.json into the calendar fixture field. Edit the rules JSON on the home page; changes persist in data/config.json. Paste examples/mission.json into Quick Import. Import is preview-only and does not persist or print. Back up data/config.json manually.

Run tests: `python3 -m unittest discover -s tests -v`.

## Implemented
Basic recipient groups, weekday/date/range/calendar title conditions, all/any/not, linked rules, runtime cycle detection, checkboxes, event-relative deadlines, equipment deduplication, browser previews, JSON configuration persistence and one-time mission paste preview.

## Next work
1. Strict versioned schemas and complete configuration validation (including static cycle detection, unknown IDs, duplicate IDs, condition semantics, event occurrence identity, time zones and midnight offsets). Replace prototype assertions with explicit validation. Add diagnostics for skipped rules and provenance. Calendar fixtures must be prefiltered to the selected date and use unique IDs and local ISO timestamps. Absence conditions are only safe with a successful calendar fetch.
2. Google Calendar read-only OAuth, map team and individual calendars to recipients, recurrence exceptions, cancellations, local cache and stale-data warnings. Keep credentials outside exported context. No live calendar connection yet.
3. Add authenticated LAN web UI with rule editor, temporary overrides, date previews, file upload, import diff/confirmation and context export. Use CSRF protection and safe request limits.
4. SQLite persistent generation history, scheduler, idempotent jobs, virtual PNG renderer at configurable 512/576 pixels, full-cut logging. No physical printer required. Browser preview is not a calibrated raster output.
5. Install as unprivileged systemd service on existing Pi-hole Raspberry Pi, verify free memory/storage and port availability, rotate logs and back up data. Do not change DNS/DHCP.
6. Physical ESC/POS TCP/USB drivers, verify full cut and status, distinguish sent from confirmed, never automatically retry ambiguous sends. Home Assistant later.

## Design baseline
General-purpose LAN print service, 80 mm phenol-free paper, full automatic cut, dynamic missions from rules and Google Calendar. Schedule generation rather than fixed lists. Separate content engine from renderer and printer. Rules can emit tasks, events, equipment, deadlines or background triggers. One mission per recipient, shared rules through groups. AI import supports one-time missions first; permanent rules, overrides, briefings and bundles later with explicit confirmation. No direct cloud access to Pi. No rewards or completion tracking required.

## v0.2.6: Import packages and physical tickets
This section supersedes the starter's older import limitations. Quick Import accepts pasted JSON or a local JSON file. Download current configuration and the AI instructions from Quick Import. Packages use explicit stable IDs, show add/update/unchanged diffs, and require confirmation before persistence. Updates replace whole records; omissions do not delete. The old one-time mission format remains preview/PDF only. See examples/package.json for a package using the starter's recipient IDs; use your actual exported IDs instead. Export contains household configuration but not credentials; share it only as appropriate.

Tickets is a separate backlog. Create or edit a task with title, estimated minutes, optional recipient and details. Print opens an 80mm PDF preview. Download, print at 100%, then explicitly confirm physical printing to remove it from active configuration. Canceled prints remain in the backlog. There is no ticket history/status; normal configuration backups may still contain removed tickets. PDF printing requires ReportLab (python -m pip install reportlab).

Mission receipts show weekday/date and equipment in their own section. Reusable items can have per-rule checkbox/deadline settings. Legacy manually entered equipment is retained, and matching packing lines are combined if a single matching library item is also present. No existing config is rewritten by the updater.

Upcoming MVP: read-only Google Calendar, Skylight initial pull (sync later), automatic mission scheduling and printer queue, authenticated LAN/Pi deployment. Home Assistant later. Calendar and physical printer are not connected yet.

## v0.3.0: Google Calendar (read-only)
See docs/google-calendar-setup.md or Calendars > Google setup instructions.
Install optional dependencies with `python -m pip install -r requirements-calendar.txt`.
Authorize locally using `python -m homeprint.calendar_auth`, then refresh and map
calendars in the web interface. Test fixtures remain available. Live generation
requires complete mapped-calendar retrieval. No authentication secrets are exported.
Google OAuth and Pi deployment require local setup; no automatic calendar writes.

## v0.3.1: event timing and chronological missions

Calendar events now use the matched start and end, with duration calculated from
the actual elapsed time. Old leading time labels are removed from generated
event descriptions, not from saved configuration. Untimed tasks keep their
configured order; timed actions are sorted by their earliest start, readiness
or departure time; equipment stays last. Preview and PDF use AM/PM.

In **Rules > Edit > Outputs**, select Event. Choose the timing source (automatic,
calendar, fixed or untimed). For a fixed event enter start and optionally end or
duration. Choose whether to print end and duration. Travel time is optional.
Leave by can be fixed, calculated from event start minus travel minutes, or
omitted. Ready by and Start by still support fixed times and relative offsets.
For children attending staggered classes but traveling together, set the same
fixed Leave by and Ready by on both rules. No shared-departure calculation is
performed. All-day events do not acquire invented times.

Windows: install the calendar requirements (including tzdata) with the exact
Python used to start HomePrint. The updater checks dependencies before modifying
source. Existing data, calendar mappings and credentials are not rewritten.

## v0.3.2: calendar-first missions and icons

Existing mapped Google calendars automatically list events on Morning Mission
(or the first defined mission if Morning is absent), including all-day events.
In Calendars choose one or more default missions for each calendar; select
none for rules-only behavior. Calendar settings are local and not exported
with household rules. Duplicate shared invitations are merged, retaining
per-recipient calendar preferences. Rules continue to run on rules-only
calendars. Matching event outputs enhance the existing calendar occurrence,
including title, fixed/relative deadlines, departure, duration and icons.
Manual event outputs remain standalone; use calendar timing for enhancements.
In a calendar-conditioned rule, select Hide in assigned missions or Move
to assigned missions to change the event's printed placement. Hide does not
remove equipment or other task outputs. Multiple move rules combine their
mission assignments; hide wins in the affected mission. Google remains read-only.

Icons: the Icons page includes original black-and-white pictograms as SVGs
and supports uploading PNGs or simple SVGs (paths, shapes, groups; no external
resources, scripts, styles, gradients or filters). Uploads are converted to
128x128 monochrome PNG and stored inside the household JSON configuration.
Choose up to three icons per output, equipment item, rule equipment option,
ticket or calendar. Calendar default icons apply unless overridden by a rule.
Known routine names receive suggested pictures when no icons are assigned.
Icon width is 8 mm for preview and PDF. Recipient-specific layouts are planned
for a later release. The PDF still uses Letter paper with 80 mm receipts.

The installer uses a temporary Python file, rather than passing the script
to Python via stdin. Pillow is required. All new settings are optional, and
existing private configuration and OAuth files are not rewritten by installation.

## v0.3.3: Recipient mission layouts
Open Recipients to adjust icon size, text size, checkbox size, row spacing,
icon position and visibility options. The sample updates before saving.
Picture-first mode hides routine labels only when an icon is available;
calendar events and timed instructions retain text. Atomic tickets retain
standard formatting. Existing recipients use the v0.3.2 default sizes.

## v0.3.5: Locations and ticket sprints
- Preview uses the configured calendar, compact date navigation, recipient/mission selectors, and one PDF button. Test fixtures remain available to automated tests; if no live calendar is configured, only routines are previewed.
- Locations supports rooms, areas, external addresses, calendar aliases, parents and icons. External calendar matches use the longest normalized matching name/address/alias; ties are not guessed. Rules can match calendar title, raw calendar location, or a saved location.
- Tickets can use saved locations. Select Add to sprint for each ticket, inspect the preview at the bottom (including optional actual packed Letter sheets), then Print Sprint. The server generates one PDF first, saves it under data/sprints, and closes the selected tickets only after successful generation. Closed tickets remain available to reopen/reprint; closed means issued, not completed. This is not a print queue. Print at actual size.
- Locations are included in JSON import/export; AI prompts describe location IDs and the existing 15-minute duration estimate convention.

### v0.3.7.1 controls
Source homeprint-control.sh from the repository root. `homeprint version` reports the working version. `homeprint upgrade check [package]` validates supported Python update packages without writing. `homeprint upgrade [package]` applies an update, preserving whether the server was running. With no path, the latest versioned update in Downloads is selected. `homeprint export` archives committed HEAD to Downloads, replacing the same version archive; commit changes first. Ticket filters apply to open tickets and Bulk adds the matching tickets to the existing sprint selection.

## v0.3.8: Raspberry Pi installation

First-install deployment for Debian ARM64, including the existing Pi-hole host.
HomePrint stays bound to localhost, with SSH tunnel access. The Pi installation
uses a root-owned app and virtual environment under /opt/homeprint, a dedicated
unprivileged homeprint account, and private persistent state at /var/lib/homeprint.
No household data, calendar tokens, Pi-hole settings or DNS changes are included.

From the Windows Git Bash development repository, install the v0.3.8 update,
run `homeprint export` to test, commit, push and create the release archive, then
`homeprint deploy`. The default SSH target is piholeuser@192.168.1.200; override it
with `HOMEPRINT_PI_HOST` or `homeprint deploy [archive] --host user@host`.
The deployment performs an initial installation only, not a remote software
update. It uses the versioned source archive, checks its SHA-256 manifest, and
runs the tests on the Pi before enabling the systemd service. You will be asked
for the Pi sudo password. If the venv bootstrap is missing, install python3-venv
on the Pi and try again. Dependencies install into the dedicated virtualenv.

Open a separate Windows terminal and run:
`ssh -N -L 18088:127.0.0.1:8088 piholeuser@192.168.1.200`
then browse http://127.0.0.1:18088. Port 18088 is on Windows, so you can keep
the local development server on 8088. Leave the SSH tunnel running.

On the Pi, use `homeprint status`, `homeprint version`, `homeprint logs`,
`homeprint check`, `homeprint restart`, `homeprint start` and `homeprint stop`.
`homeprint uninstall` stops and removes the managed application and service,
but preserves /var/lib/homeprint and the service account. Do not use it as a
routine update method until the production update workflow is ready.

This release does not migrate the development data, add authentication or
enable LAN access. It does not install a physical printer driver.

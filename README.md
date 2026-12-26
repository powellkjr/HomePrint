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

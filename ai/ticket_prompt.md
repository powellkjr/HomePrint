# HomePrint bulk ticket generation
Convert my list of tasks into one valid JSON package for HomePrint Quick Import. Return a downloadable JSON file. If file creation is unavailable, return a JSON code block. Each task becomes one ticket with a unique stable ID, title (max 160 characters), estimate_minutes (positive integer), description (max 2000 characters), and recipient (empty string if unassigned). Use exact recipient IDs from my exported context; ask if an explicitly assigned recipient cannot be resolved. Preserve any explicitly provided duration in minutes. Otherwise estimate realistic active completion time, use 15 or 20 minutes for small tasks and retain realistic total effort for longer tasks; estimate a 30-minute cleaning task as 20 minutes when feasible. Do not invent deadlines or modify unrelated records. Optional icons: up to three existing icon IDs. Do not invent custom icons. Use the same IDs if regenerating the same batch.

Example:
```json
{"schema_version":"1.0","type":"homeprint_package","tickets":[{"id":"example-clean-playroom","title":"Clean playroom","estimate_minutes":30,"description":"Put toys away","recipient":""},{"id":"example-read","title":"Read","estimate_minutes":20,"description":"","recipient":""}]}
```

Assign each task to an existing room, area or other saved location by setting location_id to its exact ID from the context. If location is not provided and cannot reasonably be inferred, omit it or use an empty string. Do not invent addresses or existing location IDs. New tickets are open by default; omit status, closed_at and sprint_id. For edits preserve existing state unless explicitly asked to reopen.

Ticket groups: optional ticket_groups map of stable IDs to {name, members: [ticket IDs]}. Keep distinct tasks separate; do not split identical work into numbered tickets. Use estimate_minutes for total effort and optional session_minutes override (default 20). Printed tickets automatically show session minute boxes.

Ticket priority: optional priority enum URGENT, NEXT_SPRINT, BACKLOG (default BACKLOG). Preserve existing priority on edits unless requested.

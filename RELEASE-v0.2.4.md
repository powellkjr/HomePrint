# HomePrint v0.2.4
Combined v0.2.3 (linked rules and equipment) and v0.2.4 (overrides and diagnostics).

- Equipment: create named items and kits. Assign either in the rule editor. Repeated library item IDs merge on each receipt; existing free-text outputs remain supported.
- Linked rules: Automatic or linked means a rule is evaluated normally and may also be triggered by another. Linked only means a parent must run. Parent event context is inherited, but the linked rule still needs to match its own recipient, mission, enabled state, and conditions. Cycles are rejected.
- Overrides: skip a specific rule or all regular rules, or add a temporary task. Date ranges are inclusive; no end date means one day. Empty recipient or mission selection means all. Extra tasks are independent of rule skips. Overrides expire without altering the underlying rules; expired records can be cleared.
- Diagnostics: per-person and per-mission match status, reasons, parent rules, warnings, active overrides, and output source names. Draft preview highlights the edited rule and linked output when source provenance is available; PDFs do not include diagnostic highlights.
- Calendar events are still test fixtures. No Google or Skylight connection yet. If a timed output has no timed event, it is skipped with a diagnostic warning.
- No new dependencies. ReportLab from the preceding release remains optional for PDF printing. This update is for v0.2.2.3 and preserves the configuration. The server stays localhost-only.

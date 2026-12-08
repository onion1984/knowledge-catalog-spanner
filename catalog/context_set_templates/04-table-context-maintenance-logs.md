# Table Context: `MaintenanceLogs` (Full-Text Search Index)

> **Knowledge Studio Entry Type:** Table Context
> **Reference Link (`reference`):** `@spanner` `MaintenanceLogs` entry (`asia-southeast1`)

## Full-Text Search Contract
- **Hidden Token Column:** `log_notes_tokens` (`TOKENLIST AS (TOKENIZE_FULLTEXT(log_notes)) HIDDEN`)
- **Search Index:** `MaintenanceLogsSearchIdx ON MaintenanceLogs(log_notes_tokens) PARTITION BY plant_id`
- **Mandatory Query Rule:** ALWAYS use `SEARCH(m.log_notes_tokens, '<keywords>')` (and optionally `SCORE(m.log_notes_tokens, '<keywords>')`) to hit `MaintenanceLogsSearchIdx`. **NEVER** use `LOWER(log_notes) LIKE '%...%'`, which causes a full-table scan and misses stemmed matches (e.g., *"bearing chatter"* vs. *"bearings chattering"*).

## Golden Query (Paste into Knowledge Studio `queries` Aspect — `GOOGLE_SQL`)

### Golden Query: Tokenized Search for Spindle Bearing Chatter or Thermal Shutdown on CNC Lines
```sql
SELECT
  m.log_id,
  m.plant_id,
  m.line_id,
  m.machine_id,
  m.logged_at,
  m.severity,
  m.log_notes
FROM MaintenanceLogs AS m
JOIN ProductionLines AS pl
  ON m.plant_id = pl.plant_id AND m.line_id = pl.line_id
WHERE pl.line_type = 'CNC_MILLING'
  AND (
    SEARCH(m.log_notes_tokens, 'spindle bearing chatter')
    OR SEARCH(m.log_notes_tokens, 'thermal shutdown')
  )
ORDER BY m.logged_at DESC
LIMIT 10;
```

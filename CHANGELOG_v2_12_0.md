# Indeklima 2.12.0 - 2026-11-29

**Type:** Feature release — House Voice verdicts

## Added
- Room Mold Risk sensors expose `hv_status` and `hv_text`. `high` gives `warn`, `critical` gives `alarm`.
- Room Air Quality sensors expose `hv_status` and `hv_text`. `poor` gives `warn`, `unhealthy` gives `alarm`.
- Hub Air Quality sensor exposes `hv_status` and `hv_text` for the whole house: the worst room verdict, or the PM average if that is worse. The text counts the rooms that need attention.
- `hv_status` is `ok` and `hv_text` is empty when nothing needs attention.

## Upgrade notes
- No action needed. Existing sensor states and attributes are unchanged; the `hv_*` attributes are added.
- Temperature, humidity and CO₂ get no verdict attributes. House Voice reads them itself.

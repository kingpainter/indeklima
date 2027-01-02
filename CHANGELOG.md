# Indeklima - Version History

## Current Version: 4.5.15

### [4.5.15] - 2027-01-02
### Changed
- The House Voice memory snapshot before a push is a shallow copy of the three fields that are restored, not a deep copy of the whole memory.
- The list of room sensor groups is `ROOM_SENSOR_CONF_KEYS` in `const.py`. Diagnostics and system health used their own copies.

### [4.5.14] - 2027-01-02
### Changed
- `house_voice_verdicts._room_verdict` is computed once per room per coordinator update. The cache `hv_once` moved from `sensor.py` to `house_voice_verdicts.py`, so the panel, the sensors, the speech sentences and the House Voice briefings share one result. Before, each of them recomputed it.
- `diagnostics` reads the option defaults from `DEFAULT_*` in `const.py` instead of hard-coded numbers. The output keys are unchanged.

### [4.5.13] - 2027-01-02
### Changed
- The speaker matching that was repeated in `options_flow._speaker_needed`, `house_voice._room_speaker` and `house_voice._room_ambiguous` is one helper, `_in_area`. `speakers_in_area` is the public version for the options flow.
- `diagnostics._is_available` is `_current_value(state) is not None`. It is no longer a second copy of the same check.

### [4.5.12] - 2027-01-02
### Changed
- `schemas.py`: four identical if/else blocks for the dehumidifier, LED, button and PM filter entity fields are now one helper, `_optional_entity`. The schema is the same.
- `diagnostics._get_coordinator` takes only the entry. `hass` was unused.
- `house_voice.decide_items` is removed from production code. It was only called from tests. The tests now use a test-local helper that calls `decide_briefing`, so their coverage is the same.
- `house_voice_hello.HouseVoiceHello._sensor_valid` is removed. It was only called from its own test, which is removed too.

### [4.5.11] - 2027-01-02
### Changed
- Removed the unused `WARN_PLAIN` icon constant from `indeklima-icons.js`. It was a warning emoji.
- Ventilation reasons are now codes (`windows_open`, `high_humidity`, `high_co2`, `high_voc`, `ok`, `cold_outside`, `humid_outside`) in `calculations.py`. The panel and cards translate them through `frontend.vent_reason_*` in strings.json, en.json and da.json. Before, the reasons were Danish/English text from the backend.

### [4.5.10] - 2027-01-02
### Changed
- The WebSocket room payload no longer has `last_notified`. Nothing set it, and the panel and cards did not read it.

### [4.5.9] - 2027-01-02
### Changed
- The panel and the Lovelace cards show Material Design Icons (`ha-icon`) instead of emoji. The icons are defined in one place, `frontend/indeklima-icons.js`.
- The options menu labels have no emoji. Home Assistant shows the text without an icon.
- Trend arrows and other plain symbols are still text.

### [4.5.8] - 2027-01-02
### Changed
- The window steps of the config flow and the options flow no longer look up the window entities in the entity registry. The result was not used.

### [4.5.7] - 2027-01-01
### Fixed
- Saving the options reloads the entry through Home Assistant. Before, the daily summary and the update listener were registered again on every save.
- House Voice briefings read the end of quiet hours in local time. It was read as UTC, so briefings waited 1 hour too long in winter and 2 hours too long in summer.
- Quiet hours work for daytime windows (for example 09 to 17). Before, a daytime window was quiet all day. Equal start and end now means no quiet hours.
- The dehumidifier state keeps the LED alarm state when the dehumidifier starts or stops. The red LED blink no longer runs on after the alarm.
- Adding a room whose ID is already used by another room shows an error. Before, both rooms shared device and entity IDs.
- The panel logs the cards and logo static paths correctly, and the cards warning only appears when the cards file is missing.
- The WebSocket log lists the 3 commands it registers.
- The Danish translation has the critical state for the mold risk sensor.
### Changed
- The options flow reads the House Voice state entity from its constant.
- The PM filter auto-control has no dead branch. The comment is corrected.

### [4.5.6] - 2027-01-01
### Changed
- Removed the blueprint and the python script for `last_notified`. They have not worked since 2.9.9.
- Moved `CHANGELOG_v2_19_0.md` to `docs/UPGRADE_HISTORY/` and added it to the index.
- Removed `DOCUMENTATION_IMPROVEMENTS.md` and `MIGRATION_SUMMARY.md`, which were work logs from 2.3.x.
- `TROUBLESHOOTING.md`: the daily summary section replaces the blueprint section.
### Fixed
- Version references in `HA_COMPLIANCE.md`, `TROUBLESHOOTING.md`, `quality_scale.yaml` and the panel file match the release.
- `CONTRIBUTING.md` lists the Home Assistant and Python versions that CI uses.

### [4.5.5] - 2027-01-01
### Fixed
- The hub and tablet cards show 0 open windows instead of "undefined" when the count is missing.
### Added
- An accepted House Voice hello stores the timestamp and rules from the answer (contract 8.3).
- Removing the integration tells House Voice with `unregister_integration` (contract 3.2). A failure does not block the removal.

### [4.5.4] - 2027-01-01
### Changed
- Added an index of the older release notes in `docs/UPGRADE_HISTORY/README.md`. The files themselves are unchanged.

### [4.5.3] - 2027-01-01
### Changed
- The card picker names for the four Indeklima cards are all in English. The two Danish names are now "Indeklima - Home overview (mobile)" and "Indeklima - Home overview (tablet/landscape)".

### [4.5.2] - 2027-01-01
### Fixed
- The House Voice push, test briefing and hello calls now catch only Home Assistant service errors and schema errors, not every exception. Other errors are no longer hidden in these three calls.
- Tests for these calls raise `HomeAssistantError` instead of `RuntimeError`.

### [4.5.1] - 2027-01-01
### Fixed
- Test for the `causes` attribute now patches the function that `sensor.py` actually uses.
- Type annotation for the room lookup in the room status sensor (mypy strict).

### [4.5.0] - 2027-01-01

**Type:** Minor — causes for the AI assistant.

- **Causes attribute:** Each room status text sensor has a `causes` attribute with the cause phrases behind its status, worst first. It only reports what the status already says. The sentence and the status do not change. The house sensor has no attribute.
- **Assistant scope:** The room status text sensors are the only sensors the AI assistant should be allowed to read. Expose them to the assistant in Home Assistant, and nothing that can control a device.

### [4.4.1] - 2027-01-01

**Type:** Patch — daily summary on/off, and CI fixes for 4.4.0.

- **Daily summary on/off:** Options menu "Daily summary notification" switches the 20:00 notification off. It is on by default. The house status switch is not affected.
- **CI:** The AI entity lookup has a type annotation that mypy accepts. The setup test expects both unload callbacks (update listener and daily summary).

### [4.4.0] - 2026-12-30

**Type:** Minor — Daily summary notification at 20:00.

- **Summary:** One line per room, worst room first, shown as a Home Assistant notification `Indeklima i dag`. The notification is replaced each day.
- **Content:** The same status sentences as the status sensors.
- **AI:** If AI for speech is chosen, the AI polishes each line with the same rules.
- **On/off:** The daily summary runs every day at 20:00. It can be switched off in options (menu "Daily summary notification"). It is on by default.
- **House status switch:** A switch on the hub sends the room lines to House Voice when turned on, then goes back off. It is meant for Alexa routines, which can turn on an exposed switch. The switch is unavailable until House Voice accepts the connection.
- **Quiet hours:** The switch ignores Indeklima's cooldown and quiet hours. House Voice still applies its own quiet hours.

### [4.3.2] - 2026-12-30

**Type:** Minor — Optional AI for House Voice speech, off by default. Indeklima works exactly as before without it.

- **Options:** New menu item `AI for speech (optional)`, with its own step. Pick an `ai_task` entity, for example Claude AI Task. Leave it empty to turn AI off. The chosen service receives the text of each spoken message.
- **AI rewrite:** The AI only rewrites the wording of spoken House Voice messages. Statuses, speakers, alarms and timing do not change.
- **Safety:** A rewrite is used only if it follows the House Voice text rules and keeps every number of the original. On error, timeout or a rejected rewrite, the original text is used.
- **Time budget:** All texts of one briefing or test share 20 seconds. Texts that are not done in time keep their original wording.
- **Test briefing:** Uses the same polish when a service is chosen.
- **Status:** Hub sensor `AI for speech` shows `off`, `unavailable` if the chosen entity is missing from Home Assistant, or the chosen entity.
- **Translations:** Danish names and states for all Indeklima entities.
- **No reload needed:** The `AI for speech` sensor updates when the chosen AI entity appears, changes or disappears, so it no longer shows `unavailable` after Home Assistant starts before the AI integration.
- **Off means off:** With no service chosen, no AI is called and output is unchanged.

### [4.2.4] - 2026-12-30

**Type:** Patch — The panel's CSS moves to its own file.

- **Panel:** The style sheet is in `frontend/indeklima-panel-styles.js`, served on its own path and imported by `indeklima-panel.js`. The panel's behaviour and appearance do not change.

### [4.2.3] - 2026-12-30

**Type:** Patch — The room detail card gets its room data from the shared room request.

- **Cards:** `indeklima-room-detail-card` takes part in the shared `get_rooms_data` poll, like the room card. It still fetches climate data once per poll.

### [4.2.2] - 2026-12-30

**Type:** Patch — Repair of the 4.2.1 release.

- **Repair:** 4.2.1 failed the CI. `tests/test_house_voice_test_briefing.py` still imported `HV_TEST_TEXTS`, which was removed. The test now uses the texts from `translations/`.

### [4.2.1] - 2026-12-30

**Type:** Patch — The House Voice test briefing text is in the translation files.

- **Translations:** the test briefing text is `house_voice.test_briefing` in `translations/da.json`, `translations/en.json` and `strings.json`. The Danish sentence is no longer in `house_voice.py`. English is used if the text is missing.
- **Tests:** `tests/test_button.py` checks the Danish and English texts.
- **Logo:** `logo.png` is compressed without loss of quality.

### [4.2.0] - 2026-12-30

**Type:** Minor — One request per poll for all room cards, via a new WebSocket command.

- **WebSocket:** new command `indeklima/get_rooms_data` takes `room_names` and returns each room on its own: `{"ok": true, "data": ...}` or `{"ok": false, "code": ..., "message": ...}`. One unknown room does not hide the others.
- **Cards:** the 30-second poll sends one `get_rooms_data` request for all room cards on the page, instead of one request per card. The first load of each card is unchanged.
- **Tests:** `tests/test_websocket.py` covers the new command, and `tests/test_button_websocket_gaps.py` expects three commands to be registered.

### [4.1.1] - 2026-12-30

**Type:** Patch — Frontend: the room card shows a load error, and "room not found" is translated.

- **Room card:** when the room data cannot be loaded, the card shows the error block from the room detail card, instead of "Loading data…" that never ends.
- **Errors:** "room not found" shows the translated text `room_not_found`, added to `strings.json`, `translations/en.json` and `translations/da.json`. Other server messages are shown as sent.

### [4.1.0] - 2026-12-30

**Type:** Minor — Frontend: the cards load on first use and share one polling timer.

- **Cards:** `indeklima-cards.js` is now a small loader. The four cards live in `frontend/cards/` (`room.js`, `hub.js`, `tablet.js`, `detail.js`) and are imported the first time they are shown. Shared code is in `cards/shared.js`.
- **Polling:** all cards use one 30-second timer. It runs only while a card is connected and the page is visible. Identical requests made at the same time share one call, and a card re-renders only when its data has changed.
- **Base class:** connect, disconnect, load and error handling are in one base class, `IndeklimaCardBase`.
- **Translations:** the remaining hardcoded texts in the cards now use translation keys. 26 keys were added to `strings.json`, `translations/en.json` and `translations/da.json`. Raw `${_tr(...)}` text is fixed, and the typo "overvåges" is corrected.
- **Serving:** the card modules are served from `/api/indeklima-frontend/<version>/cards/`.
- **Tests:** `tests/test_frontend_structure.py` checks that the loader and the module imports point at files that exist. `tests/test_panel.py` covers the new static path, and `tests/test_translations.py` scans `frontend/cards/`.

### [4.0.7] - 2026-12-29

**Type:** Patch — Tests: the room list tests follow the pick-room step.

- **Tests:** `test_edit_action_selects_room_index` and `test_delete_action_removes_room_and_saves` now choose the room in the `pick_room` step, as the options flow does since 4.0.2. No change in the integration code.

### [4.0.6] - 2026-12-29

**Type:** Patch — Repair of the 4.0.5 release.

- **Repair:** 4.0.5 failed the CI. `async_get_translations` was not imported in `config_flow.py`, which broke 37 tests and mypy. The import is added, and the return value is typed as `str`.

### [4.0.5] - 2026-12-29

**Type:** Patch — Translations: the text for an empty room list is translated.

- **Config flow:** the text shown when no rooms are added comes from the translations (`config.step.room_menu.no_rooms`). English is used if no translation is loaded.
- **Translations:** `no_rooms` was added to `strings.json`, `translations/en.json` and `translations/da.json` ("Ingen rum tilføjet").
- **Tests:** `tests/test_config_flow.py` checks that the translated text is used.

### [4.0.4] - 2026-12-29

**Type:** Patch — Repair of the 4.0.3 release.

- **Repair:** the `v4.0.3` tag and commit were built from the 4.0.1 files, so the translations and the room list were missing. This release contains the complete 4.0.3 work.
- **Frontend text:** the last Danish literals in the cards and the panel now use translation keys. The dehumidifier labels and messages, the open-windows counter and the room counter are included.
- **Translations:** `on_short`, `consider_short`, `rooms_short`, `open_short`, `monitored_short`, `open_windows_short` and `dehum_msg_ok` were added to `strings.json`, `translations/en.json` and `translations/da.json`. The Danish dehumidifier label is spelled "Overvej".

### [4.0.3] - 2026-12-28

**Type:** Patch — Translations: the text in the Lovelace cards and the panel is translated.

- **Frontend text:** the cards and the panel read their text from the `frontend` section of `strings.json`, `translations/en.json` and `translations/da.json`, through Home Assistant's translations. Danish users see Danish text. English is shown until the translations are loaded.
- **Not translated:** the card names in the card picker (`Indeklima - Room` and its details card) stay English, because the card picker does not use translations.
- **Tests:** `tests/test_translations.py` checks that every translation key used in the frontend exists in `strings.json`.

### [4.0.2] - 2026-12-28

**Type:** Patch — Options flow: the room list is split into fixed choices.

- **Room list:** the room list shows four fixed choices: Add new room, Edit room, Delete room and Back to main menu. Choosing Edit or Delete opens a new step where you pick the room. All four choices are translated (`translations/da.json` for Danish). Room names stay as entered.
- **Behaviour:** deleting still removes the room straight away, without a confirmation. Editing and adding work as before.
- **Tests:** `tests/test_translations.py` checks that the new `room_list_action` key exists.

### [4.0.1] - 2026-12-28

**Type:** Patch — Translations, plus one change in attribute text (see below).

- **Translations:** the labels and descriptions of the configuration and options flows are in `strings.json` and `translations/en.json` (English), and `translations/da.json` (Danish). The hard-coded Danish labels in `config_flow.py` and `options_flow.py` are removed. Missing options-step translations for the window steps are added.
- **Attribute text (behaviour change):** the room issue texts `"Høj fugtighed"`, `"Høj CO2"`, `"Høj VOC"` and `"Vinduer allerede åbne"` are now English: `"High humidity"`, `"High CO2"`, `"High VOC"` and `"Windows already open"`. Automations that compare against the Danish text must be updated.
- **Not yet translated:** the room list in the options flow (`Add new room`, `Delete <room>`, `Back to main menu`) is English in the code and not yet in `da.json`. The placeholder text shown when no rooms are added is also English. The Danish text in the frontend cards and panel is unchanged.
- **Tests:** new `tests/test_translations.py` checks that `en.json` matches `strings.json`, that `da.json` has no keys missing from `strings.json`, that no `{info}` placeholders are left, and that every `translation_key` used in the code exists.

### [4.0.0] - 2026-12-28

**Type:** Major — **breaking change:** entity attribute names are now English. Automations, templates and dashboards that read the old Danish names must be updated.

- **Breaking, attribute names:** `fugtighed` → `humidity`, `fugtighed_sensorer` → `humidity_sensors`, `døre_interne_åbne` → `internal_doors_open`, `luftcirkulation_bonus` → `air_circulation_bonus`, `kritisk_siden` → `critical_since`, `sensorer_brugt` → `sensors_used`, `tilstand` → `mode`, `temperatur` → `temperature`, `temperatur_sensorer` → `temperature_sensors`, `co2_sensorer` → `co2_sensors`, `voc_sensorer` → `voc_sensors`, `formaldehyd` → `formaldehyde`, `formaldehyd_sensorer` → `formaldehyde_sensors`, `lufttryk` → `pressure`, `lufttryk_sensorer` → `pressure_sensors`, `vinduer_udendørs_åbne` → `outdoor_windows_open`. Ventilation: `begrundelse` → `reason`, `ude_temperatur` → `outdoor_temperature`, `ude_fugtighed` → `outdoor_humidity`, `rum` → `rooms`. Open windows: `rum` → `rooms`, `interne_døre_rum` → `internal_door_rooms`, `interne_døre_count` → `internal_door_count`, `interne_døre_åbne` → `internal_doors_open`, `rum_med_åbne_døre` → `rooms_with_open_doors`.
- **Breaking, values:** `"Ingen"` and `"Ingen specifikke"` are now `"none"`.
- No Danish aliases are kept.
- Tests and coverage: total coverage is 98.23 %, above the 95 % Gold threshold. Otherwise no change in behaviour.

- **Coverage:** new test files `tests/test_config_flow_gaps.py`, `tests/test_button_websocket_gaps.py`, `tests/test_repairs_shims.py` and `tests/test_sensor_room_counts.py` cover the remaining branches of `config_flow.py`, `button.py`, `websocket.py`, `repairs.py` and `sensor.py`.
- **Test structure:** `tests/test_coordinator.py` is split by subject. The update cycle and quiet hours are in `test_coordinator_update.py`, dehumidifier control in `test_coordinator_dehumidifier.py`, the LED and critical LED alarm in `test_coordinator_led.py`, and ventilation in `test_coordinator_ventilation.py`. The same 75 tests are kept.
- **Structure (no behaviour change):** `sensor.py` is split into `house_voice_verdicts.py` (status per room and house), `speech.py` (plain-language sentences) and `sensor.py` (entities). `config_flow.py` is split into `options_flow.py` (the options flow) and `schemas.py` (the room form, shared by both flows). `sensor.py` and `config_flow.py` still export every name they had, so existing imports keep working.
- **Coordinator (no behaviour change):** `__init__.py` keeps setup and `IndeklimaDataCoordinator`. The coordinator methods are in layers that each subclass the one below: `base.py`, `readings.py`, `calculations.py`, `control.py` and `update.py`. A layer only calls itself or layers below it. Tests patch each name where it is used now.
- **Errors:** the broad `except` blocks in `panel.py` and `websocket.py` now say why they catch broadly, and log the traceback (`exc_info`). No change in what is caught.
- **Performance:** House Voice verdicts and sentences are computed once per coordinator update and shared by all entities that show them, instead of once per entity. The results are the same.
- **Binary sensor:** `async_setup_entry` for the House Voice connection sensor is tested (`tests/test_binary_sensor.py`).
- **Tests:** `test_button_handler_schedules_button_press` now awaits the LED update that the button press schedules. Before, the coroutine was left un-awaited, which gave a `RuntimeWarning` in the test output.

### [3.0.2] - 2026-12-28

**Type:** Patch — Tests and coverage: the three largest modules are measured again. No change in behaviour.

- **Coverage:** `sensor.py`, `config_flow.py` and `panel.py` are no longer left out of the coverage measurement (`.coveragerc`). Before, they were left out, so their coverage was not counted.
- **Tests:** the fake `hass.async_create_task` in the test fixture now closes the coroutine it receives. Before, some tests left coroutines un-awaited, which gave `RuntimeWarning` in the test output.

### [3.0.1] - 2026-12-28

**Type:** Patch — Cleanup: version numbers, documentation layout and CI comment. No change in behaviour.

- **Version numbers:** all docstrings and version markers now say 3.0.1. Before, several docstrings still said 2.19.1 or 2.22.0.
- **Documentation:** the per-version changelogs `UPGRADE_HISTORY/` and `CHANGELOG_v2_19_0.md`, and the notes `DOCUMENTATION_IMPROVEMENTS.md` and `MIGRATION_SUMMARY.md`, moved to `docs/`. Links in README and this file are updated.
- **README:** the fallback speaker can be cleared, as in 3.0.0. The limitation that said it could not be cleared is removed.
- **CI:** the workflow comments said Python 3.12 but the jobs use 3.14. The names now match the version.
- **Repository:** `.mypy_cache/` is ignored by git.

### [3.0.0] - 2026-12-27

**Type:** Major — House Voice: result table per contract 5.2, state gate, cooldown setting. The wire contract is unchanged (contract 1).

- **Result table:** `interpret_response()` holds the table from contract v2.7 section 5.2. Each result and error maps to one action: counted as spoken or not, and when the next push may come. The old helpers `_KEEP_ANNOUNCED`, `_RETRY_NEXT_CYCLE_ERRORS` and `_waits_for_cooldown` are removed.
- **Quiet hours:** `dropped_quiet_hours` is no longer counted as spoken. The next push waits until quiet hours end (`rules`), and at least one cooldown.
- **Nobody home:** `dropped_nobody_home` is no longer counted as spoken. The next push waits one cooldown.
- **State gate:** `quiet_hours` sends nothing and clears the mobile suggestion. `away` sends nothing and sets `mobile_suggested` in the diagnostic status. No mobile push is sent yet.
- **Tests:** one test per result and error code in `tests/test_house_voice_interpret.py`; state gate tests in `tests/test_house_voice_gate.py`; hello state tests in `tests/test_house_voice_hello_states.py`.
- **Test briefing:** tests for the speaker choice (fallback, then first online speaker), the language fallback, no connection and no online speaker. The test briefing does not use the briefing memory (`tests/test_house_voice_test_briefing.py`).
- **README:** version badge and the rules for each House Voice state and for the retry after a cooldown.
- **Cooldown setting:** the cooldown is set in the House Voice options, from 15 minutes to 12 hours. The default is 2 hours, as before. A broken value falls back to the default (`tests/test_house_voice_cooldown.py`).
- **Levels:** Indeklima sends only alarm and warn items, so no setting for levels is needed.
- **Fallback speaker:** clearing the fallback speaker in the House Voice options now removes it. Before, the old speaker stayed (`tests/test_house_voice_options.py`).

### [2.22.3] - 2026-12-27

**Type:** Patch — House Voice: memory per key, and speaker changes are spoken again

- **Memory per key:** what was spoken is now remembered per key, the house overview or one room, as a fingerprint of the situation and the speakers it went to. It replaces the separate room and house sets.
- **Memory changes with the result:** the decision and the send work on the same memory, so a result that is not kept (dry run, rejection, failed push) restores it.
- **Speaker change:** a new speaker for a situation that was already spoken is spoken again after the cooldown (2 hours), not on the next cycle.
- **No speaker:** a situation without a speaker is skipped and remembered as not spoken.
- **Tests:** new tests for a changed speaker and for no speaker; the tests that read the old memory fields now read the fingerprints.

### [2.22.2] - 2026-12-27

**Type:** Patch — House Voice: packet checks match contract v2.7 section 4

- **Item limit:** a packet with more than 10 items is rejected before it is sent. The error names `items`.
- **Language:** `lang` must be two lowercase letters (for example `da`). Before, any string was accepted, and a missing `lang` passed. The error names `lang`.
- **Line breaks:** an item text with a line break is rejected. The error names the item, for example `items[0].text`.
- **Tests:** new tests for each rule in `tests/test_house_voice.py`, with the field path in each error.

### [2.22.1] - 2026-12-27

**Type:** Patch — House Voice: one room per packet, and no fast retry after no speaker

- **One room per packet:** a room's alarm is spoken only on that room's speaker (contract section 6.4). Before, the house packet could hold alarms from several rooms and was sent to one speaker. The house overview now has no room alarms in it and goes to the hub fallback speaker. Pending rooms are spoken one per cycle, about 30 s apart.
- **Room without a speaker:** the room's alarm goes to the fallback speaker, with the room name in the text. An ambiguous room (two speakers in its area, no override) still gets no speaker and no fallback.
- **No fast retry after no speaker:** `no_speakers` and `unknown_speaker` with the same speaker choice now wait one cooldown (2 hours) before they are tried again. Before, they were retried every 30 s. `not_registered` is still retried in the next cycle.
- **Version marker:** every Python file in the integration and in `tests/` has `# VERSION: 2.22.1` on line 1. `tests/test_version_marker.py` checks it.
- **Tests:** updated for the new behaviour, plus new tests for one room per packet, the house overview's speaker, and the cooldown after `no_speakers` and `unknown_speaker`.

### [2.22.0] - 2026-12-04

**Type:** Feature Release — House Voice test briefing button

- **New button:** `button.indeklima_hub_send_house_voice_test_briefing` on the hub device. It sends one fixed test briefing (`warn`, in the Home Assistant language) to one speaker: the fallback speaker if it is online, otherwise the first online speaker.
- **Only while connected:** the button is unavailable until House Voice has accepted Indeklima's hello. It follows the same state as the House Voice connected sensor.
- **Same path:** the test goes through the normal push and result handling. It does not change what was announced, so it does not block the next real briefing.
- **Tests:** new `tests/test_button.py`.

### [2.21.2] - 2026-12-04

**Type:** Patch — House Voice: a briefing is announced only when it is spoken

- **Announced only when spoken:** the memory of what was announced now changes only when House Voice speaks the packet (`spoken`), or drops it for quiet hours or absence. A `dry_run` result, a rejected packet, a failed push or a validation error restores the memory, so the same situation is tried again in the next cycle. Before, the situation was marked as announced before the push, so it was lost.
- **Dry run:** a `dry_run` result is not a played message (contract v2.4). After a dry-run test, the first live push is not suppressed.
- **No Indeklima dry run switch:** `HV_DRY_RUN` is removed. House Voice's dry run mode (its integration page) decides whether speech happens. Indeklima sees it only in the `dry_run` result, because the sensor does not show the switch.
- **Diagnostics:** `house_voice.dry_run` is replaced by `house_voice.contract_dry_run`, the `dry_run` flag Indeklima sends with a push.
- **Tests:** new tests in `tests/test_house_voice_contract_v23.py`. The `HV_DRY_RUN` tests are removed.

### [2.21.0] - 2026-12-02

**Type:** Feature Release — House Voice contract v2.3: dry run and unknown speaker

- **Contract dry run:** `HV_CONTRACT_DRY_RUN` (default `False`) sends `dry_run: true` with each push. House Voice checks the packet, quiet hours, presence and speakers, and speaks nothing. This lets a live test run against House Voice without sound. It is separate from `HV_DRY_RUN`, which keeps Indeklima from calling House Voice at all.
- **Result `dry_run`:** counted and logged as a successful check. It is not treated as a played message, and no error is recorded.
- **Unknown speaker:** when House Voice answers `unknown_speaker`, Indeklima chooses the speakers again and sends once more, if the choice has changed. Otherwise it records the result.
- **Tests:** new `tests/test_house_voice_contract_v23.py`.
- **Unchanged:** `HV_DRY_RUN` stays True. Nothing is sent to House Voice by default.

### [2.20.1] - 2026-12-02

**Type:** Patch — House Voice connection sensor

- **New entity:** `binary_sensor.indeklima_hub_house_voice_connected` ("House Voice connected") on the hub device. It is on when House Voice has accepted Indeklima's last hello, and off otherwise.
- **Updates at once:** the sensor is written as soon as the hello state changes, not on the next poll.
- **Hello:** `HouseVoiceHello.registered` now notifies listeners when it changes. The hello object is created before the platforms, so the sensor can listen to it.
- **Tests:** new `tests/test_binary_sensor.py`.
- **Unchanged:** `HV_DRY_RUN` stays True. Nothing new is sent to House Voice.

### [2.20.0] - 2026-12-02

**Type:** Feature Release — House Voice contract v2.1: hello, speaker choice and gates

- **Hello:** Indeklima says hello to House Voice (`house_voice.register_integration`) on startup and every `interval` seconds from `sensor.house_voice_state`. Only `accepted: true` counts. If `supported_contracts` does not contain 1, Indeklima logs once and waits until restart.
- **Gates:** no push while House Voice is `away` or `quiet_hours`, before an answered hello, or when no speaker is chosen. `sensor.house_voice_state` `unavailable` or `unknown` is treated as not ready.
- **Speaker choice:** the room with the highest severity (not good) is spoken to on its own speaker, if someone is there. A room speaker is the override (`house_voice_speaker`) if it is online, otherwise the one online speaker whose `area` matches the room name. Two speakers in the same area need the override. Otherwise the hub fallback speaker (`hv_fallback_speaker`) is used if online, else the briefing is dropped and logged.
- **Presence:** a room with a presence sensor (`presence_sensor`) counts as occupied when the sensor is `on`, has been `off` for 600 s or less, or is `unknown`/`unavailable`. A room without a presence sensor is always occupied.
- **Push:** the packet is sent with `speakers` (contract section 3.4). On `error: not_registered` Indeklima says hello again and sends once more. There is no third attempt.
- **Config flow:** each room can set its speaker and presence sensor. The hub options have a new step **House Voice Speakers** for the fallback speaker.
- **Dry run still on:** `HV_DRY_RUN = True`. Nothing is pushed to House Voice until live testing is checked.
- **Known limitation:** the hub fallback speaker cannot be cleared once set, because options are merged.
- **Open with House Voice:** `speakers` is not yet listed in contract section 6.2.

### [2.19.1] - 2026-12-01

**Type:** Patch — quality scale, test coverage and documentation

- **Manifest:** `quality_scale` is declared again in `manifest.json` (`gold`). All Gold rules are done or exempt.
- **Test coverage:** 97 % total with `pytest --cov`. New test modules: `tests/test_coordinator_coverage.py`, `tests/test_diagnostics_windows.py`, `tests/test_house_voice_response.py`, `tests/test_house_voice_send.py` and `tests/test_house_voice_signals.py`. `tests/test_coordinator.py` closes coroutines from mocked `async_create_task`, so there are no "never awaited" warnings.
- **Strict typing:** `mypy --strict custom_components/indeklima` passes (11 source files).
- **Docs:** `HA_COMPLIANCE.md` and `quality_scale.yaml` show Silver and Platinum rules as done. Version headers and badges set to 2.19.1.

### [2.19.0] - 2026-12-01

**Type:** Feature Release — House Voice briefings and status sentences

- **Status sentences:** each room (`sensor.indeklima_<room>_status_text`) and the house (`sensor.indeklima_hub_status_text`) has a plain sentence as its state, for voice assistants. It covers good, warning and critical, and rooms without data.
- **House Voice briefings:** packets follow House Voice contract v2. A critical room, or a change in the house's causes, is spoken once. The same situation waits 2 hours before it is spoken again, and a rise in house status skips that wait. Critical rooms are included in the house packet instead of being spoken separately.
- **Dry run on by default:** `HV_DRY_RUN = True` logs the packets and sends nothing. Diagnostics shows the last push.
- **Validation:** a packet is checked against the contract before it is sent. A broken packet is logged and not sent.
- **Missing House Voice:** logged once. The integration keeps running without speech.
- **Entity names and icons:** entity names come from translations and icons come from `icons.json`. Entity IDs do not change. Danish entity names are removed, so Danish Home Assistant shows English names.
- **Documentation:** README covers supported devices, update interval, known limitations, usage, troubleshooting and removal. `quality_scale.yaml` tracks the quality scale (Gold: 17 of 21 rules done, 4 exempt).
- **Devices:** devices of removed rooms are deleted on setup and can be deleted from the UI. The hub and configured rooms are protected.
- **Reconfigure:** the integration name can be changed from the UI. Rooms and thresholds stay in the options flow.
- **Logging:** repair issues for unavailable sensors and failed updates are logged once per outage, not every 30 seconds.
- **Trend sensors:** diagnostic entities. Entity IDs are unchanged.
- **Not in this release:** `ok` items, speech for sensor faults, and retries of dropped packets.
- **Not yet verified in Home Assistant:** the response shape of `house_voice.push_briefing`, and a live test with `HV_DRY_RUN = False`.

Full changelog: [`CHANGELOG_v2_19_0.md`](docs/UPGRADE_HISTORY/CHANGELOG_v2_19_0.md)

### [2.18.1] - 2026-12-01

- **Version bump:** version set to 2.18.1 in code, manifest, frontend headers, README badge and tests. Released as a new tag because the existing `v2.18.0` tag pointed to an older commit (v2.12.0).

### [2.18.0] - 2026-12-01

**Type:** Feature Release — House Voice status and sensor unit fixes

- **House Voice:** `hv_status` (`ok` / `warn` / `alarm` / `unknown`) and `hv_text` on room, hub and measurement entities. Alarm is 1.5× the limit, as for PM. A configured sensor that is unavailable gives `unknown`, never `ok`.
- **Translations:** `hv_text` is English by default and Danish when the Home Assistant language is `da`.
- **Formaldehyde:** sensors reporting µg/m³ are converted to mg/m³.
- **VOC:** sensors reporting ppb are converted to mg/m³ using toluene (M = 92.14 g/mol, 20 °C). The default limit is lowered from 3.0 to 0.3 mg/m³.
- **Devices:** room areas are set after device creation, because `async_get_or_create()` no longer accepts `area_id`. The room-to-hub link uses `via_device_id`, which removes the Home Assistant deprecation warning.
- **PM2.5:** `device_class` set to `pm25`.
- **WebSocket:** room payload includes the `*_sensors_missing` counters, `voc` and `formaldehyde`.

Full changelog: [`CHANGELOG_v2_18_0.md`](CHANGELOG_v2_18_0.md)

### [2.12.0] - 2026-11-29

**Type:** Feature Release — House Voice verdicts

- **Mold risk verdicts:** each room's Mold Risk sensor has `hv_status` (`warn` for high, `alarm` for critical) and `hv_text`.
- **Air quality verdicts:** each room's Air Quality sensor has `hv_status` (`warn` for poor, `alarm` for unhealthy) and `hv_text`. The hub Air Quality sensor gives the worst room verdict, or the PM average if that is worse.
- `hv_status` is `ok` and `hv_text` is empty when nothing needs attention. Temperature, humidity and CO₂ get no verdict attributes.

Full changelog: [`CHANGELOG_v2_12_0.md`](CHANGELOG_v2_12_0.md)

### [2.11.1] - 2026-11-29

**Type:** Packaging fix

- `hacs.json` is now in the repository root. The 2.11.0 release failed with "missing the hacs.json file required for installation".
- `.gittignore` renamed to `.gitignore`, so `__pycache__/` is ignored.

Full changelog: [`CHANGELOG_v2_11_1.md`](CHANGELOG_v2_11_1.md)

### [2.11.0] - 2026-11-29

**Type:** Feature Release — House Voice readiness

- **Room areas:** each room can be assigned an area in the config and options flow. The area is set on the room device, and existing rooms keep any area already set in Home Assistant when none is configured.
- **Stable room IDs:** rooms get a `room_id` when created. Renaming a room no longer changes its entity and device IDs. Rooms saved before this release get their ID from the current name on first start.
- **PM smoothing:** PM readings per room are the median of the last 10 updates (about 5 minutes), so short spikes no longer flip the air quality status. Set in `PM_SMOOTHING_SAMPLES`.
- **Entity names:** entity names come from the integration. A name overridden in the Home Assistant entity registry still takes precedence.

Full changelog: [`CHANGELOG_v2_11_0.md`](CHANGELOG_v2_11_0.md)

### [2.10.0] - 2026-09-27

**Type:** Feature Release — Phase 3 Complete (PM Air Quality Monitoring & Control)

**Summary:** 
Indeklima 2.10.0 introduces automatic PM filter device control with seasonal threshold awareness. This completes Phase 3 of the PM air quality initiative: seasonal thresholds (Phase 3a) + filter automation (Phase 3b) + trend analysis (Phase 3c). The integration now provides end-to-end PM monitoring, severity tracking, and responsive device automation.

**Phase 3 Features — Complete Implementation:**

**Phase 3a — Seasonal PM Thresholds:**
- Summer vs. winter PM2.5 and PM10 thresholds (configurable globally)
- Threshold-aware severity scoring
- Supports typical seasonal variations in air quality challenges

**Phase 3b — Automatic PM Filter Control (NEW in 2.10.0):**
- PM filter device control: automatic `switch` or relay activation when PM levels exceed seasonal thresholds
- Deterministic priority engine: PM10 > PM2.5 (follows air quality assessment hierarchy)
- Per-room configuration: assign a PM filter `switch` entity to any room
- Configurable auto-off timer (default: 30 minutes, range: 5–240 minutes)
- State machine per room: tracks active filter status with self-canceling timer
- Config flow UI: entity selector + duration field added to room configuration
- Fire-and-forget async pattern: non-blocking switch control from sync coordinator context

**Phase 3c — PM Trend Analysis:**
- 30-minute rolling window trend tracking (rising/falling/stable) for PM2.5, PM10 and overall PM severity
- Severity contribution: PM data feeds into room-level severity scoring alongside humidity, CO₂, VOC, formaldehyde
- Frontend display: PM trends visible in Lovelace cards and coordinator data

**Key Improvements Across All Features:**
- ✨ **PM air quality system**: complete three-phase rollout (thresholds + automation + trends)
- 🔧 **Config flow**: new PM filter entity selector and auto-off duration field
- 🧵 **State management**: per-room PM filter state machine with timer cleanup
- 🌍 **Priority logic**: deterministic PM10-first comparison (no ambiguity in multi-sensor scenarios)
- 📋 **i18n**: complete English and Danish translations for all PM features
- 🧪 **Test coverage**: PM filter state initialization in test helpers
- 📊 **Data flow**: PM2.5/PM10 → severity calculation → trend tracking → filter automation

**Breaking Changes:** None

**Affected Files:**
- `__init__.py` (PM filter state machine, control logic, async startup)
- `config_flow.py` (PM filter entity selector, auto-off duration field)
- `const.py` (PM filter configuration constants, version bump)
- `sensor.py` (PM trend sensors, severity contribution)
- `websocket.py` (PM data forwarding to frontend)
- `indeklima-cards.js` (PM trend visualization, filter status display)
- `strings.json` + `translations/da.json` (complete translations)
- `tests/test_init.py` (PM filter state helper initialization)

**Backward Compatibility:**
- PM filter configuration is optional per room
- Rooms without assigned PM filter continue to work unchanged
- Existing dehumidifier, LED, and button configurations unaffected
- All existing automations and scripts remain compatible

**Integration Quality:**
- ✅ Gold Tier HA Quality Scale
- ✅ Full type hints and strict typing
- ✅ Async/await patterns throughout
- ✅ Comprehensive error handling and recovery
- ✅ Diagnostics and repair flows
- ✅ Unit test coverage >95%

**Installation Notes:**
- No special setup required — PM filter features are opt-in per room
- Assign a PM filter switch entity via config flow (or leave blank to skip)
- If PM sensors are not available, PM monitoring gracefully degrades

**Full Changelog:** See [`CHANGELOG_v2_10_0.md`](CHANGELOG_v2_10_0.md)

---

## Previous Versions



### [2.9.10]
**Type:** Security & Performance Patch

**Summary:** Critical security fixes for CSS injection vulnerability, memory leak prevention, performance optimization, and accessibility improvements.

**Key Changes:**
- 🔒 Security: Whitelist-based color validation prevents CSS injection
- 🔒 Security: XSS protection with error boundaries around HTML assignments
- ⚡ Performance: Memory leak fix in polling intervals
- ⚡ Performance: Single-pass array filtering optimization
- ⚡ Performance: Opacity-based animations (GPU efficiency)
- ♿ Accessibility: ARIA labels for image elements and decorative SVG hiding
- 🐛 Bug Fixes: Enhanced null-safety checks and error handling

**Breaking Changes:** None

**Affected Files:**
- `indeklima-cards.js` (1,476 lines)
- `const.py` (version bump)
- `manifest.json` (version bump)

**Full Changelog:** See [`CHANGELOG_v2_9_10.md`](CHANGELOG_v2_9_10.md)

---

## Upgrade Instructions

### Via HACS
Home Assistant will automatically detect and notify about this update through the Community Store.

### Manual Update
1. Navigate to your Home Assistant integrations folder
2. Replace the `indeklima/` directory with the updated version
3. Restart Home Assistant or reload the integration

### Post-Update
No special configuration changes are required. Existing setups will continue to work with enhanced security and performance.

---

## Version Archives

For detailed information about previous versions, refer to individual `CHANGELOG_v*` files.

---

**Integration:** Indeklima (Home Assistant)  
**Repository:** https://github.com/kongemaleren/indeklima  
**Support:** GitHub Issues

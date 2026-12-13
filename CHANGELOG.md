# Changelog

The server, the skill and the Claude Code plugin share one version (`server/hardly_mcp/__init__.py`,
`.claude-plugin/plugin.json`, `skills/hardly/SKILL.md`). Every release is tagged `v<version>`.
The first number changes when a tool's answer changes shape in a way an assistant has to know about.

This file says what changes for whoever uses the tools. It does not describe how the Hardly service works inside.

## 0.7.2 — 2026-12-13

Added:
- `import_workouts`: a workout may carry `byReserve: true` with `reserve` 0-4 on its sets — it is then stored as an
  RIR workout. The Hevy reader does this by itself when the export has RPE (reserve = 10 − RPE, halves up).

## 0.7.1 — 2026-12-13

Added:
- Cardio in plans: in `create_plan` and `update_plan` a cardio exercise is
  `{exerciseId, cardio: true, targetSeconds?, targetHr?, restSeconds?, notes?}` — one block with an optional goal time
  and target heart rate, in a weight plan and an RIR plan alike. It takes no sets, reps, weight or reserve.

## 0.7.0 — 2026-12-13

Added:
- Cardio. Hardly's catalogue has cardio exercises (running, walking, treadmill, cycling, rowing machine…). In
  `log_workout` and `import_workouts` such an exercise takes blocks instead of sets: `{durationSeconds, distanceKm?}`.
  `match_exercises` marks them with `cardio: true`, and the Hevy reader imports their rows with time and distance.
  Cardio counts in no score, volume, record or league, and cannot be put into a plan.

## 0.6.0 — 2026-12-13

Added:
- `match_exercises`: give it exercise names as another app writes them and it answers which Hardly exercise each one
  is — a match, a pairing the user made before in the Hardly app, or suggestions for the user to confirm.

Changed:
- The Hevy reader no longer carries its own table of names: run it once to list the names, ask `match_exercises`,
  and run it again with `--matches` (and `--map` for what the user confirmed). `--accept-near` is gone.

## 0.5.1 — 2026-12-13

Added:
- A reader for Hevy exports ships with the skill (`skills/hardly/scripts/hevy_import.py`, standard library only, sends
  nothing): it turns `workouts.csv` into batches for `import_workouts` and a report of what is left out and why —
  exercises with no match, near matches (imported only when the user agrees), cardio, timed sets. Pounds are converted.

## 0.5.0 — 2026-12-13

Added:
- `import_workouts`: bring workouts from another app's history into Hardly, from any past day, up to 50 a call.
  Each workout carries a `key`; sending the same key again replaces that import instead of doubling it. It needs the
  new right “Import history”, which is off until the user switches it on; it can be granted from the Hardly app
  version that offers it — until then the tool answers that the right is missing. Imported workouts count in history, records
  and statistics, not in leagues; workouts done in Hardly are never changed.

## 0.4.1 — 2026-12-08

Changed (stricter input — nothing is guessed any more):
- `log_workout`: every set needs `weightKg`; write `0` for a bodyweight-only set. A set without a weight is refused.
- `create_plan` / `update_plan`: an unknown exercise field, `percentOf1rm` together with `weightKg`, a weight in an RIR
  plan or a value out of range is refused with the exercise named. `restSeconds: 0` stays 0; 120 is used only when
  it is left out. A weight plan may carry `reserve` as a hint.
- `log_workout` no longer judges the date by the server's clock; Hardly decides, with slack for time zones.

Added:
- `list_workouts` carries `textFromOtherPeople` when a workout's name came from a plan the user did not write.

Fixed:
- When Hardly cannot be reached to check a key, the server answers 503 with `Retry-After` instead of treating the
  request as signed in or asking for a new sign-in.

## 0.4.0 — 2026-12-06

Changed:
- The plugin no longer asks for a key: the assistant signs in through the browser and you approve the connection in
  the Hardly app. The same plugin works in Claude Code and in claude.ai. A key made in the app still works for a server
  added by hand.

## 0.3.2 — 2026-12-06

Changed:
- The skill's description is short enough to be uploaded to claude.ai (200 characters).

## 0.3.1 — 2026-12-06

Fixed:
- `create_plan` / `update_plan`: the description of `rounds` says what each mode requires of an exercise (it showed the
  weight fields as optional), and a refusal names the exercise and the day.

## 0.3.0 — 2026-12-06

Changed (answers look different):
- A workout summary names its counts: `workingSets` instead of `sets`, `otherSets` for warm-ups, failed and unfinished
  sets, and `topSet` as `{weightKg, reps}` instead of a pair — so a summary and the full workout do not seem to disagree.

## 0.2.5 — 2026-12-06

Changed:
- The server's own instructions carry the essentials of the skill, for assistants that connect without the plugin
  (claude.ai, ChatGPT, a bare `claude mcp add`).

## 0.2.4 — 2026-12-06

Changed:
- `search_exercises` returns catalogue exercises only; the `custom` field is gone.

## 0.2.3 — 2026-12-06

Fixed:
- `log_workout`, `create_plan` and `update_plan` refuse an exercise id that is not in the catalogue, with a message
  that points to `search_exercises`.
- `save_session` answers in the same tidy form as the other tools.
- The server tells the API its real version.

## 0.2.2 — 2026-12-06

Fixed:
- Every moment is written the same way (UTC, milliseconds, `Z`), also the ones stamped by the server such as
  `sharedAt` and `createdAt`.
- The skill no longer says that tool descriptions are always current: an assistant keeps the tool list it read when
  the session started.

## 0.2.1 — 2026-12-06

Fixed:
- `today` leaves out empty fields like `get_plan` and `get_workout` do; so do `get_client` and `list_clients`.
- The end of a set is written like every other time: milliseconds and `Z`.

## 0.2.0 — 2026-12-06

Changed (answers look different):
- Every list is an object with a named key: `workouts`, `exercises`, `sessions` (as `plans` and `clients` already were).
- `get_workout` and `get_plan` leave out empty fields; every time is an ISO string; `mode` is always stated.
- `get_plan` no longer returns the calendar of a running plan unless asked (`calendar`), and can return one round
  (`round_number`).
- `textFromOtherPeople` appears only where the text was not written by the user.

Added:
- `list_workouts` takes `until` and `exercise_id`; `exercise_progress` takes `since`.
- `list_plans` says which of the user's plans are published (`shared`).
- `whoami` returns `serverVersion`.
- Optional OAuth: with it switched on the server answers 401 without a live token.

Fixed:
- A rep range in a plan by weight is accepted (such plans exist and could not be changed).

## 0.1.0 — 2026-12-06

First version: 19 tools, the skill, the plugin.

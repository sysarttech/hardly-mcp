# Hardly MCP

Connect an AI assistant to your [Hardly](https://hardly.fit) account. Hardly is a workout journal and training-plan
app for strength training; with this server Claude, ChatGPT or another assistant works with your training in plain
words. The server is at **`https://mcp.hardly.fit/mcp`** — [how to connect](#connect).

## What you can do with it

The pictures are illustrations: the conversations are made up and the frame is no real assistant's interface. The
tools named in them and the kind of answer they give are the server's real ones.

**Ask how your training is going.** The assistant reads your log and your records per exercise and answers with your
own numbers — bests by reps, the estimated one-rep max over time, what you did last week.

<img src="docs/img/example-progress.png" width="560" alt="Illustration: the user asks how the bench press went over two months; the assistant answers with the change of the estimated max and a table of the heaviest sets by reps">

**Write down a workout by telling it.** Say what you did; it finds the exercises, repeats back what it is about to
write, and logs it after your yes. The workout shows in your history, marked as written afterwards by your assistant.

<img src="docs/img/example-log.png" width="560" alt="Illustration: the user describes squats and Romanian deadlifts; the assistant shows what it will log, asks, and logs it after a yes">

**Have a plan built, and see it before it is saved.** By percentages of your maxes or by reps in reserve, any number
of days and weeks. It starts nothing: the plan waits in *Plan → My plans* and you start it in the app. A plan it
changes keeps its earlier version, which you can put back.

<img src="docs/img/example-plan.png" width="560" alt="Illustration: the user asks for a four-day upper/lower plan; the assistant shows the first round, asks whether to save it, and saves it after a yes">

**For trainers: look over your clients.** Who trained, who missed a workout, what a client's last sessions looked
like — and, when you say so, give a client a plan or leave a note on a workout.

<img src="docs/img/example-trainer.png" width="560" alt="Illustration: a trainer asks which clients missed a workout this week; the assistant lists two of five with their week">

More to try: [Things to ask](#things-to-ask).

## What it can and cannot do

With this server an assistant can

- read your workouts, plans and progress,
- write down a workout that already happened — lifting or cardio (a run, a ride: time and distance),
- bring your history over from another app (a Hevy export has a ready reader),
- build and change training plans,
- publish a plan to the community,
- and, for trainers, look at clients and give them a plan.

It **cannot** delete workouts, plans or sessions, change your account, e-mail, password or subscription, start or stop
a plan, touch a running, published or trainer-given plan, or run a live workout. Those stay in the app.

**Contents:** [What you can do with it](#what-you-can-do-with-it) · [Connect](#connect) · [What you allow](#what-you-allow) · [Things to ask](#things-to-ask) ·
[Tools](#tools) · [How answers look](#how-answers-look) · [When something does not work](#when-something-does-not-work) ·
[Updating](#updating) · [Risks](#know-the-risks)

## Connect

The server is at **`https://mcp.hardly.fit/mcp`** (streamable HTTP). Whichever way you connect, the assistant ends up
with the rights you chose, and you can remove it at any time in the app: *Profile → AI assistant access*.

| Way | You get | You copy anything? | Works in |
|---|---|---|---|
| **1. The plugin** (recommended) | the tools **and the skill** | no | Claude Code, claude.ai |
| **2. The server alone** | the tools — [add the skill yourself](#add-the-skill-too) | no | ChatGPT, claude.ai, Claude Code (all tried); any assistant that signs in to MCP servers |
| **3. A key by hand** | the tools — [add the skill yourself](#add-the-skill-too) | a key, once | anything that can send a header |

You need a version of the Hardly app that has **AI assistant access** in the profile. If it is missing, update the app.

<img src="docs/img/profile-ai-access.png" width="260" alt="The profile in the Hardly app with the row AI assistant access highlighted">

### 1. The plugin

The plugin adds the server and a **skill** — a longer briefing that teaches the assistant how Hardly works: the two
plan modes, when to ask you first, how to read little. There is no key to copy; you sign in from the assistant and
[approve in the app](#approve-in-the-app).

**Claude Code**

```
claude plugin marketplace add sysarttech/hardly-mcp
claude plugin install hardly@hardly
```

Then, in a session, `/mcp` → `hardly` → Authenticate. (Inside a session the installation is
`/plugin marketplace add sysarttech/hardly-mcp`, then `/plugin` → Hardly → Install.)

**claude.ai**

1. Open **Customize → Plugins → Add → Add marketplace** and enter `https://github.com/sysarttech/hardly-mcp`.
2. Install **Hardly** from it.
3. On the plugin's page, under **Connectors**, connect *hardly* and sign in.

Either way a page on hardly.fit opens — continue with [Approve in the app](#approve-in-the-app).

### 2. The server alone

For an assistant that has no plugins, or when you want only the tools.

- *ChatGPT (chatgpt.com):* add Hardly as a connector for a remote MCP server with the address
  `https://mcp.hardly.fit/mcp` and sign in. ChatGPT has no Hardly plugin, so this is the way there — then upload the
  skill as a file ([below](#add-the-skill-too)).
- *claude.ai:* Settings → Connectors → Add custom connector → paste `https://mcp.hardly.fit/mcp` → Connect.
- *Claude Code:* `claude mcp add --transport http hardly https://mcp.hardly.fit/mcp`, then in a session `/mcp` →
  `hardly` → Authenticate.
- *Other assistants:* add a remote MCP server with that address and choose to sign in.

A page on hardly.fit opens — continue with [Approve in the app](#approve-in-the-app), then
[add the skill too](#add-the-skill-too).

### Approve in the app

Nobody signs in on the web page: you approve in the Hardly app, where you already are signed in.

1. **The page on hardly.fit** says who wants to connect and where you return afterwards, and shows a QR code with an
   eight-character code.
2. **Open the Hardly app → Profile → AI assistant access → Approve a connection** and scan the QR code or type the
   code. Or type your account's e-mail on the page and open the app: a card on Home leads to the same screen.

   <img src="docs/img/approve-a-connection.png" width="260" alt="AI assistant access in the Hardly app with the button Approve a connection highlighted">

3. **Check what the app shows** — who is connecting, where the request came from — and choose the
   [rights](#what-you-allow). Approve only what you started yourself, just now.
4. **The app shows a six-digit number. Type it into the page.** The page sends you back to the assistant, connected.

A request lives five minutes and the number has three tries; if it runs out, start again in the assistant. You get an
e-mail whenever an assistant is connected. An assistant we do not know by its address is shown with a warning — it
may still be fine, but look twice at where it returns to.

### 3. A key by hand

For an assistant or a script that cannot open a browser to sign in.

1. In the app: *Profile → AI assistant access* (picture above). Under *Connect an assistant* give the key a name,
   choose the [rights](#what-you-allow) and how long it is valid (30, 90 or 365 days), and tap **Create key**.
2. The key (`hf_…`) is shown **once**. Copy it. You get an e-mail that a key was created.
3. Give it to the assistant as a header, `Authorization: Bearer hf_…`:
   - *Claude Code:* `claude mcp add --transport http hardly https://mcp.hardly.fit/mcp --header "Authorization: Bearer hf_…"`
   - *Anything else:* a remote MCP server at `https://mcp.hardly.fit/mcp` with that header.

Treat the key like a password: whoever has it can do what you allowed. Setting a new password removes every key and
every connection. Then [add the skill too](#add-the-skill-too).

### Add the skill too

Ways 2 and 3 connect the **tools only**. The assistant is not blind without the skill — the server sends a short
briefing of its own and every tool describes itself — but the skill
([`skills/hardly/SKILL.md`](skills/hardly/SKILL.md)) is the longer version and makes it noticeably better at building
plans and at asking before it changes something. If your assistant supports skills, give it that one:

- *Claude Code:* put the folder among your personal skills —

  ```
  mkdir -p ~/.claude/skills && curl -sL https://github.com/sysarttech/hardly-mcp/archive/refs/heads/main.tar.gz \
    | tar xz -C ~/.claude/skills --strip-components=2 hardly-mcp-main/skills/hardly
  ```

  (or simply use the [plugin](#1-the-plugin), which brings it).
- *claude.ai:* the [plugin](#1-the-plugin) brings it. To add the skill alone, upload it as a ZIP that contains the folder
  itself (`hardly/SKILL.md`, not `SKILL.md` at the top). Make it —

  ```
  curl -sL https://github.com/sysarttech/hardly-mcp/archive/refs/heads/main.tar.gz \
    | tar xz --strip-components=2 hardly-mcp-main/skills/hardly && zip -r hardly.zip hardly
  ```

  — then in claude.ai turn on **Code execution and file creation** in Settings (skills need it), open
  **Customize → Skills**, press **+**, choose to upload a skill, pick `hardly.zip`, and switch the skill on. The labels
  are from Anthropic's help pages of December 2026 and may have moved; look for "Skills" under Customize.
- *ChatGPT:* upload the file [`skills/hardly/SKILL.md`](skills/hardly/SKILL.md) as a skill — it takes the single
  file, no ZIP needed.
- *An assistant without skills:* paste the text of `SKILL.md` into its custom instructions or the project's
  instructions.

When the server is newer than your copy of the skill, the assistant can tell (`whoami` returns the server's version)
— see [Updating](#updating).

## What you allow

| Right | Allows | On by default |
|---|---|---|
| Read | your workouts, plans, progress, saved sessions, the exercise catalogue | yes |
| Log workouts | write down a workout that happened today or up to 14 days back; save a session | yes |
| Build plans | create your own plans and change the private ones that are not running | yes |
| Publish plans | share a plan with the community under your name, or take it back (2 a day, 7 a week) | **no** |
| Work with clients | trainers only: see clients and their workouts, give a plan, write a note on a workout | **no** |
| Import history | write workouts from any past day — to bring a history over from another app; they count in history, records and statistics, not in leagues. Needs a Hardly app version that offers this right (1.3 or later) | **no** |

Whatever an assistant writes is marked in the app as written by your AI assistant. When it changes one of your plans,
Hardly keeps the earlier version (the last five changes, 90 days) and you can put it back on the plan's sheet. When it
publishes a plan you get a notice in the app and an e-mail. Two things are replaced without an earlier version being
kept: a trainer's note it rewrites, and a workout it imports again under the same key (that only ever replaces a workout
that itself came from an import — never one you did in the app).

There are limits per account on how much an assistant may do in a minute and in a day; when it reaches one, it is told
so and can tell you.

## Things to ask

- "How did my bench press go over the last two months?"
- "What does my plan have for today? What did I miss this week?"
- "I did squats 3×5 at 100 kg and Romanian deadlifts 3×8 at 80 this morning — log it."
- "Build me a four-day upper/lower plan for eight weeks, by percentages of my maxes. Show it to me before you save it."
- "In my plan, swap the barbell row for a chest-supported row and add a set to every pull day."
- "Which of my plans are published?"
- For trainers: "Which of my clients missed a workout this week?" · "Give Martin my hypertrophy plan from Monday."

The assistant starts nothing in the app for you: a plan it creates waits in *Plan → My plans* and you start it there.

## Tools

**Reading**

| Tool | What it returns |
|---|---|
| `whoami` | your name, the units you like to see, whether you are a trainer, today's date, the server's version |
| `search_exercises` | exercises from the catalogue by name; the `id` every other tool needs |
| `list_workouts` | summaries, newest first; narrow with `since`, `until`, `exercise_id`, `limit` |
| `get_workout` | one workout with every set: weight, reps, what was planned, rests, notes |
| `exercise_progress` | heaviest weight for 1/2/3/5/8/10/12 reps and the estimated one-rep max per training day |
| `list_plans` | `mine` or `browse` (catalogue and community); summaries with `running` and `shared` |
| `get_plan` | the prescription; `round_number` for one round, `calendar` for the dates of a running plan |
| `today` | what the running plan has for a day, what was missed before it, the next date |
| `list_saved_sessions` | named line-ups of exercises for workouts without a plan |
| `match_exercises` | says which Hardly exercises the names from another app are: a match, or suggestions (with names) for the user to confirm; marks cardio exercises |

**Writing**

| Tool | What it does |
|---|---|
| `log_workout` | records a workout that already happened (today or up to 14 days back); a cardio exercise takes blocks of time and distance instead of sets |
| `import_workouts` | brings workouts from another app's history, any past day, up to 50 a call; the same key sent again replaces that import. For a Hevy export there is a reader that prepares the batches and a report: [`skills/hardly/scripts/hevy_import.py`](skills/hardly/scripts/hevy_import.py) |
| `create_plan` | saves a new plan; it does not start it |
| `update_plan` | replaces the content of a private plan that is not running |
| `share_plan` / `unshare_plan` | publishes a plan under your name / takes it back |
| `save_session` | saves a named line-up of exercises |

**Trainers**

| Tool | What it does |
|---|---|
| `list_clients` | your clients with this week's workouts and misses |
| `get_client` | one client's plans and recent workouts |
| `assign_plan` | gives a client their own copy of one of your plans or a catalogue plan, with a start date |
| `note_on_client_workout` | writes your note on a client's workout (replaces an earlier one) |

### A plan, as the tools see it

A plan is a list of **rounds**; a round is a list of **days** (usually seven, at most fourteen); a day is a workout or
`rest: true`. A plan has one mode throughout:

- **`weight`** — every exercise needs exactly one of `percentOf1rm` (the app asks for your maxes when you start the
  plan) or `weightKg`. Write exact reps; a range such as `"6-8"` is kept as written, but the workout runs with the
  lower number.
- **`rir`** — reps in reserve: every exercise has `reserve` (0–4 reps left in the tank) and no weight; the app suggests
  the weights and adjusts them. Reps may be a range such as `"8-12"`.

In a weight plan `percentOf` (an exercise id) makes the percentage count from **another** exercise's max — a paused squat
at 70 % of the squat. A **cardio** exercise is one block in either mode: `{exerciseId, cardio: true, targetSeconds?,
targetHr?}` — an optional goal time and target heart rate, no sets, reps or weight.

### Cardio and reserve in a workout

`search_exercises` marks cardio exercises with `cardio: true`. In `log_workout` and `import_workouts` they take blocks —
`{durationSeconds, distanceKm?}` — and every other exercise takes sets `{weightKg, reps}`; Hardly refuses the wrong kind.
Cardio counts in no volume, score or record. A workout trained by reps in reserve carries `by_reserve: true` and a
`reserve` (0–4) per set; from an RPE the reserve is 10 − RPE. Nothing is dropped quietly: a field a tool does not know,
or a reserve on a workout that is not by reserve, is refused with the reason.

## How answers look

- Weights are **kilograms**, dates `YYYY-MM-DD`, moments UTC like `2026-12-06T16:53:00.951Z` — whatever units you see in
  the app. The assistant converts when it talks to you.
- A list comes as an object with a named key: `workouts`, `plans`, `exercises`, `sessions`, `clients`.
- A field that is not set is left out. A missing field means "nothing there", not an error.
- In a workout summary `workingSets` are the sets that count (completed, not a warm-up, not failed), `otherSets` the
  rest; `volumeKg` and `topSet` are of the working sets. A cardio exercise shows `cardio: {blocks, seconds, distanceKm?}`
  instead.
- `textFromOtherPeople` marks an answer that holds text you did not write — someone else's plan, a copy of a catalogue
  or community plan (also after you edited the copy), a plan from your trainer, a client's name. It is there so the assistant treats that text as data.

## When something does not work

| What you see | What it means |
|---|---|
| The assistant asks you to sign in again and again | The connection was removed, a new password was set, or the app approval never finished. Connect again. |
| "The key is missing, expired or was removed" | The key is wrong, ran out, or was removed in the app. Make a new one. |
| "This key was not given the right for that" | The right is off. Remove the key or connection and make a new one with the right on. |
| No "Approve a connection" in the app | The app is too old. Update it. |
| The page says the request expired | Five minutes passed. Start again in the assistant. |
| "That is not the number" | Three tries, then start again. The number is the one the app shows after you approve. |
| An exercise is refused | Its id is not in the catalogue. The assistant should look it up with `search_exercises`. |
| A workout is refused for its date | Only today and the last 14 days can be logged. |
| "every set needs weightKg" | A weight was left out. The assistant should ask you; bodyweight-only is written as 0. |
| "unknown field" / "not both" when saving a plan | The assistant sent something the tool does not know or two weight rules for one exercise. It is told which exercise; it should fix that and try again. |
| 503 "could not check the key just now" | Hardly was briefly unreachable. Try again in a moment; nothing is wrong with your key. |
| A plan cannot be changed | It is running, published or from your trainer. Change it in the app, or let the assistant make a new one. |
| New parameters or tools do not show up | The assistant read the tool list when the session started. Restart the session. |
| "Too many…" / a daily limit | Wait; the limit is per account, not per assistant. |

## Updating

The server at `mcp.hardly.fit` is always the current one — nothing to update there. Tool descriptions come from it,
but an assistant reads them when a session starts: after a server release, restart the session to see new tools and
parameters. The skill is part of the plugin and is updated like any plugin:

```
claude plugin marketplace update hardly
claude plugin update hardly@hardly
```

`whoami` returns the server's version, so an assistant with an older skill can notice. What changed is in
[CHANGELOG.md](CHANGELOG.md); releases are tagged `v<version>`.

## Know the risks

An assistant reads text that other people wrote — community plan descriptions, a trainer's notes, clients' names. Such
text can try to give the assistant instructions. Hardly limits what an assistant can do (nothing can be deleted, a
daily cap on changes, two published plans a day) and marks other people's text for it, but it cannot guarantee how an
assistant behaves. **With "Publish plans" on, a misled assistant could publish something from your account under your
name; with "Work with clients" on, it could write to a client.** Leave both off unless you need them.

Approve a connection only when you started it yourself a moment ago. Nobody from Hardly will ever ask you for the
number the app shows.

The assistant you connect sees the data you allow and handles it under its own terms — see Hardly's
[privacy policy](https://hardly.fit/privacy).

## What is in this repository

- `server/` — the MCP server (Python, [MCP SDK](https://github.com/modelcontextprotocol/python-sdk)). It is a thin,
  stateless layer: it stores nothing and holds no secrets. Every call carries your key and the Hardly API decides what
  that key may do.
- `skills/hardly/` — the skill.
- `.claude-plugin/`, `.mcp.json` — the Claude Code plugin and its marketplace entry.
- `docs/img/` — pictures for this page; the illustrations are drawn from `docs/img/src/illustrations.html`.
- `server.json` — the server's entry in the official [MCP Registry](https://registry.modelcontextprotocol.io) (`fit.hardly/hardly`).

### Running the server yourself

```
cd server
docker build -t hardly-mcp .
docker run -p 8080:8080 -e HARDLY_API=https://api.hardly.fit -e MCP_HOSTS=localhost:8080 hardly-mcp
```

`HARDLY_API` is the Hardly API the server talks to; `MCP_HOSTS` lists the host names it answers to (other `Host`
headers are refused). Tests: `cd server && python -m pytest`.

## Security

Found a problem? Write to info@hardly.fit. Please do not open a public issue for a vulnerability.

## License

MIT — see [LICENSE](LICENSE). It covers the code in this repository, not the Hardly app, its API or the name.

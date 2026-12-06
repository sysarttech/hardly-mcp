# Hardly MCP

Connect an AI assistant to your [Hardly](https://hardly.fit) account. Hardly is a workout journal and training-plan
app for strength training; with this server an assistant such as Claude can

- read your workouts, plans and progress,
- write down a workout that already happened,
- build and change training plans,
- publish a plan to the community,
- and, for trainers, look at clients and give them a plan.

It **cannot** delete workouts, plans or sessions, change your account, e-mail, password or subscription, start or stop
a plan, touch a running, published or trainer-given plan, or run a live workout. Those stay in the app.

Two things it can do replace what was there: changing one of your private plans, and (for trainers) rewriting the
trainer's note on a client's workout. For a plan Hardly keeps the earlier version (the last five changes, 90 days) and
you can put it back in the app, on the plan's sheet; a rewritten note is gone. A good assistant asks first; the skill
here tells it to.

## How access works

You create a **key** in the Hardly app — *Profile → AI assistant access* — and choose what it may do:

| Right | Allows |
|---|---|
| Read | your workouts, plans, progress, the exercise catalogue |
| Log workouts | write down a workout (today or up to 14 days back), save sessions |
| Build plans | create and edit your own plans |
| Publish plans | share a plan with the community or take it back (2 a day, 7 a week) |
| Work with clients | trainers only: clients, their workouts, give a plan, write a note |

The key is shown once, is valid for 30, 90 or 365 days, and can be removed in the same place at any time. Workouts and
plans the assistant writes are marked in the app as written by your AI assistant. Setting a new password removes all
keys. Treat the key like a password: whoever has it can do what you allowed.

Hardly tells you by e-mail when a key is created, and by e-mail and a notice in the app when an assistant publishes a
plan.

**Know the risk before you switch on "Publish plans" or "Work with clients".** An assistant reads text that other
people wrote — community plan descriptions, a trainer's notes, clients' names. Such text can try to give the assistant
instructions. Hardly limits what a key can do (nothing can be deleted, at most 200 changes a day, 2 published plans a
day), and the server marks other people's text for the assistant, but it cannot guarantee how an assistant behaves.
With "Publish plans" on, a misled assistant could publish something from your account under your name.

The assistant you connect sees the data you allow and handles it under its own terms — see Hardly's
[privacy policy](https://hardly.fit/privacy).

## Claude Code

```
claude plugin marketplace add sysarttech/hardly-mcp
claude plugin install hardly@hardly
```

Claude Code asks for your Hardly key when the plugin is installed and keeps it in its secure storage. Inside a
session the same is `/plugin marketplace add sysarttech/hardly-mcp`, then `/plugin` → Hardly → Install.

The plugin brings the server address and a skill that teaches Claude how Hardly works (kilograms, exercise ids, the
two plan modes, when to ask first).

### Updating

The server at `mcp.hardly.fit` is always the current one — nothing to update there. Tool descriptions come from it,
but Claude Code reads them when a session starts: after a server release, restart the session to see new tools and
parameters. The skill and the address are part of the plugin and are updated like any plugin:

```
claude plugin marketplace update hardly
claude plugin update hardly@hardly
```

What changed is in [CHANGELOG.md](CHANGELOG.md); releases are tagged `v<version>`.

## Any other MCP client

- Address: `https://mcp.hardly.fit/mcp` (streamable HTTP)
- Header: `Authorization: Bearer hf_…`

## Tools

Reading: `whoami`, `search_exercises`, `list_workouts`, `get_workout`, `exercise_progress`, `list_plans`, `get_plan`,
`today`, `list_saved_sessions`.
Writing: `log_workout`, `create_plan`, `update_plan`, `share_plan`, `unshare_plan`, `save_session`.
Trainers: `list_clients`, `get_client`, `assign_plan`, `note_on_client_workout`.

Weights are always kilograms, dates `YYYY-MM-DD`.

## What is in this repository

- `server/` — the MCP server (Python, [MCP SDK](https://github.com/modelcontextprotocol/python-sdk)). It is a thin,
  stateless layer: it stores nothing and holds no secrets. Every call carries your key and the Hardly API decides what
  that key may do.
- `skills/hardly/` — the skill.
- `.claude-plugin/`, `.mcp.json` — the Claude Code plugin and its marketplace entry.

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

# Helios

A homelab you can start with one command. It keeps your notes, documents, and numbers on a machine you own, and lets an
AI model help with them without every private thing leaving the house.

I run a bigger version of this at home on an old desktop. I'm a nuclear engineering student, and it's where I learn how
systems and data fit together. This is the part I thought somebody else could use.

## Start it

You need [Docker](https://docs.docker.com/engine/install/) on Linux. Windows with WSL should work too, but I haven't tried it. You don't need a
graphics card.

```bash
git clone https://github.com/almondshawarma/helios.git
cd helios
./helios up
```

The first start took about five minutes on my connection, and it uses about 7 GB of disk. Then open <http://127.0.0.1:8090>. Your password is the `ADMIN_PASSWORD` line in
`.env`.

## The idea

I kept wanting an AI to search my own things, and kept running into the same question: which of them am I okay sending to
somebody else's computer? So everything here has a tier.

| Tier | Who can see it |
|---|---|
| `open` | any model, including one in the cloud |
| `local` | only a model running on your machine |
| `none` | no model at all |

The homepage has a small drawing of the idea, using the made-up sample data:

![The homepage's "Who can see what" switch, showing that a model in the cloud finds 2 of 7 sample things](docs/tiers.png)

The same server runs twice. One is for models in the cloud, and the other is for a model at home. Ask them both the same thing:

```
$ ./helios demo

  Ask about                 in the cloud    at home
  a note marked open        finds it        finds it
  a note about a person     .               finds it
  a private journal         .               .
  a bike pump manual        finds it        finds it
  an apartment lease        .               finds it
  a letter from a clinic    .               .
  what you spent            .               finds it
  how you slept             .               finds it
```

To the cloud, something hidden looks exactly like something that doesn't exist. And if you forget to tag something, it counts
as `local`.

A tool can't skip the rule, because everything it finds has to leave through [one small file](server/gate.py). That's the
part I'd read first.

## What's inside

```mermaid
flowchart LR
    notes["Notes<br/>(Markdown files)"] --> gate
    docs["Documents<br/>(Paperless)"] --> gate
    ledger["Media and spending<br/>(SQLite)"] --> gate
    health["Health<br/>(InfluxDB)"] --> gate
    gate{{"the gate"}}
    gate -->|open| cloud["A model in the cloud"]
    gate -->|open and local| home["A model at home"]
    ledger --> charts["Charts<br/>(Grafana)"]
    health --> charts
```

Some things are off until you want them: `./helios add ai` (a model that runs on your machine), `library` (Calibre),
`household` (Grocy), or `sync` (Syncthing).

## Make it yours

- **Notes:** put Markdown files in `data/notes`. An Obsidian vault works. Add `ai: open` to the top of any you'd share:
  ```
  ---
  ai: open
  ---
  ```
- **Documents:** drop PDFs in `data/consume`, or add them in Paperless. Tag them `ai-open`, `ai-local` or `ai-none`.
- **Films, spending, health:** put CSV files in `data/import` and run `./helios import`. [What columns?](server/import_csv.py)
- **The made-up data:** `./helios clear-samples` removes it.
- **Moving to a new machine:** `./helios backup` here, `./helios restore` there.

**Connect a model in the cloud.** Any app that speaks the [Model Context Protocol](https://modelcontextprotocol.io) can use it. In
Claude Code, on the same machine:

```bash
claude mcp add --transport http helios http://127.0.0.1:8091/mcp
```

**Connect a model at home.** Run `./helios add ai`, which needs about 20 GB of disk, and download a model when it tells you how.
Then open Chat from the homepage, make an account, and turn on the Helios tools in a new chat. On an NVIDIA card, see
[compose.gpu.yaml](compose.gpu.yaml). Without one it works, slowly.

**Reach it from your phone.** Install [Tailscale](https://tailscale.com), put this machine's Tailscale address in `.env` as
`HELIOS_BIND`, and run `./helios up` again.

**Add a tool.** Write a function that yields `Record`s, list it in [server.py](server/server.py), and give it a line in
[check.py](server/check.py). `./helios check` fails until you do.

## Before you trust it

- **Don't open these ports to the internet.** The servers for AI models don't ask for a password, and they expect to be somewhere
  private. They start out reachable only from the machine itself.
- **A tier covers the whole note, not what it's about.** If an open note mentions a private one, that mention is open too.
- **Tiers only apply to AI models.** Anyone who can log in to Paperless or Grafana sees everything there.
- **Keep the chat at home.** Open WebUI can see `local` records, so its cloud models are turned off. If you turn them on, those
  records can leave with them.
- **A backup holds every password.** Keep it somewhere safe.
- It's one student's project. I've tested it, and [here's how](docs/DESIGN.md), but nobody else has checked it.

## Related

- [Car DAQ](https://github.com/almondshawarma/car-daq) records my car's drives, and has a viewer to play them back.

If something here doesn't work, or you'd have done the tiers differently, I'd like to hear about it.

MIT licensed.

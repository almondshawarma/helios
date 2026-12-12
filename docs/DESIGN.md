# Design notes

Why this repo is shaped the way it is, and how each promise gets checked.

## Need

Someone who wants their own homelab should be able to start from a working one. They should also be able to let
an AI model help with their notes and documents, without every private thing becoming readable by a model running
on somebody else's computer.

## Requirements

| ID | The system shall… | Checked by |
|---|---|---|
| R1 | start its core services from a fresh clone with one command, with only Docker installed and no GPU | `test.yml`, on a new machine |
| R2 | be ready within 15 minutes of that command | `test.yml` time limit |
| R3 | never return a `local` or `none` record from the cloud-facing server, through any tool | `server/tests`, `./helios check` |
| R4 | never return a `none` record from either server | `server/tests`, `./helios check` |
| R5 | answer a request for a hidden record exactly as it answers a request for one that doesn't exist | `server/tests`, `./helios check` |
| R6 | refuse to return a tool's output when that output carries no tier | `server/tests` |
| R7 | treat a missing, misspelled or contradictory tier as private | `server/tests` |
| R8 | open its ports only to the machine itself until told otherwise | `./helios check` |
| R9 | ship no password, and make new ones on first start | `test.yml` |
| R10 | restore a backup into an empty install with the data unchanged | `test.yml` |

## Decisions

**A new, small repo instead of a cleaned copy of the real one.** Deleting private things from a copy means
remembering all of them. Copying in one file at a time means reading each one.

**Records carry a tier, and one gate checks it.** The other way is for each tool to check for itself. That's less
code, but it only takes one tool that forgets. Here a tool can only hand back `Record`s, each with a tier, and
[`gate.py`](../server/gate.py) drops the ones this server may not show. If a tool returns anything else, the gate refuses.

**List what's visible, never what's hidden.** A server that's missing its setting shows only `open` records. With a
list of hidden tiers, a missing setting would show everything.

**Untagged means `local`.** Somebody trying this for the first time hasn't tagged anything yet, so the safe guess is
that nothing is public. Set `HELIOS_DEFAULT_TIER=open` in `.env` to flip it.

**Every tool only reads.** It keeps the first version easy to reason about.

**Add-ons are off at first.** A local model needs a lot of disk and is slow without a GPU, so it's one command away
instead of part of the first start.

## What could go wrong

| Failure | What happens | What limits it |
|---|---|---|
| A new tool forgets about tiers | Private data reaches a cloud model | The gate refuses untiered output. `./helios check` fails on any tool it has no test for |
| A tool crashes on a private record | The error message could quote it | The gate logs the details and returns a fixed message |
| Someone opens the ports to the internet | Strangers can read what the servers show | Ports start on `127.0.0.1`. The README explains the risk |
| A web page in your browser calls the server | It could read `open` records | The server checks which host name it was called by |
| A backup file is copied somewhere careless | It holds every password and record | Only you can read it on disk. `./helios backup` says so |

## What this doesn't protect

- An `open` note that mentions a private one still shows that mention, including the title in a link.
- Anyone who can log in to Grafana or Paperless sees everything there. Tiers only apply to AI models.
- The gate can't help if you paste a private note into a chat yourself.

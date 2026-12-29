---
name: wrapped
description: "Makes a Spotify-Wrapped-style story of a person's year with AI tools, from the history already on their computer: Claude Code (terminal, desktop, and the extension inside Cursor or VS Code), Codex, Cursor, Grok, Gemini CLI, Antigravity, and AI chats opened in a browser. The result is one offline page in Hebrew with animation and music, and a card to share. Use when someone asks for a wrapped, 'my year with AI', 'Claude Wrapped', a year in review of their chats, 'WRAPPED לשיחות שלי', 'סיכום השנה שלי עם AI', or wants their Wrapped refreshed, restyled, or extended to another tool. Nothing is downloaded and nothing leaves the computer. Not for a live cost or token dashboard."
---

# Wrapped

A person's year with every AI tool on their computer, told as a story. Each message they sent is one dot, and the same dots rearrange on every slide. Agents they never typed to are counted apart.

## Run it

```bash
python3 <this folder>/scripts/wrapped.py --name "<first name, in Hebrew if they write Hebrew>"
```

It takes about half a minute for 25 GB, uses only the Python standard library (3.10 or newer), reads history without changing it, and makes no request. It prints the page's path, then the paths of the card images, and opens the page.

| Option | What it does |
|---|---|
| `--year 2025` | another year. Default: this year, or last year in January and February |
| `--out FOLDER` | where to write. Default: `Wrapped <year>` on the desktop |
| `--no-web` | do not count chats from browser history (only counts and dates are read, never titles) |
| `--hide-projects` | leave project names out |
| `--hide-words` | leave out the short messages they sent often |
| `--no-open` | do not open the page |
| `--demo` | a made-up year, for trying a change without anyone's history |

Ask nothing before running. If the first name is unknown, leave `--name` out.

## Before handing it over

Skip this part, and say nothing about missing history, after `--demo`: that year is invented, its gaps too.

1. **Read the log.** `could not read` names a source that failed. Fix it or tell the person which tool is missing.
2. **Check one number another way.** `wrapped-<year>-numbers.json` next to the page has everything the slides say. This counts what a person typed in Claude Code, without this skill's code:
   ```bash
   grep -rhoE --include='*.jsonl' --exclude-dir=subagents '"origin":\{"kind":"human"' ~/.claude/projects | wc -l
   ```
   Expect the same size. It is often higher, because a resumed chat holds copies, and can be lower, because old versions named no origin and the saved counts keep chats that were deleted since. Do not count rows of `"type":"user"`: most of them are tool results. When a number looks wrong, read [references/sources.md](references/sources.md) before changing code.
3. **Ask what is missing.** Name the tools that were found. If the person says they used another one, or much more, believe them and look for it: the last part of `references/sources.md` says how.
4. **Look at every slide**, wide, small and on a phone:
   ```bash
   node <this folder>/scripts/look.mjs "<page.html>" <folder for pictures> --size 1440x900,1024x600,390x844
   ```
   It needs Node 22 and a Chromium browser that is already installed, and it prints any error the page threw. Look for a label that is cut off or covers another, an empty area, and a sentence that is not true for this person.

## What to tell them

- Their three most surprising numbers and the page's path. The left arrow or a tap moves on, the right arrow goes back, space pauses, M turns the music off.
- When the command said the year is very little for a story, say so, and do not present it as a full one.
- **What is missing, in plain words.** `coverage` in the numbers file has it: `lost` is chats in Claude Code's own list whose text is gone (they are not in any total), `daysOnly` is days without a readable message, `failed` is tools that could not be read. When `lost` is above zero every total is "at least".
- **If Claude Code is deleting chats** (`lost` above zero, and no `cleanupPeriodDays` in `~/.claude/settings.json`): by default it removes any chat that nobody touched for 30 days, every day. Offer to set `"cleanupPeriodDays": 3650`. Change it only when they say yes.
- **Before they share the page:** it shows project names and the short messages they sent most. Say which ones, and offer `--hide-projects` and `--hide-words`. The card has no project names, money or message text.
- That counts, without any message text beyond those short ones, are kept in `~/.local/share/wrapped`, so the year stays whole when a tool deletes chats.

## What counts

- **A message** is something a person sent. Tool results, alerts, messages between agents, scheduled runs and briefs written by a script are not messages. A chat that was resumed into a new file is one chat.
- **An agent** is a session nobody typed in: a subagent, `codex exec`, a headless run. It is working while its log keeps moving; a pause above 10 minutes is not work. A chat the person typed in is never counted as an agent, also while it works alone.
- **Money** is the vendor's list price for each call, once per call. Grok's files hold their own cost. A model without a published price is left out and listed under `unpriced`. The total is rounded down.
- **A day** starts at 06:00, so a message at 02:00 belongs to the evening before.
- Never estimate to fill a gap, never add a slide whose number cannot be traced to a file, and never compare the person with other people: there is no data for that here.

## Changing it

| File | Job |
|---|---|
| `scripts/scan.py` | one reader for each tool. All of them return the same small records |
| `scripts/words.py` | what is kept of a message: its length, and the words only if that is all there was and there are three or fewer |
| `scripts/report.py` | every number, and the title of the year |
| `scripts/prices.json` | list prices and the day they were checked. Refresh from the two official pages in it before a new year |
| `assets/story.js`, `story.css`, `story.html` | the slides, the dots, the card |
| `assets/scenes-*.js`, `sound.js` | agent scenes on canvas, and the music |
| `scripts/page.py`, `wrapped.py` | one HTML file; the command |

- **A new tool:** write one reader and one jobs function in `scan.py`, add its name in `report.py`, add its traps to the pretend home in `tests/test_wrapped.py`, and describe it in [references/sources.md](references/sources.md).
- **A new slide or look:** read [references/story.md](references/story.md) first.
- **After any change:** `python3 tests/test_wrapped.py`, then `--demo`, then look at every slide. When a reader returns something else than before, also raise `VERSION` in `wrapped.py`: saved counts of another version are set aside, because wrong rows would otherwise stay in the year.

Counts are saved in `~/.local/share/wrapped/<year>.json.gz` (readable by the owner only) and merged with each new run, so a chat that is deleted later stays in the year. It holds times, counts, models, project names, and messages of up to three words that were sent five times or more in that year. A file it cannot read is set aside, never overwritten.

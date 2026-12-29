# wrapped

Your year with AI tools, told as a story. Like Spotify Wrapped, but made from the history that Claude Code, Codex, Cursor and other tools already keep on your computer.

![Twelve slides of a made-up year](docs/story.png)

*The pictures show a made-up year. The story itself is in Hebrew, right to left.*

Every message you sent is one dot. The same dots rearrange on every slide: a year, a clock, the thing you typed most, one very long chat. Then the agents arrive, as dots too.

You get one HTML file that works offline, with animation and generated music, and a card to share.

**בעברית:** הסיפור של השנה שלך עם כלי AI, מתוך ההיסטוריה שכבר שמורה במחשב. הכל רץ מקומית ושום דבר לא נשלח. מתקינים כמו שכתוב למטה, פותחים שיחה חדשה ב-Claude Code ומבקשים "תעשה לי wrapped".

## Use it

You need Python 3.10 or newer. There is nothing else to install and no API key.

**As a Claude Code skill**

```bash
git clone https://github.com/orgadnoam85/wrapped ~/.claude/skills/wrapped
```

Open a new chat and ask for "my wrapped".

**On its own**

```bash
git clone https://github.com/orgadnoam85/wrapped
python3 wrapped/scripts/wrapped.py --name Dana
```

Add `--demo` to see a made-up year first.

| Option | What it does |
|---|---|
| `--year 2025` | another year |
| `--out FOLDER` | where to write. Default: `Wrapped <year>` on the desktop |
| `--hide-projects` | leave project names out |
| `--hide-words` | leave out the short messages you send often |
| `--no-web` | do not count chats from browser history |
| `--no-open` | do not open the page |

The card images are made with Chrome, Chromium, Brave or Edge if one is installed. Without one, the last slide can still save them.

## What it reads

| Tool | What it finds |
|---|---|
| Claude Code, also inside Cursor and VS Code | messages, chats, agents, models, cost at list prices |
| Codex | messages, chats, agents, models, cost at list prices |
| Cursor | messages, chats, agents, models |
| Grok | messages, chats, agents, and the cost it saved itself |
| Gemini CLI | messages, chats, models |
| Antigravity | chats and days only, because the messages are encrypted |
| ChatGPT, Claude, Gemini, Grok, Perplexity, T3 Chat and DeepSeek on the web | which chats were opened and when, from about 90 days of browser history |

## Privacy

- It makes no network request, and the page has a content policy that blocks every request.
- History is opened for reading only.
- A message is read for its length and then dropped. The exception is a message of up to three words that you sent at least five times: it can appear in the story.
- The page shows project names. The card has no project names, money or message text.
- Counts are kept in `~/.local/share/wrapped`, readable only by you, so the year stays whole when a tool deletes old chats.

## Is the number right?

Most of the work went into this. Tool results, alerts, briefs written by scripts and copies in resumed chats look like messages and are not. Every trap that was found is written down in [references/sources.md](references/sources.md) and has a test.

- An agent is a session nobody typed in. It counts as working while its log keeps moving, and a pause above 10 minutes does not count.
- Cost is what the calls would cost at API list prices, as of 29 December 2026. It is not what you paid.
- When part of the history is gone, the story says "at least".

## Limits

- Claude Code deletes chats that nobody touched for 30 days, unless you set `cleanupPeriodDays` in `~/.claude/settings.json`. What is gone cannot be counted.
- Built and tested on Linux. The Mac folders are in the code but have not been tried on a real Mac. Windows is not supported.
- Hebrew only for now. The texts are in `assets/story.js`.

## Development

```bash
python3 tests/test_wrapped.py
python3 tests/test_traps.py
python3 scripts/wrapped.py --demo --no-open --out demo
node scripts/look.mjs "demo/wrapped-2026.html" pictures --size 1440x900,390x844
```

The last command needs Node 22 and an installed Chromium browser. It photographs every slide and prints any error the page threw. To add a slide, start with [references/story.md](references/story.md).

## Credits

The idea of one fact on one flat colour, and several counting rules, are adapted from T3 Code Wrapped 2026 (MIT). The font is IBM Plex Sans Hebrew (SIL Open Font License). Both notices are in [NOTICE.md](NOTICE.md).

An unofficial project, not affiliated with Spotify or with any of the tools it reads.

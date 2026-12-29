# Where each tool keeps its history

Checked on Linux in December 2026, on a large real history. "Trap" is something that made a number wrong until it was handled. All of them are in the pretend home of `tests/test_wrapped.py`.

## Claude Code

The terminal, the desktop app and **the extension inside Cursor or VS Code** all write to the same place, so extension chats are not in Cursor's own database.

| Where | What |
|---|---|
| `~/.claude/projects/<folder>/<session>.jsonl` | a chat |
| `…/<session>/subagents/agent-*.jsonl`, also under `workflows/` | agents the chat started. `journal.jsonl` there is not an agent |
| `~/.claude/history.jsonl` | messages typed in a terminal |
| `~/.claude/stats-cache.json` | a summary for each day, with models. Outlives the chats. Its days are calendar days, so a date whose messages are still here is not taken from it |
| `<editor>/User/globalStorage/state.vscdb`, key `Anthropic.claude-code` | the extension's list of archived chats (`hiddenSessionIds`) and open tabs. Names chats that no longer exist |

- **Trap: deletion.** A chat nobody touched for 30 days is deleted, unless `cleanupPeriodDays` is set. The extension's list still has its id. Those are `lost`. They are shown beside the total and never added to it: that list also has chats that scripts started, and an id alone does not tell which. They belong to a year only when `firstStartTime` in `~/.claude.json` falls in it. Otherwise they are `undated`.
- **Trap: who wrote it.** Rows of type `user` also hold tool results, task alerts and messages from other agents. Newer versions say so in `origin.kind`; only `human` counts. A message sent while Claude was working is an `attachment` row of type `queued_command`.
- **Trap: scripts that look like the editor.** `claude -p` started from inside the editor inherits its name (`entrypoint`). Such a chat has no human origin and `promptSource: "sdk"`, so it is an agent.
- **Trap: resumed chats.** A resume copies old rows into a new file with new ids and the same times, to the millisecond. Same text at the same instant means one message, and the two files are one chat. A wider window is wrong: people send "?" in two chats within seconds.
- **Trap: double billing.** One answer is written once for each block, with the same `message.id`. Count an id once, with its largest output. `stats-cache.json` does not do this, so its token numbers are about twice the real ones: use it for days and models only.
- **Trap: advisors.** A second model asked for advice is billed inside `usage.iterations` as `advisor_message` and is not in the row's own totals.

## Codex

`~/.codex/sessions/<y>/<m>/<d>/*.jsonl` and `archived_sessions/`. The first line says who started it: `codex_exec` or a `subagent` source is an agent; `codex_vscode`, `codex-tui` and the desktop app are a person.

- **Trap: two meters.** Each call is written as `token_usage_record` and again as `token_count`. Use the records; use the counts only for old versions that have no records, and skip a count that repeats the last one.
- **Trap: wrappers.** In an editor the message starts with `# Context from my IDE setup:`; the person's words come after `## My request:` (older: `## My request for Codex:`).
- Above 272,000 input tokens the whole call costs more.

## Cursor

`<config>/Cursor/User/globalStorage/state.vscdb`, table `cursorDiskKV`. `composerData:<chat>` is a chat, `bubbleId:<chat>:<id>` a message: type 1 is the person, type 2 the model.

- **Trap: empty chats.** Most `composerData` rows are drafts Cursor made when a window opened. Count chats that have a message.
- **Trap: restored chats.** When Cursor restores a chat it gives many old messages the moment of the restore. Different messages in one second are real, so nothing is dropped for being close together.
- **Trap: subagents** have `subagentInfo`, or `isSubagent` in `composerHeaders`.
- Each workspace keeps its last messages under `aiService.generations`. Nearly all repeat the chats, a few come from chats that are gone.
- **Trap: briefs.** Those workspace messages also hold what Cursor sent to its agents, dozens of times. Messages of a subagent's chat, and those marked `isSimulatedMsg`, are `briefs`: a workspace message that equals one was not typed.
- `~/.config/cursor/chats/*/*/store.db` is the command-line agent, usually started by scripts.
- Cost stays on Cursor's servers. It is not in the money slide.

## Grok

`~/.grok/sessions/<folder>/<session>/`. `summary.json` (who and when), `events.jsonl` (when it worked), `usage.json` (tokens, and the cost in ticks of 1/10,000,000,000 dollar). `updates.jsonl` is huge and is opened only for chats that are not `headless`.

- **Trap: alerts.** In a typed chat, monitor events arrive as user messages.
- A session with one long brief and nothing after it was started by a script.

## Gemini CLI and Antigravity

- Gemini CLI: `~/.gemini/tmp/*/logs.json` and `chats/*.json`, which repeat each other a few seconds apart.
- Antigravity chats are encrypted. The editor's `state.vscdb`, key `antigravityUnifiedStateSync.trajectorySummaries`, has each chat's id and three times (protobuf inside base64, twice). That gives chats and days, not messages.

## Chats on websites

The browser's `History` file gives which chats were opened and on which days, for about the last 90 days. ChatGPT's `/c/local-…` addresses are drafts of a chat that gets its real address a moment later. For the messages themselves the person has to export their data: ChatGPT and Claude both offer it under their privacy settings. There is no reader for those exports yet.

## Reading a database that is in use

`db()` in `scan.py` never creates or repairs a file next to the original. A database with a live write-ahead log and its app running is opened read-only, one with a half-written transaction or a log its app left behind is read from a copy, and any other is opened as unchangeable.

## Looking for something that is missing

1. Search the whole disk for `.jsonl` files whose first lines have `"sessionId"`, `"session_meta"` or `"role":"user"`, and for `state.vscdb` files.
2. List the folders that begin with a dot in the home folder, `~/.config` and `~/.local/share`, and look for a tool that has no reader.
3. A tool with a list of chats and no text still gives chats and days. Use `chats` or `lost`, never a guess.

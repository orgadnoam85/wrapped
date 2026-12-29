"""Reads every AI tool's local history, read-only, and returns times, counts and models.

Each reader yields the same small records, so report.py never needs to know a tool's format:
  prompts  what the person sent       {at, tool, chat, model, words, said, project, id, text, head, queued?, spare?}
  briefs   what was sent to an agent  {tool, head}
  runs     a log that kept moving     {a, b, tool, chat, model, kind: chat|agent}
  agents   a session nobody typed in  {at, tool, chat, model, project}
  spawns   one model started another  {at, id, parent | giver, to, tool, kind: task|advice}
  models   a chat changed model       (chat, at, model)
  usage    one billed model call      {id, at, tool, model, tok, usd?, fast}
  notes    a message agents sent      {at, kind: report|peer}
  days     a day known only by date   {day, tool, models}
  chats    a chat known only by times {chat, tool, times, web?}
  lost     a chat whose text is gone  {chat, tool, since}
  failed   a source nobody could read {source, error, path}
A message is read in memory for its length, then thrown away. `text` and `head` are hashes that find repeats, and `said`
holds the message itself only when it is three words or fewer.
"""
import base64, collections, glob, hashlib, json, os, re, shutil, sqlite3, tempfile, time
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import date, datetime
from urllib.parse import quote, unquote

from words import facts, own_text

GAP = 10 * 60_000          # a log quiet for longer than this was not working
CHUNK = 160 << 20          # a transcript larger than this is read in parts
KINDS = ('prompts', 'briefs', 'runs', 'agents', 'spawns', 'models', 'usage', 'notes', 'days', 'chats', 'lost')
EDITORS = ('Cursor', 'Code', 'Code - Insiders', 'VSCodium', 'Windsurf', 'Antigravity', 'Kiro', 'Trae')
BAD_ROW = (TypeError, ValueError, AttributeError, KeyError, IndexError, OverflowError)      # one impossible row loses only itself

h64 = lambda s: int.from_bytes(hashlib.blake2b(str(s).encode('utf-8', 'replace'), digest_size=8).digest(), 'big')
blank = lambda: {k: [] for k in KINDS + ('failed',)}


def message(at, tool, chat, text, home, cwd=None, model=None, id=None, **more):
    """`text` finds the same message elsewhere, `head` finds it even when the other place cut it or changed its spaces."""
    text = text.encode('utf-8', 'replace').decode(); bare = re.sub(r'\W+', '', text)[:60]
    return dict(at=at, tool=tool, chat=chat, model=model, id=h64((tool, id)), text=h64(' '.join(text.split())), head=h64(bare or text), project=project_of(cwd, home), **facts(text), **more)


def ms(v):
    """Milliseconds from an ISO string, seconds or milliseconds. None when it is not a time."""
    if isinstance(v, bool) or v is None: return None
    if isinstance(v, (int, float)): return int(v if v > 1e11 else v * 1000)
    s = str(v)
    if len(s) == 24 and s[19] == '.' and s[23] == 'Z':        # nearly every row, so it gets a short way
        try: return int(datetime.fromisoformat(s[:19] + '+00:00').timestamp()) * 1000 + int(s[20:23])
        except ValueError: return None
    part = re.match(r'(\d{4}-\d\d-\d\d[T ]\d\d:\d\d:\d\d)(\.\d+)?(Z|[+-]\d\d:\d\d)?$', s)
    if not part: return None
    try: whole = datetime.fromisoformat(part[1] + ('+00:00' if part[3] in (None, 'Z') else part[3]))
    except ValueError: return None
    return int(whole.timestamp()) * 1000 + int(float(part[2] or 0) * 1000 + 1e-6)


def n(v): return int(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and 0 <= v < 1e15 else 0


def loads(line):
    try: return json.loads(line)
    except ValueError: return None


def lines(path):
    with open(path, 'rb') as f: yield from f


def read_json(path):
    with open(path, encoding='utf-8') as f: return json.load(f)


def size(path):
    try: return os.path.getsize(path)
    except OSError: return None


def find(root, pattern): return glob.glob(glob.escape(root) + pattern, recursive=True)


def fail(out, source, error, path): out['failed'].append(dict(source=source, error=type(error).__name__, path=str(path)))


def db(path):
    """Opens SQLite without creating or changing a file beside it. Rows still in a write-ahead log are read too."""
    log, uri = size(path + '-wal'), 'file:' + quote(path) + '?mode=ro'
    if os.path.getsize(path) == 0: raise sqlite3.DatabaseError('empty file')
    if size(path + '-journal'): con = in_memory(path)                                                     # something is being written: the copy undoes the unfinished part
    elif log and os.path.exists(path + '-shm'): con = sqlite3.connect(uri, uri=True, timeout=10)          # its app is running
    elif log and os.path.getsize(path) + log < 300 << 20: con = in_memory(path)                         # its app crashed: opening it here would repair it there
    else: con = sqlite3.connect(uri + '&immutable=1', uri=True)
    con.text_factory = lambda b: b.decode('utf-8', 'replace')
    return con


def in_memory(path):
    with tempfile.TemporaryDirectory() as t:
        for end in ('', '-wal', '-journal'):
            if os.path.exists(path + end): shutil.copyfile(path + end, f'{t}/db{end}')
        disk, con = sqlite3.connect(f'{t}/db'), sqlite3.connect(':memory:'); disk.backup(con); disk.close()
    return con


def ask(path, sql, args=()):
    """All rows, or the reason there are none. A browser may be writing the file at this moment, so one failure is tried again on a copy."""
    try:
        con = db(path)
        try: return con.execute(sql, args).fetchall()
        finally: con.close()
    except sqlite3.DatabaseError:
        if not 0 < (size(path) or 0) < 300 << 20 or size(path + '-wal'): raise
        with tempfile.TemporaryDirectory() as t:
            con = sqlite3.connect(shutil.copyfile(path, t + '/db')); con.text_factory = lambda b: b.decode('utf-8', 'replace')
            try: return con.execute(sql, args).fetchall()
            finally: con.close()


def missing(e): return isinstance(e, sqlite3.OperationalError) and 'no such' in str(e)       # an old or unused database, not a broken one


def tool_home(home, variable, folder):
    """A variable can move a tool's folder, but only for the person who runs this."""
    moved = os.environ.get(variable)
    return moved if moved and home == os.path.expanduser('~') else home + folder


def user_dirs(home, *names):
    """Where editors built on VS Code keep their data, on Linux and on a Mac."""
    return [d for name in names or EDITORS for d in (f'{home}/.config/{name}/User', f'{home}/Library/Application Support/{name}/User') if os.path.isdir(d)]


def project_of(cwd, home):
    """The first folder that means something: ~/Documents/garden/copy-3 is 'garden'."""
    if not isinstance(cwd, str) or not cwd.startswith(home + '/'): return None
    parts = [p for p in cwd[len(home):].split('/') if p]
    while parts and parts[0] in ('Documents', 'Desktop', 'Downloads', 'Projects', 'projects', 'code', 'src', 'dev', 'repos', 'git'): parts.pop(0)
    return parts[0] if parts and not parts[0].startswith('.') else None


class Runs:
    """Turns the times in one log into the stretches it was working: [from, to, a person started it]."""
    def __init__(self): self.list = []
    def add(self, t, fresh=False):
        """fresh: a person just wrote, so the wait before it was theirs, not the agent's."""
        last = self.list[-1] if self.list else None
        if fresh or not last or not last[0] - GAP <= t <= last[1] + GAP: self.list.append([t, t, fresh])
        elif t > last[1]: last[1] = t
        elif t < last[0]: last[0] = t
    def join(self, more):
        """Goes on with the stretches of the next part of the same log."""
        for a, b, fresh in more:
            last = self.list[-1] if self.list else None
            if last and not fresh and last[0] - GAP <= a <= last[1] + GAP: last[0], last[1] = min(last[0], a), max(last[1], b)
            else: self.list.append([a, b, fresh])
    def done(self): return [(a, b) for a, b, _ in self.list if b > a]


# ───────────── Claude Code: the terminal, the desktop app, and the extension inside Cursor or VS Code ─────────────
CLAUDE_NOISE = ('This session is being continued', '[Request interrupted', 'Caveat:', '<local-command', '<task-notification', '<bash-', '<user-memory', '<command-message', '[SYSTEM NOTIFICATION')

def claude_prompt(o):
    """(text, author) of a message in this row, or None when a tool or the app wrote it. Old versions name no author."""
    if o.get('type') == 'attachment':          # sent while Claude was working
        a = o.get('attachment') or {}
        if a.get('type') != 'queued_command' or a.get('commandMode') not in (None, 'prompt') or a.get('isMeta'): return None
        origin, c = a.get('origin'), a.get('prompt')
    else:
        if o.get('isMeta') or o.get('isSidechain') or o.get('isCompactSummary') or o.get('isVisibleInTranscriptOnly') or o.get('promptSource') == 'system': return None
        origin, c = o.get('origin'), (o.get('message') or {}).get('content')
    author = (origin or {}).get('kind')
    if author not in (None, 'human'): return None
    image = False
    if isinstance(c, list):
        c = [b for b in c if isinstance(b, dict)]
        if any(b.get('type') == 'tool_result' for b in c): return None
        image = any(b.get('type') == 'image' for b in c)
        c = '\n'.join(b.get('text') or '' for b in c if b.get('type') == 'text')
    if not isinstance(c, str): return None
    if '<command-name>' in c:                  # '/model opus' is a setting, '/loop check the build' is a message
        a = re.search(r'<command-args>(.*?)</command-args>', c, re.S)
        return (a.group(1).strip(), author) if a and len(a.group(1).split()) >= 3 else None
    t = own_text(c)
    if t.startswith(CLAUDE_NOISE) or not (t or image): return None
    return t, author


def claude_tokens(u):
    """(input, cache read, cache write 5m, cache write 1h, output)"""
    detail = u.get('cache_creation') if isinstance(u.get('cache_creation'), dict) else {}
    hour = n(detail.get('ephemeral_1h_input_tokens'))
    return n(u.get('input_tokens')), n(u.get('cache_read_input_tokens')), max(n(detail.get('ephemeral_5m_input_tokens')), n(u.get('cache_creation_input_tokens')) - hour), hour, n(u.get('output_tokens'))


def read_claude(path, home, start=0, end=None):
    """One part of a transcript. join_claude puts the parts together, because only the whole says who was typing."""
    sub, sid = '/subagents/' in path, os.path.basename(path)[:-6]
    chat, runs, out = 'claude:' + sid, Runs(), blank()
    part = dict(path=path, start=start, sub=sub, found=[], script=False, entry=None, cwd=None, first=None, models=collections.Counter(), out=out)
    end = os.path.getsize(path) if end is None else end; model = None

    def row(o):
        nonlocal model
        t, kind = ms(o.get('timestamp')), o.get('type')
        if not t: return
        part['entry'] = part['entry'] or o.get('entrypoint'); part['cwd'] = part['cwd'] or o.get('cwd')
        if kind == 'user' and not sub:
            by = (o.get('origin') or {}).get('kind')
            if by in ('task-notification', 'peer', 'coordinator'): out['notes'].append(dict(at=t, kind='report' if by == 'task-notification' else 'peer'))
            if by is None and o.get('promptSource') == 'sdk': part['script'] = True
        said = claude_prompt(o) if not sub and kind in ('user', 'attachment') else None
        if kind in ('user', 'assistant') or said: part['first'] = min(part['first'] or t, t); runs.add(t, fresh=bool(said))
        if said: part['found'].append((said[1], o.get('promptSource') == 'sdk', message(t, 'claude', chat, said[0], home, part['cwd'], id=o.get('uuid') or (sid, t), queued=kind == 'attachment'))); return
        if kind != 'assistant': return
        m = o.get('message') or {}
        if not isinstance(m.get('model'), str) or m['model'] == '<synthetic>': return
        if m['model'] != model: model = m['model']; out['models'].append((chat, t, model))
        part['models'][model] += 1
        u, mid = m.get('usage') or {}, m.get('id') or o.get('uuid') or (sid, t)
        out['usage'].append(dict(id=h64(('claude', mid)), at=t, tool='claude', model=model, tok=claude_tokens(u), fast=u.get('speed') == 'fast'))
        # A second model asked for advice in the middle of an answer is billed beside it, not inside it.
        for i, x in enumerate(u.get('iterations') or []):
            if x.get('type') != 'advisor_message' or not isinstance(x.get('model'), str): continue
            out['usage'].append(dict(id=h64(('claude', mid, i)), at=t, tool='claude', model=x['model'], tok=claude_tokens(x), fast=False))
            out['spawns'].append(dict(at=t, id=h64((mid, i)), giver=model, to=x['model'], tool='claude', kind='advice'))

    with open(path, 'rb') as f:
        if start: f.seek(start - 1); f.readline()   # a part begins at the first line that starts in it
        while f.tell() <= end:
            line = f.readline()
            if not line: break
            o = loads(line) if b'"timestamp"' in line else None
            try: row(o) if isinstance(o, dict) else None
            except BAD_ROW: continue
    part['runs'] = runs.list
    return dict(blank(), claude=[part])


def join_claude(parts, home):
    parts.sort(key=lambda p: p['start']); head, runs, out = parts[0], Runs(), blank(); models, found = collections.Counter(), []
    for p in parts:
        runs.join(p['runs']); models.update(p['models']); found += p['found']
        for k in ('usage', 'spawns', 'notes', 'models'): out[k] += p['out'][k]
    out['models'] = [m for i, m in enumerate(out['models']) if not i or m[2] != out['models'][i - 1][2]]
    chat, cwd, sub = 'claude:' + os.path.basename(head['path'])[:-6], next((p['cwd'] for p in parts if p['cwd']), None), head['sub']
    # Newer versions say who wrote each message. After the first signed one, a message without an author came from a script.
    signed = min((m['at'] for author, _, m in found if author), default=None)
    agent = sub or next((p['entry'] for p in parts if p['entry']), None) == 'sdk-cli' or (signed is None and any(p['script'] for p in parts))
    if not agent: out['prompts'] = [dict(m, project=project_of(cwd, home)) for author, script, m in found if author or signed is None or (m['at'] < signed and not script)]
    main, first = max(models, key=lambda m: (models[m], m), default=None), min((p['first'] for p in parts if p['first']), default=None)
    out['runs'] = [dict(a=a, b=b, tool='claude', chat=chat, model=main, kind='agent' if agent else 'chat') for a, b in runs.done()]
    if agent and first:
        out['agents'].append(dict(at=first, tool='claude', chat=chat, model=main, project=project_of(cwd, home)))
        if sub: out['spawns'].append(dict(at=first, id=h64(chat), parent='claude:' + head['path'].split('/subagents/')[0].rsplit('/', 1)[1], to=main, tool='claude', kind='task'))
    return out


def claude_jobs(home):
    root = tool_home(home, 'CLAUDE_CONFIG_DIR', '/.claude')
    for d, _, names in os.walk(root + '/projects'):
        for name in names:
            p = os.path.join(d, name)
            if not name.endswith('.jsonl') or os.path.islink(p) or ('/subagents' in d and not name.startswith('agent-')): continue
            total = size(p)
            for s in range(0, max(total, 1), CHUNK) if total is not None else (): yield min(CHUNK, total - s), read_claude, (p, home, s, s + CHUNK - 1)
    yield 1, read_claude_extra, (root, home)


def read_claude_extra(root, home):
    """What outlives a deleted chat. Claude Code deletes any chat nobody touched for 30 days."""
    out, here = blank(), {os.path.basename(p)[:-6] for p in find(root, '/projects/*/*.jsonl')}
    def terminal(o):                           # messages typed in a terminal
        text, t = own_text(str(o.get('display') or '')), ms(o.get('timestamp'))
        if text.startswith('/'): text = ' '.join(text.split()[1:]) if len(text.split()) > 3 else ''        # as in the transcript: a command counts by what was asked of it
        if t and text: out['prompts'].append(message(t, 'claude', f"claude:{o.get('sessionId')}", text, home, o.get('project'), id=('history', t, text), spare='history', cut=bool(re.search(r'\[(Pasted text|Image)', text))))
    try:
        for line in lines(root + '/history.jsonl'):
            try: terminal(loads(line) or {})
            except BAD_ROW: continue
    except FileNotFoundError: pass
    except OSError as e: fail(out, 'Claude Code', e, root + '/history.jsonl')
    try:                                       # which days it was used
        stats = read_json(root + '/stats-cache.json'); models = {}
        for d in stats.get('dailyModelTokens') or []:
            try: models[d['date']] = sorted(d['tokensByModel'], key=lambda m: -d['tokensByModel'][m])
            except BAD_ROW: continue
        for d in stats.get('dailyActivity') or []:
            try: out['days'].append(dict(day=date.fromisoformat(d['date']).isoformat(), tool='claude', models=models.get(d['date'], []))) if n(d.get('messageCount')) else None
            except BAD_ROW: continue
    except FileNotFoundError: pass
    except (OSError, ValueError, AttributeError) as e: fail(out, 'Claude Code', e, root + '/stats-cache.json')
    since = None                               # when Claude Code was first used here, which dates the chats that are gone
    for p in (home + '/.claude.json', root + '/.claude.json'):
        try: since = since or ms(read_json(p).get('firstStartTime'))
        except (OSError, ValueError, AttributeError): continue
    known = set()                              # the extension's own list of chats: archived ones and open tabs
    for user in user_dirs(home):
        for p in [user + '/globalStorage/state.vscdb'] + find(user, '/workspaceStorage/*/state.vscdb'):
            if not size(p): continue
            try: rows = ask(p, "select value from ItemTable where key='Anthropic.claude-code'")
            except (sqlite3.Error, OSError) as e: None if missing(e) else fail(out, 'Claude Code', e, p); continue
            o = loads(rows[0][0]) if rows else None
            if not isinstance(o, dict): continue
            known.update(x for x in o.get('hiddenSessionIds') or [] if isinstance(x, str))
            known.update(x.get('sessionId') for x in o.get('panelTabSessions') or [] if isinstance(x, dict))
    out['lost'] = [dict(chat='claude:' + x, tool='claude', since=since) for x in sorted(x for x in known if isinstance(x, str) and x not in here)]
    return out


# ───────────── Codex ─────────────
CODEX_ROW = re.compile(rb'\{"timestamp":"([^"]+)",(?:"ordinal":\d+,)?"type":"(\w+)"(?:,"payload":\{"type":"(\w+)")?')
CODEX_READ = {b'session_meta', b'turn_context', b'token_usage_record', b'token_count', b'user_message', b'item_completed'}

def read_codex(path, home):
    out, meta, model, last_total = blank(), {}, None, None
    times, typed, records, counts, changes, models = [], [], [], [], [], collections.Counter()

    def row(line):
        nonlocal meta, model, last_total
        quick = CODEX_ROW.match(line)          # most rows only matter for their time, so they are not parsed
        dull = quick and (quick[3] not in CODEX_READ if quick[3] else quick[2] not in CODEX_READ and quick[2] != b'event_msg') or quick and quick[3] == b'item_completed' and b'"UserMessage"' not in line
        if dull:
            t = ms(quick[1].decode()) if line.rstrip().endswith(b'}') else None; times.append(t) if t else None; return
        o = loads(line)
        if not isinstance(o, dict): return
        t, kind, p = ms(o.get('timestamp')), o.get('type'), o.get('payload') or {}
        if not t: return
        if kind == 'session_meta': meta = meta or p; return
        if kind == 'turn_context':
            if isinstance(p.get('model'), str) and p['model'] != model: model = p['model']; changes.append((t, model))
        elif kind == 'token_usage_record' and isinstance(p.get('usage'), dict): records.append((p.get('response_id'), t, model, p['usage'])); models[model] += 1
        elif kind == 'event_msg' and p.get('type') == 'token_count':
            i = p.get('info') or {}; total = n((i.get('total_token_usage') or {}).get('total_tokens'))
            if total and total != last_total: last_total = total; counts.append((total, t, model, i.get('last_token_usage') or {})); models[model] += 1
        elif kind == 'event_msg' and (p.get('type') == 'user_message' or (p.get('item') or {}).get('type') == 'UserMessage'):
            item = p.get('item') or {}; text = own_text(p.get('message') if p.get('type') == 'user_message' else '\n'.join(c.get('text') or '' for c in item.get('content') or []))
            if text and not text.startswith(('<environment', '<user_instructions', '<permissions', '<turn_aborted')): typed.append((t, model, text, item.get('client_id'))); return
        times.append(t)

    for line in lines(path):
        try: row(line)
        except BAD_ROW: continue
    if not meta: return out
    sid, source, cwd = str(meta.get('id')), meta.get('source'), meta.get('cwd'); chat = 'codex:' + sid
    agent = isinstance(source, dict) or meta.get('originator') == 'codex_exec'
    main = max((m for m in models if m), key=lambda m: (models[m], m), default=model)
    # Newer versions write each call twice, as a record with an id and as a running count. The counts only matter before the first record.
    start = min((t for _, t, _, _ in records), default=None)
    early = [c for c in counts if start is None or c[1] < start - 5000]            # both are written in the same moment
    for key, t, m, u in [(('response', r or (sid, t)), t, m, u) for r, t, m, u in records] + [((sid, total), t, m, u) for total, t, m, u in early]:
        cached, write = n(u.get('cached_input_tokens')), n(u.get('cache_write_input_tokens'))
        out['usage'].append(dict(id=h64(('codex', key)), at=t, tool='codex', model=m, tok=(max(0, n(u.get('input_tokens')) - cached - write), cached, write, 0, n(u.get('output_tokens'))), fast=False))
    runs = Runs()
    if agent: times += [t for t, _, _, _ in typed]
    else: out['prompts'] = [message(t, 'codex', chat, text, home, cwd, m, id=client or (sid, t, text)) for t, m, text, client in typed]
    for t, fresh in sorted([(t, False) for t in times] + ([] if agent else [(t, True) for t, _, _, _ in typed])): runs.add(t, fresh)
    out['runs'] = [dict(a=a, b=b, tool='codex', chat=chat, model=main, kind='agent' if agent else 'chat') for a, b in runs.done()]
    first = min(times, default=ms(meta.get('timestamp')))
    out['models'] = [(chat, t, m) for t, m in changes]
    if agent and first:
        out['agents'].append(dict(at=first, tool='codex', chat=chat, model=main, project=project_of(cwd, home)))
        if isinstance(source, dict):
            spawn = (source.get('subagent') or {}).get('thread_spawn') if isinstance(source.get('subagent'), dict) else None
            out['spawns'].append(dict(at=first, id=h64(chat), parent=f"codex:{(spawn or {}).get('parent_thread_id')}", to=main, tool='codex', kind='task'))
    return out


def codex_jobs(home):
    root, seen = tool_home(home, 'CODEX_HOME', '/.codex'), set()
    for p in find(root, '/sessions/**/*.jsonl') + find(root, '/archived_sessions/**/*.jsonl'):
        total = size(p)
        if total is None or os.path.basename(p) in seen: continue
        seen.add(os.path.basename(p)); yield total, read_codex, (p, home)


# ───────────── Grok ─────────────
def read_grok(dirs, home):
    """summary.json, usage.json and the small events log. The large updates log is only opened for the few typed chats."""
    out = blank()
    for d in dirs:
        try: read_grok_session(d, home, out)
        except (OSError, *BAD_ROW) as e: fail(out, 'Grok', e, d)
    return out


def read_grok_session(d, home, out):
    s = read_json(d + '/summary.json'); info = s.get('info') or {}
    sid = info.get('id') or os.path.basename(d); chat, model, start, cwd = 'grok:' + os.path.basename(d), s.get('current_model_id'), ms(s.get('created_at')), info.get('cwd')
    times, mine = [], []
    for line in lines(d + '/events.jsonl') if size(d + '/events.jsonl') else ():
        m = re.match(rb'\{"ts":"([^"]+)".*\}\s*$', line); o = None if m else loads(line)
        t = ms(m[1].decode() if m else o.get('ts') if isinstance(o, dict) else None)
        if t: times.append(t)
    for line in lines(d + '/updates.jsonl') if s.get('session_kind') is None and size(d + '/updates.jsonl') else ():
        if b'user_message_chunk' not in line[:600]: continue
        o = loads(line) or {}; raw = (((o.get('params') or {}).get('update') or {}).get('content') or {}).get('text') or ''
        text, t = own_text(raw), ms(o.get('timestamp'))
        if t and text and not raw.lstrip().startswith('<') and not re.match(r'\d+ monitor events? from', text): mine.append((t, text))
    if len(mine) == 1 and (len(mine[0][1].split()) > 60 or mine[0][1].startswith('#')): mine = []      # one long brief and nothing after it is a script
    out['prompts'] += [message(t, 'grok', chat, text, home, cwd, model, id=(sid, t, text)) for t, text in mine]
    runs = Runs()
    for t, fresh in sorted([(t, False) for t in times] + [(t, True) for t, _ in mine]): runs.add(t, fresh)
    out['runs'] += [dict(a=a, b=b, tool='grok', chat=chat, model=model, kind='chat' if mine else 'agent') for a, b in runs.done()]
    if not mine and start:
        out['agents'].append(dict(at=start, tool='grok', chat=chat, model=model, project=project_of(cwd, home)))
        if s.get('session_kind') == 'subagent': out['spawns'].append(dict(at=start, id=h64(chat), parent=None, to=model, tool='grok', kind='task'))
    if not size(d + '/usage.json'): return
    bill = read_json(d + '/usage.json')
    turns = [t for t in bill.get('turns') or [] if t.get('modelUsage')] or [dict(bill.get('session') or {}, updatedAt=bill.get('updatedAt'))]
    for i, turn in enumerate(turns):
        t = ms(turn.get('updatedAt') or turn.get('endedAt') or bill.get('updatedAt')) or start
        for name, u in (turn.get('modelUsage') or {}).items():
            cached, ticks = n(u.get('cachedReadTokens')), u.get('costUsdTicks')
            out['usage'].append(dict(id=h64(('grok', sid, i, name)), at=t, tool='grok', model=name, usd=ticks / 1e10 if isinstance(ticks, (int, float)) else None, tok=(max(0, n(u.get('inputTokens')) - cached), cached, 0, 0, n(u.get('outputTokens'))), fast=False))


def grok_jobs(home):
    dirs = [os.path.dirname(p) for p in find(tool_home(home, 'GROK_HOME', '/.grok'), '/sessions/*/*/summary.json')]
    for i in range(0, len(dirs), 60): yield 14 << 20, read_grok, (dirs[i:i + 60], home)


# ───────────── Cursor ─────────────
def workspace(path):
    """The folder a workspace.json points at, or None."""
    try: uri = read_json(path).get('folder') or ''
    except (OSError, ValueError, AttributeError): return None
    return unquote(uri[7:]) if uri.startswith('file://') else None


def read_cursor(path, home):
    """The editor's own database. A chat's messages are 'bubbles': type 1 is the person, type 2 the model."""
    out, con = blank(), db(path)
    names, subs, folder, rows = {}, set(), {}, collections.defaultdict(list)
    for key, name, sub, ws in con.execute("select substr(key,14),json_extract(value,'$.modelConfig.modelName'),json_extract(value,'$.subagentInfo') is not null,json_extract(value,'$.workspaceIdentifier.uri.fsPath') from cursorDiskKV where key>='composerData:' and key<'composerData;' and json_valid(value)"):
        names[key], folder[key] = name, ws
        if sub: subs.add(key)
    ids = {p.split('/')[-2]: workspace(p) for p in find(os.path.dirname(os.path.dirname(path)), '/workspaceStorage/*/workspace.json')}
    try:
        for cid, ws, sub in con.execute('select composerId,workspaceId,isSubagent from composerHeaders'):
            folder[cid] = folder.get(cid) or ids.get(ws)
            if sub: subs.add(cid)
    except sqlite3.Error: pass                 # older versions have no such table
    for key, kind, at, text, model, posed in con.execute("select key,json_extract(value,'$.type'),json_extract(value,'$.createdAt'),case when json_extract(value,'$.type')=1 then json_extract(value,'$.text') end,json_extract(value,'$.modelInfo.modelName'),json_extract(value,'$.isSimulatedMsg') from cursorDiskKV where key>='bubbleId:' and key<'bubbleId;' and json_valid(value)"):
        t = ms(at)
        if t: rows[key.split(':')[1]].append((t, 'posed' if posed and kind == 1 else kind, text, model, key))
    con.close()
    for cid, list_ in rows.items():
        list_.sort(key=lambda r: (r[0], r[4])); runs, sub, chat, model = Runs(), cid in subs, 'cursor:' + cid, names.get(cid)
        for t, kind, text, mod, key in list_:
            if mod and mod != 'default': model = mod
            text = own_text(str(text or '')) if kind in (1, 'posed') else None
            if text and (sub or kind == 'posed'): out['briefs'].append(dict(tool='cursor', head=message(t, 'cursor', chat, text, home)['head']))      # Cursor or an agent wrote it
            elif text is not None and not sub and kind == 1 and not text.startswith('<system'): out['prompts'].append(message(t, 'cursor', chat, text, home, folder.get(cid), model, id=key)); runs.add(t, fresh=True)
            else: runs.add(t)
        out['runs'] += [dict(a=a, b=b, tool='cursor', chat=chat, model=model, kind='agent' if sub else 'chat') for a, b in runs.done()]
        if sub: out['agents'].append(dict(at=list_[0][0], tool='cursor', chat=chat, model=model, project=project_of(folder.get(cid), home))); out['spawns'].append(dict(at=list_[0][0], id=h64(chat), parent=None, to=model, tool='cursor', kind='task'))
    return out


def read_cursor_prompts(paths, home):
    """Each workspace keeps its last typed messages, a few of them from chats that are gone."""
    out = blank()
    for p in paths:
        if not size(p): continue
        try: row = ask(p, "select value from ItemTable where key='aiService.generations'")
        except (sqlite3.Error, OSError) as e: None if missing(e) else fail(out, 'Cursor', e, p); continue
        cwd, wid = workspace(os.path.dirname(p) + '/workspace.json'), p.split('/')[-2]
        for g in (loads(row[0][0]) or []) if row else []:
            try: text, t = own_text(g.get('textDescription') or ''), ms(g.get('unixMs'))
            except BAD_ROW: continue
            if text and t: out['prompts'].append(message(t, 'cursor', 'cursor:gone:' + wid, text, home, cwd, id=(wid, t, text), spare='editor'))
    return out


def read_cursor_cli(paths, home):
    out = blank()
    for p in paths:
        if not size(p): continue
        try: o = json.loads(bytes.fromhex(ask(p, 'select value from meta limit 1')[0][0])); t = ms(o.get('createdAt'))
        except BAD_ROW: continue                                       # a chat that was opened and never used
        except (sqlite3.Error, OSError) as e: None if missing(e) else fail(out, 'Cursor', e, p); continue
        if t: out['agents'].append(dict(at=t, tool='cursor', chat='cursor:' + str(o.get('agentId')), model=o.get('lastUsedModel'), project=None))
    return out


def cursor_jobs(home):
    for user in user_dirs(home, 'Cursor'):
        if size(user + '/globalStorage/state.vscdb'): yield 900 << 20, read_cursor, (user + '/globalStorage/state.vscdb', home)
        yield 5 << 20, read_cursor_prompts, (find(user, '/workspaceStorage/*/state.vscdb'), home)
    yield 1 << 20, read_cursor_cli, (find(home, '/.config/cursor/chats/*/*/store.db') + find(home, '/.cursor/chats/*/*/store.db'), home)


# ───────────── Gemini CLI and Antigravity ─────────────
def read_gemini(home):
    out = blank()
    def prompt(sid, at, text, **more):
        text, t = own_text(text), ms(at)
        if text and t and not text.startswith('/'): out['prompts'].append(message(t, 'gemini', f'gemini:{sid}', text, home, id=(sid, t, text, *more), **more))
    for p in find(home, '/.gemini/tmp/*/logs.json') + find(home, '/.gemini/tmp/*/chats/*.json'):
        try:
            s = read_json(p); log = isinstance(s, list)
            for r in s if log else s.get('messages') or []:
                c = r.get('message') if log else r.get('content')
                if r.get('type') == 'user': prompt(r.get('sessionId') if log else s.get('sessionId'), r.get('timestamp'), c if isinstance(c, str) else '\n'.join(x.get('text') or '' for x in c or [] if isinstance(x, dict)), **(dict(spare='history') if log else {}))       # the log repeats the chats, some seconds apart
                elif isinstance(r.get('model'), str) and ms(r.get('timestamp')): out['models'].append((f"gemini:{s.get('sessionId')}", ms(r['timestamp']), r['model']))
        except (OSError, *BAD_ROW) as e: fail(out, 'Gemini CLI', e, p)
    return out


def protobuf(b):
    """The top fields of a message nobody published a schema for, or [] when it is not one."""
    def varint(i):
        r = s = 0
        while True:
            c = b[i]; i += 1; r |= (c & 127) << s; s += 7
            if c < 128: return r, i
    out, i = [], 0
    try:
        while i < len(b):
            tag, i = varint(i); f, w = tag >> 3, tag & 7
            if not 0 < f < 1000 or w not in (0, 1, 2, 5): return []
            if w == 0: v, i = varint(i); out.append((f, v))
            elif w == 2:
                size_, i = varint(i)
                if i + size_ > len(b): return []
                out.append((f, b[i:i + size_])); i += size_
            else: i += 8 if w == 1 else 4
    except IndexError: return []
    return out


def read_antigravity(path):
    """Chats are encrypted on disk. The editor's own list still has when each began, last heard from the person and last changed."""
    out = blank(); raw = ask(path, "select value from ItemTable where key='antigravityUnifiedStateSync.trajectorySummaries'")
    for _, entry in protobuf(base64.b64decode(raw[0][0])) if raw else []:
        try:
            parts = dict(protobuf(entry)); body = dict(protobuf(base64.b64decode(dict(protobuf(parts[2]))[1])))
            times = [sec * 1000 for f in (3, 7, 10) for sec in [dict(protobuf(body.get(f) or b'')).get(1)] if isinstance(sec, int) and 1.6e9 < sec < 2.2e9]
            if times: out['chats'].append(dict(chat='antigravity:' + parts[1].decode('ascii', 'replace'), tool='antigravity', times=sorted(times)))
        except BAD_ROW: continue
    return out


def google_jobs(home):
    yield 1, read_gemini, (home,)
    for user in user_dirs(home, 'Antigravity'):
        if size(user + '/globalStorage/state.vscdb'): yield 1, read_antigravity, (user + '/globalStorage/state.vscdb',)


# ───────────── Chats on the web ─────────────
WEB = {'chatgpt': ('chatgpt.com', r'/(?:g/[^/]+/)?c/(?!local-)([\w-]{8,})'), 'claude.ai': ('claude.ai', r'/chat/([\w-]{8,})'), 'gemini.google.com': ('gemini.google.com', r'/(?:u/\d+/)?app/([\w-]{8,})'), 'grok.com': ('grok.com', r'/(?:c|chat)/([\w-]{8,})'),
       'perplexity': ('perplexity.ai', r'/search/([\w.-]{8,})'), 't3.chat': ('t3.chat', r'/chat/([\w-]{8,})'), 'deepseek': ('chat.deepseek.com', r'/a/chat/s/([\w-]{8,})')}

def read_web(home):
    """Which chats the browser opened, and on which days. Browsers forget after about 90 days. No titles, no text."""
    out, found = blank(), collections.defaultdict(dict)
    roots = [home + r for r in ('/.config/google-chrome', '/.config/chromium', '/.config/BraveSoftware/Brave-Browser', '/.config/microsoft-edge', '/Library/Application Support/Google/Chrome', '/Library/Application Support/BraveSoftware/Brave-Browser', '/Library/Application Support/Microsoft Edge')]
    for p in (p for r in roots for p in find(r, '/*/History')):
        try:
            for tool, (site, path) in WEB.items():
                for url, at in ask(p, 'select u.url,v.visit_time from visits v join urls u on u.id=v.url where u.url like ?', (f'%{site}/%',)):
                    m = re.match(rf'https?://(?:www\.)?{re.escape(site)}{path}(?:[/?#]|$)', url)
                    if m: t = int(at) // 1000 - 11644473600000; found[(tool, m[1])].setdefault(t // 600_000, t)      # one for each ten minutes is enough
        except (sqlite3.Error, OSError) as e: fail(out, 'Browser history', e, p)
    for (tool, cid), times in found.items(): out['chats'].append(dict(chat=f'web:{h64((tool, cid))}', tool=tool, times=sorted(times.values()), web=True))
    return out


# ───────────── All of it ─────────────
SOURCES = {'read_claude': 'Claude Code', 'read_claude_extra': 'Claude Code', 'read_codex': 'Codex', 'read_grok': 'Grok', 'read_cursor': 'Cursor', 'read_cursor_prompts': 'Cursor', 'read_cursor_cli': 'Cursor', 'read_gemini': 'Gemini CLI', 'read_antigravity': 'Antigravity', 'read_web': 'Browser history'}

def scan(home, web=True, workers=None, log=lambda s: None):
    jobs = [j for make in (claude_jobs, codex_jobs, grok_jobs, cursor_jobs, google_jobs) for j in make(home)]
    if web: jobs.append((1, read_web, (home,)))
    jobs.sort(key=lambda j: -j[0])
    out, parts, t0 = blank(), collections.defaultdict(list), time.time()
    total, done, shown = sum(j[0] for j in jobs) or 1, 0, 0
    def take(result):
        for k in KINDS + ('failed',): out[k] += result[k]
    # Two cores stay free, and the whole scan runs at low priority.
    with ProcessPoolExecutor(workers or max(1, (os.cpu_count() or 2) - 2), initializer=lower) as pool:
        futures = {pool.submit(fn, *args): (bytes_, SOURCES[fn.__name__], args[0]) for bytes_, fn, args in jobs}
        for f in as_completed(futures):
            bytes_, source, first = futures[f]
            try:
                result = f.result(); take(result)
                for p in result.get('claude', []): parts[p['path']].append(p)
            except FileNotFoundError: pass         # a chat was deleted while this ran
            except Exception as e: fail(out, source, e, first)
            done += bytes_
            if done / total >= shown + .2: shown = done / total; log(f'  {shown:.0%} ({time.time() - t0:.0f}s)')
    for p in sorted(parts): take(join_claude(parts[p], home))
    log(f'  {len(jobs):,} files read in {time.time() - t0:.0f}s')
    return out


def lower():
    try: os.nice(10)
    except OSError: pass

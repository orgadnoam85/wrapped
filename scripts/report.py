"""Works out the year from scan.py's records. Every number on the page is made here, once."""
import bisect, collections, json, os, re
from datetime import date, datetime, timedelta

HOUR = 3_600_000
DAY_STARTS = 6                     # a message at 02:00 belongs to the evening before it
KEEPS = 30                         # days Claude Code keeps a chat nobody touches
OFTEN = 5                          # times a short message was sent before it is shown
TOOLS = {'claude': 'Claude Code', 'cursor': 'Cursor', 'codex': 'Codex', 'grok': 'Grok', 'gemini': 'Gemini CLI', 'antigravity': 'Antigravity',
         'chatgpt': 'ChatGPT', 'claude.ai': 'Claude.ai', 'gemini.google.com': 'Gemini', 'grok.com': 'Grok.com', 'perplexity': 'Perplexity', 't3.chat': 'T3 Chat', 'deepseek': 'DeepSeek'}
FAMILIES = (('opus', 'claude'), ('sonnet', 'claude'), ('haiku', 'claude'), ('fable', 'claude'), ('mythos', 'claude'), ('gpt', 'codex'), ('codex', 'codex'), ('gemini', 'gemini'), ('grok', 'grok'), ('composer', 'cursor'), ('cursor', 'cursor'))

def model_name(raw):
    """'claude-4.6-opus-high-thinking' and 'claude-opus-4-6' are both 'Opus 4.6'."""
    if not raw: return None
    s = re.sub(r'^cursor-', '', re.sub(r'\[.*?\]$', '', raw.lower()))
    if s in ('default', 'auto'): return 'Cursor Auto'
    fam = re.search(r'opus|sonnet|haiku|fable|mythos', s)
    if fam:
        v = re.search(r'(\d+)[.-](\d{1,2})(?!\d)-?(?:opus|sonnet|haiku|fable|mythos)', s) or re.search(fam.group() + r'-(\d+)(?:[.-](\d{1,2})(?!\d))?', s)
        return fam.group().title() + (' ' + '.'.join(g for g in v.groups() if g) if v else '')
    s = re.sub(r'-(minimal|none|low|medium|high|xhigh|max|ultra|fast|thinking|preview|build|latest)(?=-|$)', '', s)
    m = re.match(r'(gpt|gemini|grok|composer)-([\d.]+)(?:-(.*))?$', s)
    if not m: return raw
    return {'gpt': 'GPT-', 'gemini': 'Gemini ', 'grok': 'Grok ', 'composer': 'Composer '}[m[1]] + m[2] + (' ' + m[3].replace('-', ' ').title() if m[3] else '')


def family(name):
    return next((f for key, f in FAMILIES if key in (name or '').lower()), 'other')


class Prices:
    def __init__(self):
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'prices.json')) as f: self.t = json.load(f)
    def of(self, model, tok, fast=False):
        """The list price of one call, or None when nobody published one for the model."""
        key = re.sub(r'-\d{8}$', '', re.sub(r'\[.*?\]$', '', model or ''))
        p = self.t['models'].get(key)
        if not p: return None
        size, more_in, more_out = sum(tok[:4]), 1, 1
        for start, r in self.t['long'].items():
            if key.startswith(start) and size > r['above'] and key not in r.get('except', []):
                if 'price' in r: p = r['price']
                else: more_in, more_out = r['input'], r['output']
        return (sum(n * c for n, c in zip(tok[:4], p)) * more_in + tok[4] * p[4] * more_out) / 1e6 * (2 if fast else 1)


def merge_prompts(rows, briefs=()):
    """One row per message a person sent, and which chat files are really one chat.

    A resumed chat copies its old messages into a new file, with their old times. A terminal's history and an editor's
    workspace repeat messages too; those rows are 'spare' and only count when the chat itself does not have them. An editor's rows
    also hold what it sent to agents, which `briefs` tells apart.
    """
    same = {}
    def root(c):
        top = c
        while same.get(top, top) != top: top = same[top]
        while same.get(c, c) != top: same[c], c = top, same[c]
        return top
    ids, moments, kept, order = {}, {}, [], lambda p: (p['at'], p['chat'], p['id'])
    for p in sorted((dict(p) for p in rows if not p.get('spare')), key=order):
        moment = (p['tool'], p['at'], p['text']); twin = ids.get(p['id']) or moments.get(moment)
        if twin:
            a, b = sorted((root(p['chat']), root(twin['chat'])))
            if a != b: same[b] = a
            ids.setdefault(p['id'], twin); moments.setdefault(moment, twin)          # a third copy may only share something with this one
            continue
        ids[p['id']] = moments[moment] = p; kept.append(p)
    def once(list_):
        """The same words twice in one chat within two seconds is a double click."""
        out, last = [], {}
        for p in list_:
            before = last.get((p['chat'], p['text'])); last[(p['chat'], p['text'])] = p['at']
            if before is None or p['at'] - before >= 2000: out.append(p)
        return out
    for p in kept: p['chat'] = root(p['chat'])
    out = once(kept); heads, chats, used = collections.defaultdict(list), collections.defaultdict(list), set()
    for p in out: heads[(p['tool'], p['head'])].append(p); chats[p['chat']].append(p)
    def around(list_, at, window):
        i = bisect.bisect_left(list_, at - window, key=lambda q: q['at'])
        while i < len(list_) and list_[i]['at'] <= at + window: yield list_[i]; i += 1
    spare = [p for p in sorted((dict(p) for p in rows if p.get('spare')), key=order) if p['id'] not in ids]
    for p in spare: p['chat'] = root(p['chat'])
    briefs = {(b['tool'], b['head']) for b in briefs}
    for p in once(spare):
        if p['id'] in ids or p['spare'] == 'editor' and ((p['tool'], p['head']) in briefs or p['words'] > 3 and heads.get((p['tool'], p['head']))): continue      # sending a long message again after editing the chat is not a new one
        ids[p['id']] = p
        if p['spare'] == 'history':        # a terminal's row names its chat. It shortens pasted text, and then only the moment can tell
            near = next((q for q in around(chats[p['chat']], p['at'], 120_000) if q['id'] not in used and (q['text'] == p['text'] or (p.get('cut') and abs(q['at'] - p['at']) <= 10_000))), None)
            if near: used.add(near['id']); continue
        else:                              # an editor's row names no chat, and its time can be a day off, so each message answers for one row
            near = next((q for q in sorted(around(heads[(p['tool'], p['head'])], p['at'], 24 * HOUR), key=lambda q: abs(q['at'] - p['at'])) if q['id'] not in used and (not q['project'] or not p['project'] or q['project'] == p['project'])), None)
            if near: used.add(near['id']); continue
        out.append(p)
    return sorted(out, key=order), root


def merge_runs(rows, root):
    """A chat works once at a time, however many files copied it."""
    by = collections.defaultdict(list)
    for r in rows: by[(r['tool'], r['kind'], root(r['chat']))].append(r)
    out = []
    for (tool, kind, chat), rs in by.items():
        rs.sort(key=lambda r: (r['a'], r['b'])); cur = None
        for r in rs:
            if cur and r['a'] < cur['b']: cur['b'] = max(cur['b'], r['b'])
            else: cur = dict(a=r['a'], b=r['b'], tool=tool, kind=kind, chat=chat); out.append(cur)
    return sorted(out, key=lambda r: (r['a'], r['b'], r['chat']))


def weight(u):
    """Which of two versions of one call is the later one: it has written more, or else read more."""
    return u['tok'][4], sum(u['tok']), u.get('usd') or 0


def busiest_moment(runs):
    n = best = at = 0
    for t, d in sorted([(r['a'], 1) for r in runs] + [(r['b'], -1) for r in runs]):
        n += d
        if n > best: best, at = n, t
    return best, at


def tidy(said):
    """'??' is '?', and 'Run' is 'run'."""
    return re.sub(r'([?!.])\1+', r'\1', said).strip()


def build(raw, year, now=None):
    now = now or datetime.now()
    first_ms, last_ms = (int(datetime(y, 1, 1, DAY_STARTS).timestamp() * 1000) for y in (year, year + 1))
    inside = lambda t: t is not None and first_ms <= t < last_ms
    cache = {}
    def local(t):
        q = t // 900_000
        if q not in cache:
            d = datetime.fromtimestamp(q * 900)
            cache[q] = (d - timedelta(hours=DAY_STARTS)).date(), d.hour
        return cache[q]
    day, month = lambda t: local(t)[0], lambda d: d.isoformat()[:7]

    prompts, root = merge_prompts(raw['prompts'], raw['briefs']); everyone = prompts
    prompts = [p for p in prompts if inside(p['at'])]
    if not prompts: return None
    points = collections.defaultdict(list)
    for chat, t, m in sorted(map(tuple, raw['models']), key=lambda r: (r[1], r[2])): points[root(chat)].append((t, m))
    def model_at(chat, t, until=None):
        """The model that answered: one that started right after the message, else the one already running."""
        ps = points.get(chat)
        if not ps: return None
        i = bisect.bisect_right(ps, (t, '\uffff'))
        if i < len(ps) and ps[i][0] < (until or t + HOUR): return ps[i][1]
        return ps[i - 1][1] if i else None
    after = {}
    for p in reversed(prompts):
        p['name'] = model_name(p['model'] or model_at(p['chat'], p['at'], after.get(p['chat'], p['at'] + HOUR)))
        after[p['chat']] = p['at']; p['day'], p['hour'] = local(p['at'])
    typed_chats = collections.defaultdict(list)
    for p in prompts: typed_chats[p['chat']].append(p)

    runs = [dict(r, a=max(r['a'], first_ms), b=min(r['b'], last_ms), kind='chat' if r['chat'] in typed_chats else r['kind']) for r in merge_runs(raw['runs'], root) if r['a'] < last_ms and r['b'] > first_ms]
    agents = list({a['chat']: a for a in raw['agents'] if inside(a['at']) and a['chat'] not in typed_chats}.values())
    # A deleted chat has no date of its own. It belongs to this year when Claude Code was first used here this year.
    back = {c for p in raw['prompts'] for c in (p['chat'], root(p['chat']))} | {a['chat'] for a in raw['agents']}
    gone_all = {c['chat']: c.get('since') for c in raw['lost'] if c['chat'] not in back}; lost = {c for c, since in gone_all.items() if inside(since)}
    timed = [c for c in raw['chats'] if any(inside(t) for t in c['times'])]
    # A daily summary uses calendar days. Where the messages of that date are here, they say better which day it was.
    told = {(p['tool'], datetime.fromtimestamp(p['at'] / 1000).date().isoformat()) for p in everyone}
    dated = [d for d in raw['days'] if d['day'].startswith(str(year)) and (d['tool'], d['day']) not in told]

    # ── days ──
    by_day = collections.Counter(p['day'] for p in prompts)
    tool_days = collections.defaultdict(set)
    for p in prompts: tool_days[p['tool']].add(p['day'])
    for d in dated: tool_days[d['tool']].add(date.fromisoformat(d['day']))
    for c in timed: tool_days[c['tool']] |= {day(t) for t in c['times'] if inside(t)}
    days = sorted(set().union(*tool_days.values()))
    streak = run = 0; ended = prev = None
    for d in days:
        run = run + 1 if prev and (d - prev).days == 1 else 1
        if run > streak: streak, ended = run, d
        prev = d
    top_day, top_n = max(by_day.items(), key=lambda x: (x[1], x[0]))
    months = [f'{year}-{m:02d}' for m in range(days[0].month, days[-1].month + 1)]
    lead = []                                    # the tool used on the most days of each month
    for m in months:
        n = {t: sum(1 for d in ds if month(d) == m) for t, ds in tool_days.items()}
        n = {t: c for t, c in sorted(n.items(), key=lambda x: (-x[1], x[0])) if c}
        lead.append(dict(month=m, days=n, tool=next(iter(n)) if sum(n.values()) >= 4 else None))

    # ── usage ──
    prices, calls = Prices(), {}
    for u in raw['usage']:
        old = calls.get(u['id'])
        if inside(u['at']) and (old is None or weight(u) > weight(old)): calls[u['id']] = u
    spend, by_model, usd_days, usd_months = (collections.defaultdict(float) for _ in range(4))
    tokens, unpriced, written, first_use = collections.Counter(), collections.Counter(), 0, {}
    for u in calls.values():
        name, n = model_name(u['model']), sum(u['tok']); tokens[u['tool']] += n; written += u['tok'][4]
        if n and name: first_use[name] = min(first_use.get(name, u['at']), u['at'])
        usd = u['usd'] if u.get('usd') is not None else prices.of(u['model'], u['tok'], u.get('fast'))
        if usd is None:
            if n: unpriced[name or '?'] += n
            continue
        d = day(u['at']); spend[u['tool']] += usd; by_model[(u['tool'], name)] += usd; usd_days[d] += usd; usd_months[month(d)] += usd
    for p in prompts:
        if p['name'] and p['name'] != 'Cursor Auto': first_use[p['name']] = min(first_use.get(p['name'], p['at']), p['at'])
    billed = {u['tool'] for u in calls.values()}
    for a in agents:                             # a tool that keeps no usage. Elsewhere a model without usage is a name that failed
        name = model_name(a.get('model')) if a['tool'] not in billed else None
        if name and name != 'Cursor Auto': first_use[name] = min(first_use.get(name, a['at']), a['at'])
    for d in dated:
        noon = int(datetime.fromisoformat(d['day'] + 'T12:00').timestamp() * 1000)
        for m in d.get('models') or []: first_use[model_name(m)] = min(first_use.get(model_name(m), noon), noon)

    # ── tools ──
    chat_count = collections.Counter(rows[0]['tool'] for c, rows in typed_chats.items() if not c.startswith('cursor:gone'))
    for c in timed: chat_count[c['tool']] += 1
    gone = collections.Counter(c.split(':')[0] for c in lost)            # not added: some of them were started by scripts, and nothing tells which
    agent_count = collections.Counter(a['tool'] for a in agents); agent_ms = collections.Counter()
    for r in runs:
        if r['kind'] == 'agent': agent_ms[r['tool']] += r['b'] - r['a']
    typed = collections.Counter(p['tool'] for p in prompts)
    tools = [dict(id=t, name=TOOLS.get(t, t), prompts=typed[t], chats=chat_count[t], gone=gone[t], days=len(tool_days[t]), agents=agent_count[t], agentHours=round(agent_ms[t] / HOUR), usd=round(spend[t]), tokens=tokens[t])
             for t in set(typed) | set(chat_count) | set(agent_count) | set(tool_days) | {t for t, k in tokens.items() if k}]
    tools.sort(key=lambda t: (-t['prompts'], -t['chats'], -t['agents'], t['id']))
    index = {t['id']: i for i, t in enumerate(tools)}

    # ── main model ──
    main_days = {}
    for d in dated:
        if d.get('models'): main_days[date.fromisoformat(d['day'])] = model_name(d['models'][0])
    groups = collections.defaultdict(collections.Counter)
    for p in prompts:
        if p['name']: groups[p['day']][p['name']] += 1
    for d, c in groups.items(): main_days[d] = min(c, key=lambda n: (-c[n], n))
    ranking = [dict(name=n, family=family(n), days=c) for n, c in sorted(collections.Counter(main_days.values()).items(), key=lambda x: (-x[1], x[0]))]

    # ── work handed over ──
    pairs, advice, handed, asked = collections.Counter(), collections.Counter(), 0, 0
    for s in {s['id']: s for s in raw['spawns'] if inside(s['at'])}.values():
        giver, taker = model_name(s.get('giver') or model_at(root(s['parent']) if s.get('parent') else None, s['at'], s['at'])), model_name(s['to'])
        if s['kind'] == 'advice':
            if giver and taker and giver != taker: advice[(giver, taker)] += 1; asked += 1
            continue
        handed += 1
        if giver and taker: pairs[(giver, taker)] += 1
    link = lambda c, n: [dict(a=a, b=b, af=family(a), bf=family(b), n=k) for (a, b), k in sorted(c.items(), key=lambda x: (-x[1], x[0])) if a != b][:n]
    notes = collections.Counter(k for _, k in {(n['at'], n['kind']) for n in raw['notes'] if inside(n['at'])})

    # ── clock ──
    hours, week = [0] * 24, [0] * 7
    for p in prompts: hours[p['hour']] += 1; week[(p['day'].weekday() + 1) % 7] += 1        # Sunday first
    quiet, low = (0, 0), len(prompts) / 24 / 4
    for h in range(24):
        n = 0
        while n < 24 and hours[(h + n) % 24] < low: n += 1
        if n > quiet[1]: quiet = (h, n)

    # ── agents ──
    crew = [r for r in runs if r['kind'] == 'agent']
    peak, peak_at = busiest_moment(crew)
    lanes = [(r['a'], r['b'], r['tool']) for r in crew if r['a'] <= peak_at < r['b']]
    # A break is 3 to 16 hours without a message in which agents worked longer than the break itself.
    # Before the deletion horizon a message could sit in a chat that is gone, so breaks are only looked for after it.
    sure = int((now - timedelta(days=KEEPS)).timestamp() * 1000) if lost else first_ms
    elsewhere = [t for c in timed for t in c['times']]                    # a chat on a website is not a break either
    away, at, starts, longest = None, [p['at'] for p in prompts], [r['a'] for r in crew], max((r['b'] - r['a'] for r in crew), default=0)
    for a, b in zip(at, at[1:]):
        if a < sure or not 3 * HOUR <= b - a <= 16 * HOUR or any(a < t < b for t in elsewhere): continue
        part = [(max(r['a'], a), min(r['b'], b), r['tool'], r['chat']) for r in crew[bisect.bisect_left(starts, a - longest):bisect.bisect_left(starts, b)] if r['b'] > a]
        total = sum(y - x for x, y, *_ in part)
        if total > b - a and total > (away or {}).get('ms', 0): away = dict(a=a, b=b, ms=total, runs=part)
    work = collections.defaultdict(collections.Counter)
    for r in crew:
        t = r['a']
        while t < r['b']:
            d = day(t); end = min(r['b'], int((datetime.combine(d, datetime.min.time()) + timedelta(days=1, hours=DAY_STARTS)).timestamp() * 1000))
            work[d][r['tool']] += end - t; t = end
    big = max(work.items(), key=lambda x: (sum(x[1].values()), x[0]), default=None)

    # ── chats, words, projects ──
    top_chat = max((c for c in typed_chats if not c.startswith('cursor:gone')), key=lambda c: (len(typed_chats[c]), c), default=None)
    rows = typed_chats[top_chat] if top_chat else []
    said = collections.Counter(tidy(p['said']) for p in prompts if p['said'])
    favourite = max(said, key=lambda t: (said[t], t), default=None)
    of_project, project_days = collections.Counter(p['project'] for p in prompts if p['project']), collections.defaultdict(set)
    for p in prompts: project_days[p['project']].add(p['day'])
    helpers = collections.Counter(a['project'] for a in agents if a.get('project'))
    projects = [dict(name=n, prompts=c, days=len(project_days[n]), agents=helpers[n]) for n, c in sorted(of_project.items(), key=lambda x: (-x[1], x[0]))[:6]]
    place = {p['name']: i + 1 for i, p in enumerate(projects)}
    busy = sorted(p['at'] for p in prompts if p['day'] == top_day)
    share = lambda f: round(sum(1 for p in prompts if f(p)) / len(prompts), 3)
    jan1 = date(year, 1, 1)

    report = dict(
        year=year, made=now.isoformat(timespec='minutes'), since=days[0].isoformat(), until=days[-1].isoformat(), atLeast=bool(gone_all or timed),
        prompts=len(prompts), words=sum(p['words'] for p in prompts), chats=sum(chat_count.values()), activeDays=len(days), spanDays=(days[-1] - days[0]).days + 1, streak=dict(days=streak, end=ended.isoformat()),
        # One row per message: day of the year, minute of the day, tool, in the longest chat, project, is the favourite.
        dots=[[(p['day'] - jan1).days, p['hour'] * 60 + datetime.fromtimestamp(p['at'] / 1000).minute, index[p['tool']], int(p['chat'] == top_chat), place.get(p['project'], 0), int(bool(p['said']) and tidy(p['said']) == favourite)] for p in prompts],
        days=[[(d - jan1).days, by_day.get(d, 0)] for d in days], busiestDay=dict(day=top_day.isoformat(), prompts=top_n, first=busy[0], last=busy[-1]),
        tools=tools, lead=lead, mainModel=dict(ranking=ranking, days=[[(d - jan1).days, n] for d, n in sorted(main_days.items())]),
        models=[dict(name=n, family=family(n), first=day(t).isoformat()) for n, t in sorted(first_use.items(), key=lambda x: (x[1], x[0]))],
        agents=dict(sessions=len(agents), hours=round(sum(agent_ms.values()) / HOUR), handed=handed, pairs=link(pairs, 7), advice=asked, advicePairs=link(advice, 3), reports=notes['report'], peers=notes['peer']),
        spend=dict(usd=int(sum(spend.values()) + 1e-6), tools={t: round(v) for t, v in sorted(spend.items(), key=lambda x: -x[1]) if v >= 1}, models=[dict(name=n, tool=t, usd=round(v)) for (t, n), v in sorted(by_model.items(), key=lambda x: (-x[1], x[0])) if v >= 1],
                   months={m: round(v) for m, v in sorted(usd_months.items())}, peak=(lambda x: dict(day=x[0].isoformat(), usd=round(x[1])))(max(usd_days.items(), key=lambda x: x[1])) if usd_days else None, since=min(usd_days).isoformat() if usd_days else None, checked=prices.t['checked'], unpriced=dict(unpriced.most_common())),
        tokens=dict(total=sum(tokens.values()), written=written), hours=dict(prompts=hours, busiest=hours.index(max(hours)), quiet=dict(start=quiet[0], length=quiet[1]) if quiet[1] >= 3 else None), week=week,
        peak=dict(agents=peak, at=peak_at, day=day(peak_at).isoformat(), lanes=lanes) if peak >= 2 else None, away=away and dict(a=away['a'], b=away['b'], hours=round(away['ms'] / HOUR), sessions=len({r[3] for r in away['runs']}), runs=sorted(r[:3] for r in away['runs'])),
        workday=dict(day=big[0].isoformat(), hours=round(sum(big[1].values()) / HOUR), tools={t: round(v / HOUR, 1) for t, v in big[1].most_common()}) if big and sum(big[1].values()) > 24 * HOUR else None,
        longestChat=dict(tool=rows[0]['tool'], prompts=len(rows), first=rows[0]['day'].isoformat(), last=rows[-1]['day'].isoformat(), span=(rows[-1]['day'] - rows[0]['day']).days + 1, days=len({p['day'] for p in rows})) if len(rows) >= 40 else None,
        said=[dict(text=t, n=n) for t, n in sorted(said.items(), key=lambda x: (x[1], x[0]), reverse=True)[:6] if n >= OFTEN], projects=projects,
        traits=dict(night=share(lambda p: p['hour'] < 5), early=share(lambda p: 5 <= p['hour'] < 9), weekend=share(lambda p: p['day'].weekday() in (4, 5))),
        coverage=dict(lost=len(lost), undated=len(gone_all) - len(lost), daysOnly=sum(1 for d in days if d not in by_day), sureFrom=datetime.fromtimestamp(sure / 1000).date().isoformat(), web={TOOLS[t]: n for t, n in collections.Counter(c['tool'] for c in timed if c.get('web')).most_common()}, timesOnly={TOOLS[t]: n for t, n in collections.Counter(c['tool'] for c in timed if not c.get('web')).items()}, failed=sorted({f['source'] for f in raw.get('failed', [])})),
    )
    report['title'] = title(report)
    return report


def title(r):
    """A name for the year, from what stands out most. The number it rests on is shown under it."""
    t, peak, work = r['traits'], (r['peak'] or {}).get('agents', 0), (r['workday'] or {}).get('hours', 0)
    if peak >= 20: return dict(id='tower', value=peak)
    if r['agents']['sessions'] >= max(50, 5 * r['chats']): return dict(id='manager', value=r['agents']['sessions'])
    if work > 48: return dict(id='remote', value=work)
    if t['night'] >= .2: return dict(id='night', value=round(t['night'] * 100))
    if t['early'] >= .25: return dict(id='early', value=round(t['early'] * 100))
    if t['weekend'] >= .35: return dict(id='weekend', value=round(t['weekend'] * 100))
    if r['streak']['days'] >= 21: return dict(id='marathon', value=r['streak']['days'])
    share = r['activeDays'] / r['spanDays'] if r['activeDays'] >= 5 else 0
    return dict(id='regular' if share >= .7 else 'half' if share >= .35 else 'sometimes', value=r['activeDays'])

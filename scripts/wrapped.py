#!/usr/bin/env python3
"""Your year with AI tools, as a story. Reads the history on this computer and writes one HTML file.

    python3 wrapped.py [--year 2026] [--name NAME] [--out FOLDER] [--no-web] [--hide-projects] [--no-open] [--demo]

Standard library only. It opens history files for reading, makes no network request, and writes only to the
output folder and to ~/.local/share/wrapped, where it keeps counts of chats that a tool may delete later.
"""
import argparse, base64, collections, contextlib, gzip, json, os, re, shutil, subprocess, sys, tempfile, zlib
from datetime import datetime
from urllib.parse import quote

sys.dont_write_bytecode = True; os.environ['PYTHONDONTWRITEBYTECODE'] = '1'       # nothing is written into the skill's own folder

import demo, page, report, scan

VERSION = 3                         # of the saved counts. Another version is set aside, because its ids mean something else
ID = {'prompts': lambda r: (r['id'], r['chat']), 'briefs': lambda r: (r['tool'], r['head']), 'usage': lambda r: r['id'], 'spawns': lambda r: r['id'], 'agents': lambda r: r['chat'], 'chats': lambda r: r['chat'], 'lost': lambda r: r['chat'],
      'runs': lambda r: (r['tool'], r['chat'], r['a']), 'days': lambda r: (r['tool'], r['day']), 'notes': lambda r: (r['kind'], r['at']), 'models': lambda r: (r[0], r[1])}


def combine(old, new, year):
    """Everything known, once. A chat that was deleted since the last run stays counted."""
    here = {kind: {r['chat'] for r in new[kind]} for kind in ('runs', 'agents')}; here['agents'] |= {r['chat'] for r in new['prompts']}; out = {}      # for these, this run knows better than the last one
    for kind in scan.KINDS:
        rows = {}
        for r in [r for r in old.get(kind) or [] if kind not in here or r['chat'] not in here[kind]] + new[kind]:
            k = ID[kind](r); was = rows.get(k)
            if was and kind == 'usage' and report.weight(was) > report.weight(r): continue
            if was and kind == 'chats': r = dict(r, times=sorted({*was['times'], *r['times']}))
            rows[k] = r
        out[kind] = list(rows.values())
    # Of other years only what is needed to recognise a chat that went on. A short message keeps its words only when it was
    # really sent often this year; any other could be something private.
    first, last = (datetime(y, 1, 1, report.DAY_STARTS).timestamp() * 1000 for y in (year, year + 1)); this = lambda p: first <= p['at'] < last
    words = {p['text']: p['said'] for p in out['prompts'] if p['said']}
    out['prompts'] = [dict(p, said=words.get(p['text'])) if this(p) else dict(p, said=None, project=None, words=0, model=None) for p in out['prompts']]
    sent = collections.Counter(report.tidy(p['said']) for p in report.merge_prompts(out['prompts'], out['briefs'])[0] if p['said'])
    for p in out['prompts']:
        if p['said'] and sent[report.tidy(p['said'])] < report.OFTEN: p['said'] = None
    out['failed'] = new.get('failed', [])
    return out


@contextlib.contextmanager
def alone(path):
    """Two runs at once take turns here, so neither loses what the other saved."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with os.fdopen(os.open(path + '.lock', os.O_CREAT | os.O_RDWR, 0o600), 'w') as f:
        try: import fcntl; fcntl.flock(f, fcntl.LOCK_EX)
        except (ImportError, OSError): pass
        yield


def save(store, records, year, say=lambda *t: None):
    """Adds this run to the counts on disk and returns both together."""
    with alone(store):
        old = {}
        if os.path.exists(store):
            try:
                with gzip.open(store, 'rt', encoding='utf-8') as f: old = json.load(f)
                if old['version'] != VERSION: raise ValueError('another version')
                old = {k: old[k] for k in scan.KINDS}
            except (OSError, EOFError, ValueError, KeyError, TypeError, zlib.error) as e:      # it may hold chats that exist nowhere else, so it is kept
                aside = next(p for i in range(10**6) for p in [f'{store}.unreadable-{datetime.now():%Y%m%d-%H%M%S}-{i}'] if not os.path.exists(p)); os.rename(store, aside); old = {}; say(f'  could not read the saved counts ({type(e).__name__}). They are kept in {aside}')
        both = combine(old, records, year)
        write(store, gzip.compress(json.dumps(dict({k: both[k] for k in scan.KINDS}, version=VERSION), separators=(',', ':')).encode(), 6), 'wb')
    return both


def write(path, data, mode='w'):
    """Readable by the owner only, and never half written."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path))
    try:
        with os.fdopen(fd, mode, **({} if 'b' in mode else {'encoding': 'utf-8', 'errors': 'replace'})) as f: f.write(data)
        os.replace(tmp, path)
    except BaseException: os.unlink(tmp); raise


def picture(html, stem, look=0):
    """The share card as PNG files, drawn by a browser that is already installed. Skipped without one."""
    browser = next((b for b in map(shutil.which, ('chromium', 'google-chrome', 'chromium-browser', 'brave-browser', 'microsoft-edge')) if b), None)
    if not browser: return []
    made = []
    for shape in ('story', 'square'):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            # The page draws the card and leaves it in the document as text, so no window size can crop it.
            try: dom = subprocess.run([browser, '--headless=new', '--disable-gpu', '--no-first-run', '--disable-extensions', '--disable-background-networking', '--proxy-server=127.0.0.1:9', '--virtual-time-budget=8000', f'--user-data-dir={tmp}', '--dump-dom', f'file://{quote(html)}#card={shape}&look={look}'], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=60).stdout.decode('utf-8', 'replace')
            except (OSError, subprocess.TimeoutExpired): continue
        found = re.search(r'data:image/png;base64,([A-Za-z0-9+/=]+)', dom)
        if found: made.append(f'{stem}-card-{shape}.png'); write(made[-1], base64.b64decode(found.group(1)), 'wb')
    return made


def main():
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    today = datetime.now()
    p.add_argument('--year', type=int, default=today.year - (today.month < 3), help='default: this year, or last year in January and February'); p.add_argument('--name', default=''); p.add_argument('--out'); p.add_argument('--home', default=os.path.expanduser('~'))
    for flag, text in (('no-web', 'do not count chats from browser history'), ('hide-projects', 'leave project names out'), ('hide-words', 'leave the short messages that were sent often out'), ('no-open', 'do not open the page'), ('demo', 'a made-up year')): p.add_argument('--' + flag, action='store_true', help=text)
    a = p.parse_args(); say = lambda *t: print(*t, file=sys.stderr, flush=True)
    home = os.path.abspath(a.home); desktop = os.path.join(home, 'Desktop')
    out = os.path.abspath(a.out or os.path.join(desktop if os.path.isdir(desktop) else home, f'Wrapped {a.year}{" demo" if a.demo else ""}'))
    if a.demo: records = demo.records(a.year)
    else:
        say(f'Reading this computer\'s AI history for {a.year}')
        records = scan.scan(home, web=not a.no_web, log=say); lo, hi = (datetime(y, 1, 1).timestamp() * 1000 for y in (a.year, a.year + 1)); lo, hi = lo - 2 * 864 * 10**5, hi + 2 * 864 * 10**5
        for kind, a_, b_ in (('usage', 'at', 'at'), ('runs', 'a', 'b'), ('notes', 'at', 'at')): records[kind] = [r for r in records[kind] if r[b_] and r[b_] > lo and r[a_] < hi]
        for f in records['failed']: say(f"  could not read {f['source']}: {f['error']} in {f['path']}")
        records = save(os.path.join(home, '.local/share/wrapped', f'{a.year}.json.gz'), records, a.year, say)
        if a.no_web: records['chats'] = [c for c in records['chats'] if not c.get('web')]
    r = report.build(records, a.year)
    if not r:
        quiet = sum(lo < x['at'] < hi for x in records['agents']) + sum(any(lo < t < hi for t in x['times']) for x in records['chats'])
        say(f'No AI chats from {a.year} were found on this computer.' if not quiet else f'No messages from {a.year} were found, only {quiet:,} agents and chats without text. There is no story to tell without messages.'); return 2
    r['name'] = a.name
    if a.hide_words: r['said'] = []; r['dots'] = [d[:5] + [0] for d in r['dots']]
    if a.hide_projects: r['projects'] = []; r['dots'] = [d[:4] + [0] + d[5:] for d in r['dots']]
    stem = os.path.join(out, f'wrapped-{a.year}'); html = stem + '.html'; story = page.page(r); numbers = json.dumps({k: v for k, v in r.items() if k not in ('dots', 'days')}, ensure_ascii=False, indent=1)
    try:
        for old in (f'{stem}-card-story.png', f'{stem}-card-square.png'):
            if os.path.exists(old): os.unlink(old)           # a card from an earlier run would not match this page
        write(html, story); write(stem + '-numbers.json', numbers); cards = picture(html, stem)
    except OSError as e: say(f'Could not write to {out}: {e.strerror}'); return 1
    say(f"{r['prompts']:,} messages, {r['chats']:,} chats, {r['activeDays']} days, {r['agents']['sessions']:,} agents")
    if r['prompts'] < 50 or r['activeDays'] < 5: say('That is very little for a story. Many slides are left out.')
    if len(cards) < 2: say('The card images were not made (it takes an installed Chromium browser). The last slide can save them.')
    print(html); [print(c) for c in cards]
    if not a.no_open:
        opener = {'darwin': 'open', 'win32': 'explorer'}.get(sys.platform, 'xdg-open')
        if shutil.which(opener): subprocess.Popen([opener, html], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    return 0


if __name__ == '__main__': sys.exit(main())

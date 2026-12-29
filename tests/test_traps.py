#!/usr/bin/env python3
"""The behaviours that were decided after the review of December 2026. The number in a test's name is its number in that list.

    python3 tests/test_traps.py                                  checks the scripts folder beside this one
    WRAPPED_SCRIPTS=/other/scripts python3 tests/test_traps.py   checks another copy

Files go into a pretend home, and figures come out of scan.scan, report.build or the command, so a test does not depend on how
the scripts work inside. A part of a test that failed is named in brackets.
"""
import base64, collections, copy, gzip, hashlib, json, os, re, sqlite3, subprocess, sys, tempfile, time, unittest
from datetime import date, datetime, timedelta, timezone
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__)); SCRIPTS = os.path.abspath(os.environ.get('WRAPPED_SCRIPTS') or os.path.join(os.path.dirname(HERE), 'scripts'))
sys.dont_write_bytecode = True; os.environ['PYTHONDONTWRITEBYTECODE'] = '1'
for k in ('CLAUDE_CONFIG_DIR', 'CODEX_HOME', 'GROK_HOME'): os.environ.pop(k, None)          # with one of these set, a real history could be read
sys.path[:0] = [SCRIPTS, HERE, os.path.join(os.path.dirname(SCRIPTS), 'tests')]
import page, report, scan  # noqa: E402  before test_wrapped, which puts its own scripts folder first
from test_wrapped import codex, iso, make_home, ms, put, reply, store, user                 # noqa: E402
sys.path.insert(0, SCRIPTS); assert os.path.samefile(os.path.dirname(scan.__file__), SCRIPTS), f'{scan.__file__} was loaded, not the copy in {SCRIPTS}'

MIN, NOW, COMPACT = 60_000, datetime(2026, 12, 29), dict(separators=(',', ':'))
ONE, TWO = 'aaaaaaaa-1111-4111-8111-aaaaaaaaaaaa', 'bbbbbbbb-2222-4222-8222-bbbbbbbbbbbb'
CURSOR, BROWSER, SAVED = '/.config/Cursor/User/globalStorage/state.vscdb', '/.config/chromium/Default/History', '/.local/share/wrapped/2026.json.gz'
stamp = lambda *a: int(datetime(*a).timestamp() * 1000)                                     # local time in any year. iso and ms only know 2026
when = lambda t: datetime.fromtimestamp(t // 1000, timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.') + f'{t % 1000:03d}Z'
chrome = lambda t: (t + 11644473600000) * 1000


def data(path):
    with open(path, 'rb') as f: return f.read()

def write(path, content):
    with open(path, 'wb') as f: f.write(content)

def around(text, words):
    """'' when the words are not in the text, else the place they are in. A failure then does not print a whole page."""
    i = text.find(words); return '' if i < 0 else text[max(0, i - 80):i + len(words) + 80]


# ── what each tool writes ──
def chat(h, name, *rows):
    """One Claude Code transcript."""
    path = f'{h}/.claude/projects/-g/{name}.jsonl'; put(path, json.loads(json.dumps(rows).replace('/HOME', h))); return path

def seed(h): return chat(h, 'seed', user('seed', iso(2, 10), 'a message that is always there'))

def script(name, a, b, step=10):
    """A session a script started. Its log moves every `step` minutes from a to b."""
    return [dict(r, entrypoint='sdk-cli') for r in [user(name, when(a), 'You are a reviewer', origin=None)] + [reply(f'{name}-{t}', when(t)) for t in range(a + step * MIN, b + 1, step * MIN)]]

def rollout(h, sid, *rows, source='vscode', by='codex_vscode', form=COMPACT):
    put(f'{h}/.codex/sessions/2026/11/05/rollout-{sid}.jsonl', ''.join(json.dumps(r, **form) + '\n' for r in codex(sid, iso(5, 9), source, by, [dict(timestamp=iso(5, 9), type='turn_context', payload=dict(model='gpt-6.2-sol')), *rows])))

turn = lambda t, **p: dict(timestamp=t, type='event_msg', payload=p)
typed = lambda t, text, **item: turn(t, type='item_completed', item=dict(type='UserMessage', content=[dict(type='text', text=text)], **item))
tokens = lambda n=1: dict(input_tokens=1000 * n, cached_input_tokens=600 * n, cache_write_input_tokens=0, output_tokens=50 * n, total_tokens=1050 * n)  # n calls of 1,050
record = lambda t, **id: dict(timestamp=t, type='token_usage_record', payload=dict(usage=tokens(), **id))
count = lambda t, n: turn(t, type='token_count', info=dict(total_token_usage=tokens(n), last_token_usage=tokens()))

def grok(h, sid, said=(), events=(), usage=None):
    d = f'{h}/.grok/sessions/p/{sid}'
    put(d + '/summary.json', json.dumps(dict(info=dict(id=sid, cwd=h), created_at=iso(6, 10), session_kind=None if said else 'headless', current_model_id='grok-4.6'))); put(d + '/events.jsonl', [dict(ts=t, type='e') for t in events])
    put(d + '/updates.jsonl', [dict(timestamp=ms(6, 10, i) // 1000, method='u', params=dict(sessionId=sid, update=dict(sessionUpdate='user_message_chunk', content=dict(type='text', text=x)))) for i, x in enumerate(said)])
    if usage: put(d + '/usage.json', json.dumps(dict(sessionId=sid, updatedAt=iso(6, 10, 30), **usage)))

spent = lambda usd, n=100: dict(modelUsage={'grok-4.6-build': dict(inputTokens=n, cachedReadTokens=0, outputTokens=0, totalTokens=n, costUsdTicks=round(usd * 10**10))})
bubble = lambda id, t, text: (f'bubbleId:c1:{id}', json.dumps(dict(type=1, createdAt=t, text=text)))

def visits(h, *rows):
    """The browser's own history: an address and a time for each visit."""
    urls = sorted({u for u, _ in rows}); store(h + BROWSER, [('create table urls (id, url)', list(enumerate(urls, 1))), ('create table visits (url, visit_time)', [(urls.index(u) + 1, chrome(t)) for u, t in rows])])

def archived(h, *ids): store(h + '/.config/Code/User/globalStorage/state.vscdb', [('create table ItemTable (key, value)', [('Anthropic.claude-code', json.dumps(dict(hiddenSessionIds=ids)))])])


# ── what comes out ──
def year(h, web=False): return report.build(scan.scan(h, web=web, workers=2), 2026, now=NOW)

def of(r, tool, key='prompts'): return next((t[key] for t in r['tools'] if t['id'] == tool), 0)

def totals(r): return r['prompts'], r['chats'], r['activeDays'], r['agents']['sessions'], r['spend']['usd'], {t['id']: (t['prompts'], t['chats'], t['agents']) for t in r['tools']}

def state(h):
    """Every file and folder a tool made: when it changed, and what is in it."""
    seen = {}
    for d, dirs, files in os.walk(h):
        if d == h: dirs[:] = [x for x in dirs if x not in ('out', '.local')]                # these two are the command's own
        else: seen[d[len(h):]] = os.stat(d).st_mtime_ns
        for p in (os.path.join(d, f) for f in files): seen[p[len(h):]] = os.stat(p).st_mtime_ns, hashlib.md5(data(p)).hexdigest()
    return seen

def missing(r): lost, undated = (r['coverage'].get(k) or 0 for k in ('lost', 'undated')); return lost, undated if isinstance(undated, int) else len(undated)

def touched(h, before): after = state(h); return sorted(p for p in before.keys() | after.keys() if before.get(p) != after.get(p))


class Decided(unittest.TestCase):
    maxDiff = None

    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory(prefix='wrapped-traps-', ignore_cleanup_errors=True); cls.addClassCleanup(tmp.cleanup); cls.root, cls.made = os.path.realpath(tmp.name), 0
        for d in ('bin', 'nobody', 'tmp'): os.mkdir(f'{cls.root}/{d}')
        nobody = mock.patch.dict(os.environ, HOME=cls.root + '/nobody'); nobody.start(); cls.addClassCleanup(nobody.stop)          # an empty folder, so a slip can not reach a real history

    def home(self, name='home'):
        """An empty pretend home, alone in its own folder."""
        Decided.made += 1; h = f'{self.root}/{self.made}/{name}'; os.makedirs(h); return h

    def start(self, h, *flags, year=2026, env={}, **more):
        """The command. Its PATH is empty, so no browser draws the card, and its HOME is not the home it is asked to read."""
        clean = {**{k: v for k, v in os.environ.items() if not k.startswith('XDG_')}, 'PATH': self.root + '/bin', 'TMPDIR': self.root + '/tmp', **env}
        return subprocess.Popen([sys.executable, SCRIPTS + '/wrapped.py', '--home', h, '--no-open', '--year', str(year), '--out', h + '/out', *flags], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding='utf-8', errors='replace', env=clean, **more)

    def go(self, h, *flags, year=2026, **more):
        """Runs the command and returns the figures inside the page it wrote."""
        p = self.start(h, *flags, year=year, **more); err = p.communicate(timeout=60)[1]; self.assertEqual(p.returncode, 0, err[-700:])
        return json.loads(re.search(r'<script[^>]*\bid="data"[^>]*>(.*?)</script>', data(f'{h}/out/wrapped-{year}.html').decode(), re.S).group(1))

    # ── saved counts, files and privacy ──
    def test_01_a_saved_file_that_can_not_be_read_is_set_aside_as_it_was(self):
        h = self.home(); seed(h); self.go(h); saved = h + SAVED; d, name = os.path.split(saved); good = data(saved); aside = lambda: {data(f'{d}/{n}') for n in os.listdir(d) if n != name}
        for what, bad in {'garbage': b'not a gzip file', 'cut at its end': good[:-3], 'cut in the middle': good[:len(good) // 2], 'garbage in the middle': good[:10] + b'\xff' * 40, 'half a JSON inside': gzip.compress(b'{"prompts": [')}.items():
            with self.subTest(what): write(saved, bad); self.assertEqual(self.go(h)['prompts'], 1); self.assertIn(bad, aside()); self.assertNotEqual(data(saved), bad)
        with self.subTest('a second one does not replace the first'):
            write(saved, b'the first'); self.go(h); time.sleep(1.1); write(saved, b'the second'); self.go(h); self.assertLessEqual({b'the first', b'the second'}, aside())
        if os.geteuid():
            with self.subTest('no permission to read it'):
                write(saved, good); os.chmod(saved, 0); self.assertEqual(self.go(h)['prompts'], 1)
                for n in os.listdir(d): os.chmod(f'{d}/{n}', 0o600)
                self.assertIn(good, aside())

    def test_02_no_web_leaves_out_browser_chats_that_an_earlier_run_saved(self):
        h = self.home(); seed(h); visits(h, (f'https://chatgpt.com/c/{ONE}', ms(3, 9))); r = self.go(h); self.assertEqual((r['chats'], r['activeDays'], of(r, 'chatgpt', 'chats')), (2, 2, 1))
        r = self.go(h, '--no-web'); self.assertEqual((r['chats'], r['activeDays'], of(r, 'chatgpt', 'chats')), (1, 1, 0)); self.assertFalse(r['coverage'].get('web'))

    def test_03_short_words_are_saved_only_when_really_sent_five_times_that_year(self):
        h = self.home(); four = [user(f'v{i}', iso(4, 10 + i), 'violet door') for i in range(4)]
        for i in range(6): chat(h, f'copy{i}', user(f'o{min(i, 4)}', iso(3, 10), 'orchid pass'))  # sent once, in six resumed files: five ids, one of them twice
        chat(h, 'before', *[user(f'b{i}', f'2025-12-31T12:0{i}:00.000Z', 'solo word') for i in range(4)], user('b4', iso(2, 10), 'solo word'))  # four of the five were last year
        chat(h, 'four', *four); chat(h, 'again', *[dict(r, uuid=r['uuid'] + '-copy') for r in four]); chat(h, 'five', *[user(f'a{i}', iso(5, 10 + i), 'amber lamp') for i in range(5)])
        for run in ('the first run', 'the next run'):
            r = self.go(h); kept = gzip.decompress(data(h + SAVED)).decode()
            with self.subTest(run, words='amber lamp'): self.assertEqual([(s['text'], s['n']) for s in r['said']], [('amber lamp', 5)]); self.assertTrue(around(kept, 'amber lamp'))
            for rare in ('orchid pass', 'solo word', 'violet door'):
                with self.subTest(run, words=rare): self.assertEqual(around(kept, rare), '')

    @unittest.skipUnless(os.geteuid(), 'root can read every file')
    def test_04_the_path_of_the_home_folder_is_not_in_the_page_or_the_numbers(self):
        h = self.home(); make_home(h); seed(h); files = [os.path.join(d, f) for d, _, names in os.walk(h) for f in names if f != 'seed.jsonl']
        for what, closed in (('every file can be read', ()), ('only one file can be read', files)):
            for p in closed: os.chmod(p, 0)
            self.go(h)
            for name in ('wrapped-2026.html', 'wrapped-2026-numbers.json'):
                with self.subTest(what, file=name): self.assertIn(name, os.listdir(h + '/out')); self.assertEqual(around(data(f'{h}/out/{name}').decode(), h), '')

    def test_05_reading_changes_nothing_in_the_history_folders(self):
        h = self.home(); make_home(h); store(h + '/.cursor/chats/a/b/store.db', [('create table meta (key, value)', [('0', json.dumps(dict(agentId='x1', createdAt=ms(2, 9), lastUsedModel='composer-2')).encode().hex())])]); plain = totals(year(h, web=True))
        for p in [os.path.join(d, f) for d, _, files in os.walk(h) for f in files if f.endswith(('.vscdb', '.db')) or f == 'History']: con = sqlite3.connect(p); con.execute('pragma journal_mode=wal'); con.execute('create table later (a)'); con.commit(); con.close()
        self.assertEqual([p for p in state(h) if p.endswith(('-wal', '-shm'))], []); before = state(h)            # they were all closed cleanly
        raw = scan.scan(h, workers=2); self.assertEqual(touched(h, before), []); self.assertEqual(raw['failed'], []); self.assertEqual(totals(report.build(raw, 2026, now=NOW)), plain)
        self.go(h); self.assertEqual(touched(h, before), [])

    def test_05_a_home_folder_with_an_unusual_name_works(self):
        h = self.home(); make_home(h); plain = totals(self.go(h))
        for name in ('a#3', 'a[1]', 'a b', 'שלום', ' #1 [שלום] b'):
            with self.subTest(name): h = self.home(name); make_home(h); before = state(h); r = self.go(h); self.assertFalse(r['coverage'].get('failed')); self.assertEqual(totals(r), plain); self.assertEqual(touched(h, before), []); self.assertEqual(os.listdir(os.path.dirname(h)), [name])

    def test_06_rows_of_a_program_that_is_still_open_are_counted(self):
        def still_open(path, *rows, lock='normal'):
            con = sqlite3.connect(path); self.addCleanup(con.close); con.execute('pragma locking_mode=' + lock); con.execute('pragma journal_mode=wal'); con.execute('pragma wal_autocheckpoint=0')
            for table, row in rows: con.execute(f'insert into {table} values (?, ?)', row)
            con.commit(); self.assertGreater(os.path.getsize(path + '-wal'), 0)
        with self.subTest('Cursor'):
            h = self.home(); store(h + CURSOR, [('create table cursorDiskKV (key, value)', [bubble('b1', iso(2, 10), 'an older message')])]); still_open(h + CURSOR, ('cursorDiskKV', bubble('b2', iso(2, 11), 'a new one'))); self.assertEqual(of(self.go(h), 'cursor'), 2)
        for what, lock in (('a browser', 'normal'), ('a browser that keeps its file locked', 'exclusive')):
            with self.subTest(what): h = self.home(); seed(h); visits(h, (f'https://chatgpt.com/c/{ONE}', ms(2, 10))); still_open(h + BROWSER, ('urls', (2, f'https://chatgpt.com/c/{TWO}')), ('visits', (2, chrome(ms(2, 11)))), lock=lock); self.assertEqual(of(self.go(h), 'chatgpt', 'chats'), 2)

    def test_07_runs_that_overlap_lose_nothing(self):
        homes, shared = [self.home() for _ in range(5)], self.home()                        # five homes that share one folder of saved counts
        for i, h in enumerate(homes): chat(h, f'own{i}', user(f'own{i}', iso(2 + i, 10), f'message number {i}')); os.makedirs(h + '/.local/share'); os.symlink(shared, h + '/.local/share/wrapped')
        big = chat(homes[0], 'big', *[reply(f'r{k}', iso(1, 10, k // 60 % 60, k % 60)) for k in range(5000)]); self.go(homes[0]); os.remove(big)  # a large file takes long enough to read and save that the five really overlap
        ran = [self.start(h) for h in homes]; said = [p.communicate(timeout=60)[1][-300:] for p in ran]; self.assertEqual([p.returncode for p in ran], [0] * 5, said)
        self.assertEqual(self.go(homes[0])['prompts'], 5)

    # ── who wrote it, and what is one message ──
    def test_08_your_own_chats_are_never_agents(self):
        h = self.home(); chat(h, 'later', user('u9', iso(2, 14), 'four hours later'))
        for i in range(3): chat(h, f'c{i}', user(f'u{i}', iso(2, 9, 50 + i), f'question {i}'), *[reply(f'm{i}-{j}', when(ms(2, 9, 50 + i) + j * 10 * MIN)) for j in range(1, 61)])  # ten hours of answers each
        with self.subTest('nothing but your chats'): r = year(h); self.assertEqual((r['peak'], r['away'], r['workday'], r['agents']['sessions'], r['agents']['hours']), (None, None, None, 0, 0))
        with self.subTest('beside two real agents'):
            for i in range(2): chat(h, f's{i}', *script(f's{i}', ms(2, 11), ms(2, 12)))
            r = year(h); self.assertEqual((r['peak']['agents'], r['away'], r['workday'], r['agents']['sessions'], r['agents']['hours']), (2, None, None, 2, 2))

    def test_09_only_a_double_click_or_a_copy_is_the_same_message(self):
        said = lambda id, second, text='go on': user(f'{id}{second}', when(ms(3, 10) + int(second * 1000)), text); alike = 'please read the whole of this brief before you begin, and once you are done with it all, '
        for what, files, expected in (('different messages, a second apart', [[said('a', i, x) for i, x in enumerate(('yes', 'stop', 'no', 'wait', 'go on'))]], (5, 1)),
                                      ('long ones that begin alike, a second apart', [[said('a', 0, alike + 'start'), said('a', 1, alike + 'stop')]], (2, 1)),
                                      ('a double click', [[said('a', 0), said('a', 1), said('a', 1.9)]], (1, 1)),
                                      ('again after three seconds, and after nine', [[said('a', 0), said('a', 3), said('a', 9)]], (3, 1)),
                                      ('the same instant in two files', [[said('a', 0)], [said('b', 0)]], (1, 1)),
                                      ('five seconds apart in two files', [[said('a', 0)], [said('b', 5)]], (2, 2))):
            with self.subTest(what):
                h = self.home()
                for i, rows in enumerate(files): chat(h, f'file{i}', *rows)
                r = year(h); self.assertEqual((r['prompts'], r['chats']), expected)
        for what, ids, n in (('Codex wrote one message twice', ('c1', 'c1'), 1), ('Codex wrote two messages', ('c1', 'c2'), 2)):
            with self.subTest(what): h = self.home(); rollout(h, 'x', *[typed(iso(5, 10, 0, 20 * i), 'go on', client_id=c) for i, c in enumerate(ids)]); self.assertEqual(year(h)['prompts'], n)

    def test_10_two_files_with_a_message_in_common_are_one_chat(self):
        now, old = ms(3, 10), stamp(2025, 11, 3, 10)
        for what, id, t, copied, n in (('the same id', 'old', now, now, 3), ('only the id is the same', 'old', now, now + 5000, 3), ('the same text at the same instant', 'copy', now, now, 3), ('the same id, a year before', 'old', old, old, 2), ('the same text at the same instant, a year before', 'copy', old, old, 2)):
            h = self.home(); files = [chat(h, 'a', user('old', when(t), 'how it began'), user('a1', iso(4, 10), 'one way on')), chat(h, 'b', user(id, when(copied), 'how it began'), user('b1', iso(4, 12), 'another way on'))]
            for step in ('from the files', 'the first run', 'the next run', 'after both files are gone'):
                if 'gone' in step: [os.remove(f) for f in files]
                with self.subTest(what, step=step): r = year(h) if step == 'from the files' else self.go(h); self.assertEqual((r['prompts'], r['chats']), (n, 1))

    def test_11_a_message_typed_in_a_terminal_counts_unless_the_transcript_has_it(self):
        pasted = 'a long log that was pasted into the message'
        for what, text, rows, n in (('two equal ones, hours apart', None, [(ms(3, 10), 'gone', 'yes'), (ms(3, 16), 'gone', 'yes')], 2),
                                    ('one that the transcript does not have', 'go', [(ms(3, 10), 'a', 'go'), (ms(3, 13), 'a', 'only in the terminal')], 2),
                                    ('the same text again, hours after the transcript has it', 'go', [(ms(3, 10), 'a', 'go'), (ms(3, 15), 'a', 'go')], 2),
                                    ('the same text within two minutes', 'go', [(ms(3, 10) - 90_000, 'a', 'go')], 1),
                                    ('the same text in another session', 'go', [(ms(3, 10) - 90_000, 'other', 'go')], 2),
                                    ('the same session within ten seconds', pasted, [(ms(3, 10) + 5000, 'a', '[Pasted text #1 +20 lines]')], 1),
                                    ('another session within ten seconds', 'go', [(ms(3, 10) + 5000, 'other', 'something else')], 2)):
            with self.subTest(what):
                h = self.home(); put(h + '/.claude/history.jsonl', [dict(display=x, timestamp=t, project=h + '/Documents/garden', sessionId=s) for t, s, x in rows])
                if text: chat(h, 'a', user('u1', iso(3, 10), text))
                self.assertEqual(year(h)['prompts'], n)

    # ── money and tokens ──
    def test_12_a_grok_session_that_grew_is_billed_at_its_latest_total(self):
        for what, first, then, usd, n in (('one total', dict(session=spent(10.25, 100)), dict(session=spent(20.25, 200)), 20, 200),
                                          ('a list of turns', dict(session=spent(12.25, 120), turns=[dict(spent(10, 100), endedAt=iso(6, 10, 9)), dict(spent(2.25, 20), endedAt=iso(6, 10, 20))]),
                                           dict(session=spent(16.25, 160), turns=[dict(spent(10, 100), endedAt=iso(6, 10, 9)), dict(spent(5.25, 50), endedAt=iso(6, 10, 25)), dict(spent(1, 10), endedAt=iso(6, 10, 30))]), 16, 160)):
            with self.subTest(what):
                h = self.home(); seed(h); grok(h, 'g', usage=first); self.go(h); grok(h, 'g', usage=then)
                for _ in range(2): r = self.go(h); self.assertEqual((r['spend']['usd'], r['tokens']['total']), (usd, n))

    def test_13_a_codex_file_with_an_old_and_a_new_part_is_billed_for_both(self):
        old = [typed(iso(5, 10), 'fix the shop'), count(iso(5, 10, 1), 1), count(iso(5, 10, 2), 1), count(iso(5, 10, 3), 2)]; new = [record(iso(5, 11), response_id='r3'), count(iso(5, 11), 3), record(iso(5, 11, 5), response_id='r4'), count(iso(5, 11, 5), 4)]  # the old part repeats its first count
        with self.subTest('the whole file at once'): h = self.home(); rollout(h, 'x', *old, *new); r = year(h); self.assertEqual((r['tokens']['total'], r['tokens']['written']), (4 * 1050, 4 * 50))
        with self.subTest('a run before the new part was written'): h = self.home(); rollout(h, 'x', *old); self.go(h); rollout(h, 'x', *old, *new); self.assertEqual(self.go(h)['tokens']['total'], 4 * 1050)

    def test_14_each_call_is_billed_once_and_only_a_repeat_is_a_repeat(self):
        with self.subTest('one id in Claude and in Codex'):
            h = self.home(); chat(h, 'a', user('u1', iso(3, 10), 'hello'), reply('msg', iso(3, 10, 1))); rollout(h, 'x', typed(iso(5, 9, 30), 'fix the shop'), record(iso(5, 10), response_id='msg'), count(iso(5, 10), 1)); r = self.go(h); self.assertEqual((of(r, 'claude', 'tokens'), of(r, 'codex', 'tokens')), (1160, 1050))
        with self.subTest('Codex records without an id'):
            h = self.home(); rollout(h, 'x', typed(iso(5, 9, 30), 'fix the shop'), record(iso(5, 10)), count(iso(5, 10), 1), record(iso(5, 10, 5)), count(iso(5, 10, 5), 2)); rollout(h, 'y', typed(iso(5, 9, 40), 'and the garden'), record(iso(5, 10, 9))); self.assertEqual(of(self.go(h), 'codex', 'tokens'), 3 * 1050)
        small, large = (reply('m', iso(3, 10, 1), out=10**6) for _ in range(2)); small['message']['usage'].update(input_tokens=50_000); large['message']['usage'].update(input_tokens=1_050_000); usd = int(report.Prices().of('claude-opus-5-6', (1_050_000, 1000, 0, 50, 10**6)))
        for what, a, b in (('the larger one last', small, large), ('the larger one first', large, small)):
            ask = user('u1', iso(3, 10), 'hello')
            with self.subTest(what): h = self.home(); chat(h, 'a', ask, a, b); self.assertEqual(year(h)['spend']['usd'], usd)
            with self.subTest(what, seen='in two runs'): h = self.home(); chat(h, 'a', ask, a); self.go(h); chat(h, 'a', ask, b); self.assertEqual(self.go(h)['spend']['usd'], usd)

    def test_15_cache_writes_named_only_in_the_details_are_billed(self):
        for what, model, tok in (('billed', 'claude-opus-5-6', (0, 0, 2_050_000, 0, 0)), ('make a prompt long', 'claude-haiku-5-5', (99_000, 0, 2000, 0, 2_100_000))):
            with self.subTest(what):
                h = self.home(); r = reply('m', iso(3, 10, 1), model); r['message']['usage'] = dict(input_tokens=tok[0], cache_read_input_tokens=0, cache_creation=dict(ephemeral_5m_input_tokens=tok[2], ephemeral_1h_input_tokens=0), output_tokens=tok[4])
                chat(h, 'a', user('u1', iso(3, 10), 'hello'), r); r = year(h); self.assertEqual((r['tokens']['total'], r['spend']['usd']), (sum(tok), int(report.Prices().of(model, tok))))

    # ── days and hours ──
    def test_16_the_year_runs_from_new_years_day_at_six(self):
        h = self.home(); chat(h, 'edge', *[user(f'e{i}', when(stamp(*t)), f'message number {i}') for i, t in enumerate([(2025, 1, 1, 5, 59), (2025, 1, 1, 6), (2026, 1, 1, 5, 59), (2026, 1, 1, 6)])])
        chat(h, 'work1', *script('w1', stamp(2024, 12, 30, 20), stamp(2025, 1, 1, 10))); chat(h, 'work2', *script('w2', stamp(2025, 12, 31, 23), stamp(2026, 1, 1, 8))); raw = scan.scan(h, web=False, workers=2)
        for y, days, n, hours in ((2024, ('2024-12-31', '2024-12-31'), 1, 34), (2025, ('2025-01-01', '2025-12-31'), 2, 4 + 7), (2026, ('2026-01-01', '2026-01-01'), 1, 2)):
            for how in ('from the files', 'the command'):
                with self.subTest(y, how=how):
                    r = report.build(copy.deepcopy(raw), y, now=NOW) if 'files' in how else self.go(h, year=y); self.assertIsNotNone(r); self.assertEqual(((r['since'], r['until']), r['prompts'], r['agents']['hours']), (days, n, hours))

    def test_17_noon_is_noon_on_the_days_the_clock_changes(self):
        h = self.home(); chat(h, 'a', *[user(f'{mo}-{hour}', iso(d, hour, mo=mo), f'at {hour} in month {mo}') for d, mo in ((27, 3), (25, 10)) for hour in (12, 23)]); self.assertEqual([d[1] for d in year(h)['dots']], [720, 1380, 720, 1380])

    # ── reading each format ──
    def test_18_codex_rows_are_read_in_any_spacing_and_order(self):
        def read(form):
            h = self.home(); rollout(h, 'x', typed(iso(5, 10), 'fix the shop'), record(iso(5, 10, 5), response_id='r1'), count(iso(5, 10, 5), 1), turn(iso(5, 11), type='user_message', message='thanks'), form=form); rollout(h, 'y', typed(iso(5, 12), 'a brief'), count(iso(5, 12, 5), 1), source='exec', by='codex_exec', form=form); raw = scan.scan(h, web=False, workers=2)
            return dict(prompts=sorted((p['at'], p['chat'], p['words']) for p in raw['prompts']), usage=sorted((u['at'], u['model'], *u['tok']) for u in raw['usage']), runs=sorted((r['a'], r['b'], r['chat'], r['kind']) for r in raw['runs']), agents=[(a['at'], a['chat']) for a in raw['agents']])
        plain = read(COMPACT); self.assertEqual([len(plain[k]) for k in ('prompts', 'usage', 'agents')], [2, 2, 1])
        for what, form in (('with spaces', {}), ('in another order', dict(COMPACT, sort_keys=True)), ('both', dict(sort_keys=True))):
            with self.subTest(what): self.assertEqual(read(form), plain)
        with self.subTest('a message that is exactly session_meta'): h = self.home(); rollout(h, 'x', typed(iso(5, 10), 'session_meta'), turn(iso(5, 11), type='user_message', message='session_meta'), typed(iso(5, 12), 'fine')); self.assertEqual(year(h)['prompts'], 3)

    def test_19_grok_events_out_of_order_are_the_same_work(self):
        def work(*minutes): h = self.home(); grok(h, 'g', events=[iso(6, 10, m) for m in minutes]); return sorted(((r['a'] - ms(6, 10)) // MIN, (r['b'] - ms(6, 10)) // MIN) for r in scan.scan(h, web=False, workers=2)['runs'])
        for order in ((0, 5, 10, 40, 45), (5, 0, 10, 45, 40), (45, 40, 10, 5, 0)):
            with self.subTest(order): self.assertEqual(work(*order), [(0, 10), (40, 45)])

    def test_20_a_transcript_read_in_parts_gives_the_same_records(self):
        h = self.home(); make_home(h); bare = lambda r: {k: v for k, v in r.items() if k not in ('entrypoint', 'cwd', 'promptSource')}; step = lambda n, *a, **k: [reply(f'{a[0]}{i}', iso(8, 10, 8 * (i + 1)), *a[1:], **k) for i in range(n)]
        chat(h, 'named-once', *[r if not i else bare(r) for i, r in enumerate(script('s', ms(8, 10), ms(8, 11), 8))])  # only the first row says a script began it
        chat(h, 'inherited', user('i0', iso(8, 10), 'review this', origin=None), *step(5, 'i')); chat(h, 'brief-later', *step(2, 'l'), user('l9', iso(8, 11), 'review this', origin=None))
        chat(h, 'two-versions', bare(user('o1', iso(8, 9), 'from an old version', origin=None)), *step(2, 'o'), user('o2', iso(8, 11), 'from a new one'))
        chat(h, 'moved', user('v1', iso(8, 9, 55), 'שלום ' * 300), *step(1, 'v'), *[dict(r, cwd='/HOME/Documents/other') for r in step(4, 'w', 'claude-sonnet-5-5') + [user('v2', iso(8, 11), 'in another folder now')]])
        def read(): raw = scan.scan(h, web=False, workers=1); self.assertEqual(raw['failed'], []); return {k: collections.Counter(json.dumps(x, sort_keys=True) for x in raw[k]) for k in ('prompts', 'runs', 'agents', 'usage', 'spawns')}
        whole = read(); self.assertTrue(all(whole.values()))
        for size in (100, 450, 1500, 5000):
            with self.subTest(bytes=size), mock.patch.object(scan, 'CHUNK', size):
                parts = read()
                for k in whole:
                    with self.subTest(kind=k): self.assertEqual((dict(whole[k] - parts[k]), dict(parts[k] - whole[k])), ({}, {}), 'lost, and extra')

    def test_21_who_is_a_person_and_who_is_a_script(self):
        brief = 'You are a senior engineer.\n\n' + '\n'.join(f'{i}. Read part {i} of the code, look for mistakes in it, and write down each one with its line.' for i in range(1, 30))
        for what, make, expected in (('Grok, one short message', lambda h: grok(h, 'g', ['hi']), (1, 1, 0)), ('Grok, one long brief', lambda h: grok(h, 'g', [brief]), (0, 0, 1)),
                                     ('Claude, a script without an answer yet', lambda h: chat(h, 's', *script('s', ms(3, 10), ms(3, 10))), (0, 0, 1)), ('Claude, a script inside the editor without an answer yet', lambda h: chat(h, 's', user('x', iso(3, 10), 'review the code', origin=None)), (0, 0, 1)),
                                     ('Claude, a chat that began on an old version', lambda h: chat(h, 'c', *[dict(user(f'o{i}', iso(3, 10 + i), f'old number {i}', origin=None), promptSource=None) for i in range(2)], user('n', iso(3, 14), 'and a new one')), (3, 1, 0))):
            with self.subTest(what): h = self.home(); seed(h); make(h); r = year(h); self.assertEqual((r['prompts'] - 1, r['chats'] - 1, r['agents']['sessions']), expected)

    def test_22_a_deleted_chat_is_named_beside_the_total_only_when_it_must_be_from_this_year(self):
        for what, first, lost in (('first used this year', '2026-03-01T10:00:00.000Z', 3), ('first used the year before', '2025-03-01T10:00:00.000Z', 0), ('nobody knows', None, 0)):
            with self.subTest(what):
                h = self.home(); seed(h); archived(h, 'gone1', 'gone2', 'gone3')
                if first: put(h + '/.claude.json', json.dumps(dict(firstStartTime=first)))
                r = self.go(h); self.assertEqual((missing(r), r['chats']), ((lost, 3 - lost), 1))

    def test_22_a_chat_that_comes_back_is_no_longer_lost(self):
        for what, first, t, before, chats in (('one that was counted', '2026-03-01T10:00:00.000Z', iso(5, 10), (1, 0), 2), ('one without a date', '2025-03-01T10:00:00.000Z', '2025-05-05T10:00:00.000Z', (0, 1), 1)):
            with self.subTest(what):
                h = self.home(); seed(h); archived(h, 'back'); put(h + '/.claude.json', json.dumps(dict(firstStartTime=first)))
                self.assertEqual(missing(self.go(h)), before); chat(h, 'back', user('b1', t, 'here again')); r = self.go(h); self.assertEqual((missing(r), r['chats']), ((0, 0), chats))

    def test_23_web_chats_are_told_apart_by_address_and_counted_on_each_day(self):
        gpt = 'https://chatgpt.com/g/g-abc123def-guide'
        for what, urls, expected in (('two chats inside one GPT', [f'{gpt}/c/{ONE}', f'{gpt}/c/{TWO}'], {'chatgpt': 2}), ('the front page of a GPT', [gpt], {}), ('a Grok chat', [f'https://grok.com/c/{ONE}'], {'grok.com': 1}), ('a Grok page that is no chat', ['https://grok.com/challenge'], {}), ('one id on two sites', [f'https://chatgpt.com/c/{ONE}', f'https://claude.ai/chat/{ONE}'], {'chatgpt': 1, 'claude.ai': 1})):
            with self.subTest(what): h = self.home(); seed(h); visits(h, *[(u, ms(3, 9)) for u in urls]); self.assertEqual({t['id']: t['chats'] for t in self.go(h)['tools'] if t['id'] != 'claude'}, expected)
        with self.subTest('one chat, opened on three days'): h = self.home(); seed(h); visits(h, *[(f'https://chatgpt.com/c/{ONE}', ms(d, 12)) for d in (3, 4, 5)]); r = self.go(h); self.assertEqual((r['chats'], r['activeDays'], r['streak']['days']), (2, 4, 4))

    def test_24_a_broken_source_is_named(self):
        for what, path, name in (('the log of Gemini', '/.gemini/tmp/z/logs.json', 'gemini'), ('a chat of Gemini', '/.gemini/tmp/z/chats/session-1.json', 'gemini'), ('a browser', BROWSER, r'read_web|\bweb\b|browser|chrom|(?-i:\bHistory\b)')):
            h = self.home(); put(h + path, '[{"type":"user",')                              # and nothing else in this home
            with self.subTest(what, where='failed'): self.assertRegex('\n'.join(map(str, scan.scan(h, workers=2)['failed'])), f'(?i:{name})')
            with self.subTest(what, where='stderr'): self.assertRegex(self.start(h).communicate(timeout=60)[1], f'(?i:{name})')

    def test_25_an_impossible_row_loses_only_itself(self):
        a, b = [user('u1', iso(3, 10), 'the first'), reply('r1', iso(3, 10, 1))], [user('u2', iso(3, 12), 'the last'), reply('r2', iso(3, 12, 1))]
        def fill(h, day=(), row=()): chat(h, 'a', *a, *row, *b); put(h + '/.claude/stats-cache.json', json.dumps(dict(dailyActivity=[dict(date=d, messageCount=9) for d in (*day, '2026-06-07')], dailyModelTokens=[])))
        for what, bad in (('a day that does not exist', dict(day=['2026-02-30'])), ('a token count that is text', dict(row=[reply('bad', iso(3, 11), out='many')])), ('an origin that is text', dict(row=[dict(user('bad', iso(3, 11), 'a broken row'), origin='human')]))):
            h = self.home()
            for step, rows in (('with the row', bad), ('after the row is gone', {})):
                with self.subTest(what, step=step): fill(h, **rows); r = self.go(h); self.assertEqual((r['prompts'], r['activeDays'], r['tokens']['written']), (2, 2, 200))

    def test_26_a_home_that_was_asked_for_ignores_the_variables_of_the_tools(self):
        h, other = self.home(), self.home(); make_home(other); seed(h); rollout(h, 'x', typed(iso(5, 10), 'fix the shop')); grok(h, 'g', ['hello there', 'what is new'])
        r = self.go(h, env=dict(CLAUDE_CONFIG_DIR=other + '/.claude', CODEX_HOME=other + '/.codex', GROK_HOME=other + '/.grok')); self.assertEqual({t['id']: t['prompts'] for t in r['tools']}, dict(claude=1, codex=1, grok=2))

    def test_26_a_link_to_nowhere_among_codex_sessions_is_skipped(self):
        h = self.home(); rollout(h, 'x', typed(iso(5, 10), 'fix the shop')); os.symlink(h + '/nowhere.jsonl', h + '/.codex/sessions/2026/11/05/rollout-gone.jsonl'); self.assertEqual(self.go(h)['prompts'], 1)

    def test_27_a_failed_write_leaves_no_temporary_file(self):
        def full_disk(): import resource; resource.setrlimit(resource.RLIMIT_FSIZE, (2048, 2048))  # no file can grow past 2 KB, which stops the page and not the saved counts
        for what, mode, limit in (('a folder that can not be written', 0o500, None), ('a full disk', 0o700, full_disk)):
            if limit is None and not os.geteuid(): continue
            with self.subTest(what):
                h, tmp = self.home(), self.home(); seed(h); self.go(h); chat(h, 'new', user('n1', iso(3, 10), 'a new message')); files = lambda: sorted(os.path.join(d, f) for x in (h, tmp) for d, dirs, names in os.walk(x) for f in dirs + names); before, old = files(), data(h + '/out/wrapped-2026.html')
                os.chmod(h + '/out', mode)
                try: self.start(h, env=dict(TMPDIR=tmp), preexec_fn=limit).communicate(timeout=60)
                finally: os.chmod(h + '/out', 0o700)
                self.assertEqual(files(), before); self.assertTrue(data(h + '/out/wrapped-2026.html') == old, 'the write did not fail')

    # ── what the figures say ──
    def test_28_a_message_at_two_at_night_and_its_day_in_the_summary_are_one_day(self):
        h = self.home(); chat(h, 'a', user('m', iso(4, 2), 'still awake')); put(h + '/.claude/stats-cache.json', json.dumps(dict(dailyActivity=[dict(date='2026-11-04', messageCount=1)]))); r = year(h); self.assertEqual((r['activeDays'], r['since'], r['until'], r['streak']['days']), (1, '2026-11-03', '2026-11-03', 1))

    def test_29_an_answer_a_day_later_gives_a_message_no_model(self):
        first, second, answer = user('u1', iso(2, 10), 'is anyone there'), user('u2', iso(3, 10, 1), 'and now'), reply('m', iso(3, 10, 2), 'claude-sonnet-5-5')
        for what, rows, days in (('alone', [first, answer], []), ('with a second message', [first, second, answer], ['Sonnet 5.5'])):
            with self.subTest(what): h = self.home(); chat(h, 'a', *rows); r = year(h); self.assertEqual(([n for _, n in r['mainModel']['days']], [(m['name'], m['first']) for m in r['models']]), (days, [('Sonnet 5.5', '2026-11-03')]))

    def test_30_every_model_without_a_price_is_listed(self):
        with self.subTest('twelve of them'): h = self.home(); chat(h, 'a', user('u1', iso(3, 10), 'hello'), *[reply(f'r{i}', iso(3, 10, i + 1), f'mystery-{i}') for i in range(12)]); self.assertEqual({*year(h)['spend']['unpriced']}, {f'mystery-{i}' for i in range(12)})
        with self.subTest('Grok without a cost'): h = self.home(); seed(h); grok(h, 'g', usage=dict(session=dict(modelUsage={'grok-9.9-build': dict(inputTokens=100, outputTokens=5, totalTokens=105)}))); unpriced = [*year(h)['spend']['unpriced']]; self.assertTrue(any('9.9' in name for name in unpriced), unpriced)

    def test_31_yes_with_pasted_text_is_not_a_yes(self):
        h = self.home(); chat(h, 'a', *[user(f'p{i}', iso(3, 10, i), f'yes <pasted_content id="{i}">another log, number {i}</pasted_content id="{i}">') for i in range(12)], *[user(f'y{i}', iso(3, 12, i), 'yes') for i in range(5)]); r = year(h); self.assertEqual((r['prompts'], [(s['text'], s['n']) for s in r['said']]), (17, [('yes', 5)]))

    def test_32_no_name_can_break_the_page(self):
        def named(block):
            try: return json.loads(block)['name']
            except ValueError: return 'not JSON: ' + block[:60]
        h = self.home(); seed(h); r = year(h); inside = lambda tag, out: re.findall(rf'<{tag}>(.*?)</{tag}>', out, re.S); plain = page.page(dict(r, name='Dana'))
        for name in ('__SCRIPT__', '__DATA__', '__STYLE__', '__TITLE__', '__SCRIPT_HASH__', '__STYLE_HASH__', '</script><script>alert(1)</script>', '</title><script>alert(1)</script>', 'דנה "ד" & <b>'):
            with self.subTest(name):
                out = page.page(dict(r, name=name)); self.assertEqual([named(x) for x in re.findall(r'<script[^>]*\bid="data"[^>]*>(.*?)</script>', out, re.S)], [name]); self.assertEqual(out.count('<script'), plain.count('<script')); policy = re.search(r'Content-Security-Policy" content="([^"]*)"', out).group(1)
                for tag in ('script', 'style'): self.assertTrue(inside(tag, out) == inside(tag, plain) != [], f'the {tag} is not the one of a plain name'); self.assertIn(f"{tag}-src 'sha256-{base64.b64encode(hashlib.sha256(inside(tag, out)[0].encode()).digest()).decode()}'", policy)

    def test_33_the_money_is_rounded_down(self):
        for usd, shown in ((19.6, 19), (0.9, 0), (20.25, 20)):
            with self.subTest(usd): h = self.home(); seed(h); grok(h, 'g', usage=dict(session=spent(usd))); self.assertEqual(year(h)['spend']['usd'], shown)

    def test_34_a_break_counts_sessions_and_not_stretches_of_work(self):
        h = self.home(); chat(h, 'me', user('u1', iso(2, 10), 'begin'), user('u2', iso(2, 14), 'back again'))
        for i in range(2): chat(h, f's{i}', *[r for k in range(4) for r in script(f's{i}-{k}', ms(2, 10 + k, 5), ms(2, 10 + k, 50), 5)])  # two sessions, each with four stretches of 45 minutes
        r = year(h); self.assertEqual((r['away']['sessions'], r['away']['hours'], r['agents']['sessions']), (2, 6, 2))

    def test_35_only_a_year_that_was_half_full_is_called_regular(self):
        with self.subTest('three messages on one day'): h = self.home(); chat(h, 'a', *[user(f'u{i}', iso(2, 10, i), f'message number {i}') for i in range(3)]); self.assertNotEqual((year(h)['title'] or {}).get('id'), 'regular')
        with self.subTest('five days of every week'):  # noon from Sunday to Thursday says nothing about nights, mornings, weekends or a long streak
            h = self.home(); days = [d for d in (date(2026, 1, 4) + timedelta(n) for n in range(350)) if d.weekday() not in (4, 5)]
            for d in days: chat(h, f'{d}', user(f'{d}', when(stamp(d.year, d.month, d.day, 12)), f'the message of {d}'))
            r = year(h); self.assertEqual((r['activeDays'], r['title']['id']), (len(days), 'regular'))


if __name__ == '__main__': unittest.main(verbosity=1)

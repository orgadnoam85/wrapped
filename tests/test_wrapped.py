#!/usr/bin/env python3
"""Builds a pretend home with every tool in it, including each trap that once made a number wrong, and checks the counts.

    python3 tests/test_wrapped.py
"""
import base64, gzip, hashlib, json, os, re, sqlite3, subprocess, sys, tempfile, unittest
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__)); SCRIPTS = os.path.join(os.path.dirname(HERE), 'scripts')
sys.dont_write_bytecode = True; sys.path.insert(0, SCRIPTS); os.environ['TZ'] = 'Asia/Jerusalem'
import time; time.tzset()
import page, report, scan, wrapped                                               # noqa: E402

SECRET = 'zebra-hunter-SECRET-token'
iso = lambda d, h, m=0, s=0, mo=11: datetime(2026, mo, d, h, m, s).astimezone(timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.000Z')
ms = lambda *a, **k: int(datetime.fromisoformat(iso(*a, **k)[:-5] + '+00:00').timestamp() * 1000)


def data(path):
    with open(path, 'rb') as f: return f.read()

def text(path): return data(path).decode()

def put(path, rows):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w') as f: f.write(rows if isinstance(rows, str) else ''.join(json.dumps(r, separators=(',', ':'), ensure_ascii=False) + '\n' for r in rows))

def store(path, tables):
    os.makedirs(os.path.dirname(path), exist_ok=True); con = sqlite3.connect(path)
    for sql, rows in tables:
        con.execute(sql); name = sql.split('(')[0].split()[-1]
        for r in rows: con.execute(f"insert into {name} values ({','.join('?' * len(r))})", r)
    con.commit(); con.close()

def user(uid, t, text, origin='human', **more):
    return dict(parentUuid=None, isSidechain=False, type='user', message=dict(role='user', content=text), uuid=uid, timestamp=t, cwd='/HOME/Documents/garden/sub', sessionId='s', entrypoint='claude-vscode', promptSource='sdk', **({'origin': {'kind': origin}} if origin else {}), **more)

def reply(mid, t, model='claude-opus-5-6', out=100, content='ok', **usage):
    return dict(type='assistant', message=dict(id=mid, model=model, role='assistant', content=[dict(type='text', text=content)], usage=dict(input_tokens=10, cache_read_input_tokens=1000, cache_creation_input_tokens=50, cache_creation=dict(ephemeral_1h_input_tokens=50, ephemeral_5m_input_tokens=0), output_tokens=out, **usage)), uuid=mid + str(out), timestamp=t, cwd='/HOME/Documents/garden/sub', entrypoint='claude-vscode')

def codex(sid, t, source, originator, body):
    return [dict(timestamp=t, type='session_meta', payload=dict(id=sid, cwd='/HOME/Desktop/shop', originator=originator, source=source))] + body

def field(n, v):
    """One protobuf field: a number or bytes."""
    def var(x):
        out = b''
        while x > 127: out += bytes([x & 127 | 128]); x >>= 7
        return out + bytes([x])
    return var(n << 3) + var(v) if isinstance(v, int) else var(n << 3 | 2) + var(len(v)) + v


def make_home(h):
    cl, cx, gr = h + '/.claude', h + '/.codex/sessions/2026/11/05', h + '/.grok/sessions/p'
    fix = lambda rows: json.loads(json.dumps(rows).replace('/HOME', h))
    chat = [user('u1', iso(3, 10), f'please build it {SECRET}'), reply('m1', iso(3, 10, 1), out=5), reply('m1', iso(3, 10, 1, 5), out=100),          # one answer, written twice as it grew
            dict(user('t1', iso(3, 10, 2), ''), message=dict(role='user', content=[dict(type='tool_result', content='x')])),
            user('n1', iso(3, 10, 3), '<task-notification>done</task-notification>', origin='task-notification'), user('p1', iso(3, 10, 4), 'hello from another agent', origin='peer'),
            user('meta', iso(3, 10, 5), 'app text', isMeta=True), dict(user('c1', iso(3, 10, 6), '<command-name>/model</command-name><command-args>opus</command-args>', origin=None), promptSource=None),
            user('c2', iso(3, 10, 7), '<command-name>/loop</command-name><command-args>check the build now</command-args>'),
            dict(type='attachment', attachment=dict(type='queued_command', prompt=[dict(type='text', text='also this')], commandMode='prompt', origin=dict(kind='human')), uuid='q1', timestamp=iso(3, 10, 8), entrypoint='claude-vscode', cwd=h),
            user('u2', iso(3, 10, 9), f'<pasted_content id="ab">long log {SECRET}</pasted_content id="ab">'), user('u3', iso(3, 10, 10), '?'), user('u4', iso(3, 10, 11), '??'),
            reply('m2', iso(3, 10, 12), out=10, iterations=[dict(type='message', output_tokens=10), dict(type='advisor_message', model='claude-fable-5-2', input_tokens=1000, output_tokens=100)]),
            user('u5', iso(4, 2, 0), 'late night message')]                       # belongs to November 3
    put(cl + '/projects/-g/chat1.jsonl', fix(chat))
    put(cl + '/projects/-g/fork1.jsonl', fix([dict(r, uuid=r['uuid'] + '-copy') for r in chat] + [user('u6', iso(4, 11), 'go on in the copy')]))    # resumed: the old rows are copied
    put(cl + '/projects/-g/script1.jsonl', fix([user('x1', iso(4, 12), 'You are a reviewer', origin=None), reply('m3', iso(4, 12, 5), 'claude-sonnet-5-6')]))      # started by a script that inherited the editor's name
    put(cl + '/projects/-g/head1.jsonl', fix([dict(user('x2', iso(4, 13), 'run'), entrypoint='sdk-cli'), dict(reply('m4', iso(4, 13, 5)), entrypoint='sdk-cli')]))
    put(cl + '/projects/-g/old1.jsonl', fix([dict(user('o1', iso(5, 9), 'from an old version', origin=None), promptSource=None), reply('m5', iso(5, 9, 1))]))
    put(cl + '/projects/-g/chat1/subagents/agent-a1.jsonl', fix([dict(user('a1', iso(3, 10, 2), 'task'), isSidechain=True), reply('m6', iso(3, 10, 6), 'claude-haiku-5-5')]))
    put(cl + '/projects/-g/chat1/subagents/agent-a2.jsonl', fix([dict(user('b1', iso(3, 11), 'long task'), isSidechain=True)] + [dict(reply(f'long{i}', iso(3, 11, i * 7), 'claude-haiku-5-5', out=0), message=dict(id=f'long{i}', model='claude-haiku-5-5', content=[], usage={})) for i in range(1, 8)]))      # 49 minutes, a row every 7
    put(cl + '/projects/-g/chat1/subagents/workflows/w/journal.jsonl', [dict(timestamp=iso(3, 10), type='user')])
    put(h + '/.claude.json', json.dumps(dict(firstStartTime=iso(1, 9, mo=4))))
    put(cl + '/history.jsonl', [dict(display='typed in a terminal', timestamp=ms(1, 9), project=h + '/Documents/garden', sessionId='gone9'), dict(display='/clear', timestamp=ms(1, 9, 5), sessionId='gone9')])
    put(cl + '/stats-cache.json', json.dumps(dict(dailyActivity=[dict(date='2026-06-07', messageCount=9), dict(date='2026-06-08', messageCount=0)], dailyModelTokens=[dict(date='2026-06-07', tokensByModel={'claude-opus-4-8': 5, 'claude-haiku-4-5-20251001': 2})])))
    turn = lambda t, **p: dict(timestamp=t, type='event_msg', payload=p); use = dict(input_tokens=1000, cached_input_tokens=600, cache_write_input_tokens=0, output_tokens=50, total_tokens=1050)
    said = lambda t, text: turn(t, type='item_completed', item=dict(type='UserMessage', content=[dict(type='text', text=text)])); ctx = lambda t, m: dict(timestamp=t, type='turn_context', payload=dict(model=m))
    both = lambda t, rid: [dict(timestamp=t, type='token_usage_record', payload=dict(response_id=rid, usage=use)), turn(t, type='token_count', info=dict(total_token_usage=use, last_token_usage=use))]
    ide = '# Context from my IDE setup:\n\n## Open tabs:\n- a\n\n## My request for Codex:\nfix the shop'
    put(cx + '/rollout-1.jsonl', fix(codex('cx1', iso(5, 14), 'vscode', 'codex_vscode', [ctx(iso(5, 14), 'gpt-6.2-sol'), said(iso(5, 14, 1), ide), *both(iso(5, 14, 2), 'r1'), said(iso(5, 14, 3), 'thanks a lot')])))
    put(cx + '/rollout-2.jsonl', fix(codex('cx2', iso(5, 15), 'exec', 'codex_exec', [ctx(iso(5, 15), 'gpt-6.3-astra'), said(iso(5, 15, 1), 'a brief'), *both(iso(5, 15, 5), 'r2')])))
    put(cx + '/rollout-3.jsonl', fix(codex('cx3', iso(5, 15, 2), dict(subagent=dict(thread_spawn=dict(parent_thread_id='cx2'))), 'codex_exec', [ctx(iso(5, 15, 2), 'gpt-6.2-sol'), *both(iso(5, 15, 4), 'r3')])))
    put(cx + '/rollout-4.jsonl', fix(codex('cx4', iso(5, 16), 'exec', 'codex_exec', [ctx(iso(5, 16), 'gpt-6.2-sol'), turn(iso(5, 16, 1), type='token_count', info=dict(total_token_usage=use, last_token_usage=use)), turn(iso(5, 16, 2), type='token_count', info=dict(total_token_usage=use, last_token_usage=use))])))   # an old version repeats its last count
    ev = lambda *t: [dict(ts=x, type='e') for x in t]
    for sid, kind, extra in (('g1', 'headless', []), ('g2', None, [f'find a bug {SECRET}', '?', '<monitor-event>x</monitor-event>', '2 monitor events from 2 monitors (use', 'what is new']), ('g3', None, ['# One long brief'])):
        put(f'{gr}/{sid}/summary.json', json.dumps(dict(info=dict(id=sid, cwd=h), created_at=iso(6, 10), session_kind=kind, current_model_id='grok-4.6'))); put(f'{gr}/{sid}/events.jsonl', ev(iso(6, 10), iso(6, 10, 5), iso(6, 10, 30), iso(6, 10, 32)))
        put(f'{gr}/{sid}/updates.jsonl', [dict(timestamp=ms(6, 10, i) // 1000, method='u', params=dict(sessionId=sid, update=dict(sessionUpdate='user_message_chunk', content=dict(type='text', text=x)))) for i, x in enumerate(extra)])
        put(f'{gr}/{sid}/usage.json', json.dumps(dict(sessionId=sid, updatedAt=iso(6, 10, 32), session=dict(modelUsage={'grok-4.6-build': dict(inputTokens=100, cachedReadTokens=40, outputTokens=5, totalTokens=105, costUsdTicks=25 * 10**9)}))))
    cu = h + '/.config/Cursor/User'; bubble = lambda t, kind, text: json.dumps(dict(type=kind, createdAt=t, text=text, modelInfo=dict(modelName='claude-4.6-opus-high-thinking')))
    store(cu + '/globalStorage/state.vscdb', [('create table cursorDiskKV (key, value)', [('composerData:c1', json.dumps(dict(modelConfig=dict(modelName='default')))), ('composerData:c2', json.dumps(dict(subagentInfo=dict(a=1)))), ('composerData:empty', '{}'), ('bubbleId:c1:b1', bubble(iso(2, 10), 1, 'make a page')), ('bubbleId:c1:b2', bubble(iso(2, 10, 3), 2, 'ok')), ('bubbleId:c2:b3', bubble(iso(2, 10, 1), 1, 'You are a helper'))]),
        ('create table composerHeaders (composerId, workspaceId, isSubagent)', [('c1', 'w1', 0), ('c2', 'w1', 1)]), ('create table ItemTable (key, value)', [('Anthropic.claude-code', json.dumps(dict(hiddenSessionIds=['chat1', 'gone1', 'gone2'])))])])
    put(cu + '/workspaceStorage/w1/workspace.json', json.dumps(dict(folder='file://' + h + '/Desktop/my%20site')))
    store(cu + '/workspaceStorage/w1/state.vscdb', [('create table ItemTable (key, value)', [('aiService.generations', json.dumps([dict(unixMs=ms(2, 11), textDescription='make a  page'), dict(unixMs=ms(2, 12), textDescription='from a chat that is gone')])), ('Anthropic.claude-code', json.dumps(dict(panelTabSessions=[dict(sessionId='gone3')])))])])
    put(h + '/.gemini/tmp/x/logs.json', json.dumps([dict(sessionId='z', type='user', message='hi gemini', timestamp=iso(7, 9))])); put(h + '/.gemini/tmp/x/chats/session-1.json', json.dumps(dict(sessionId='z', messages=[dict(type='user', timestamp=iso(7, 9), content='hi gemini'), dict(type='user', timestamp=iso(7, 9, 5), content=[dict(text='second')])])))
    when = lambda *a: field(1, ms(*a) // 1000); body = field(1, b'A chat') + field(2, 5) + field(3, when(8, 12)) + field(7, when(8, 10)) + field(10, when(8, 11))
    store(h + '/.config/Antigravity/User/globalStorage/state.vscdb', [('create table ItemTable (key, value)', [('antigravityUnifiedStateSync.trajectorySummaries', base64.b64encode(field(1, field(1, b'ag-1') + field(2, field(1, base64.b64encode(body))))).decode())])])
    chrome = lambda *a: (ms(*a) + 11644473600000) * 1000
    store(h + '/.config/chromium/Default/History', [('create table urls (id, url)', [(1, 'https://chatgpt.com/c/abcdef12-aa?x=1'), (2, 'https://chatgpt.com/c/abcdef12-aa'), (3, 'https://claude.ai/chat/ffffff12-bb'), (4, 'https://example.com/chatgpt')]), ('create table visits (url, visit_time)', [(1, chrome(9, 9)), (2, chrome(9, 10)), (3, chrome(9, 11)), (4, chrome(9, 12))])])


def fingerprint(root):
    return {p: (os.stat(p).st_mtime_ns, hashlib.md5(data(p)).hexdigest()) for d, _, n in os.walk(root) for x in n for p in [os.path.join(d, x)] if '/Desktop/Wrapped' not in p and '/.local/share/wrapped' not in p}


class Year(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(); cls.home = cls.tmp.name; make_home(cls.home); os.makedirs(cls.home + '/Desktop', exist_ok=True); cls.before = fingerprint(cls.home)
        env = {k: v for k, v in os.environ.items() if k not in ('CLAUDE_CONFIG_DIR', 'CODEX_HOME', 'GROK_HOME')}; cls.run_ = lambda: subprocess.run([sys.executable, SCRIPTS + '/wrapped.py', '--home', cls.home, '--no-open', '--year', '2026'], capture_output=True, text=True, env=env)
        for k in ('CLAUDE_CONFIG_DIR', 'CODEX_HOME', 'GROK_HOME'): os.environ.pop(k, None)
        cls.ran = cls.run_(); cls.raw = scan.scan(cls.home, workers=2); cls.r = report.build(json.loads(json.dumps(cls.raw)), 2026, datetime(2026, 11, 20)); cls.t = {t['id']: t for t in cls.r['tools']}; cls.html = text(cls.home + '/Desktop/Wrapped 2026/wrapped-2026.html')

    def test_nothing_failed(self): self.assertEqual(self.raw['failed'], []); self.assertEqual(self.ran.returncode, 0, self.ran.stderr)
    def test_only_what_a_person_sent_counts(self): self.assertEqual({k: t['prompts'] for k, t in self.t.items() if t['prompts']}, dict(claude=10, codex=2, grok=3, cursor=2, gemini=2))
    def test_chats(self): self.assertEqual({k: t['chats'] for k, t in self.t.items() if t['chats']}, {'claude': 3, 'codex': 1, 'grok': 1, 'cursor': 1, 'gemini': 1, 'antigravity': 1, 'chatgpt': 1, 'claude.ai': 1}); self.assertEqual(self.r['coverage']['lost'], 3)
    def test_agents(self): self.assertEqual({k: t['agents'] for k, t in self.t.items() if t['agents']}, dict(claude=4, codex=3, grok=2, cursor=1))
    def test_a_copied_chat_is_one_chat(self): self.assertEqual(self.r['prompts'], 19)
    def test_night_belongs_to_the_day_before(self): self.assertEqual((self.r['busiestDay']['day'], self.r['busiestDay']['prompts']), ('2026-11-03', 7))
    def test_days_from_the_summary(self): self.assertEqual(self.r['since'], '2026-06-07'); self.assertIn('Opus 4.8', [m['name'] for m in self.r['models']])
    def test_favourite_message(self): self.assertEqual(sum(d[5] for d in self.r['dots']), 3)
    def test_projects_use_the_first_real_folder(self): self.assertEqual({p['name']: p['prompts'] for p in self.r['projects']}, {'garden': 10, 'shop': 2, 'my site': 2})
    def test_each_call_is_billed_once(self):
        opus = (10 * 4 + 1000 * .2 + 50 * 8) / 1e6; fable = (1000 * 8 + 100 * 40) / 1e6; raw = scan.scan(self.home, web=False, workers=2); calls = {u['id']: u for u in sorted(raw['usage'], key=lambda u: u['tok'][4])}.values(); p = report.Prices()
        cost = lambda tool: sum(u.get('usd') if u.get('usd') is not None else p.of(u['model'], u['tok']) for u in calls if u['tool'] == tool)
        self.assertAlmostEqual(cost('claude'), opus * 4 + (100 + 10 + 100 + 100) * 20 / 1e6 + fable + (10 * 2 + 1000 * .1 + 50 * 4 + 100 * 10) / 1e6 + (10 * .1 + 1000 * .01 + 50 * .2 + 100 * .5) / 1e6, 9)
        self.assertAlmostEqual(cost('codex'), 3 * (400 * 2 + 600 * .1 + 50 * 10) / 1e6 + (400 * 8 + 600 * .4 + 50 * 40) / 1e6, 9); self.assertAlmostEqual(cost('grok'), 7.5, 9)
    def test_long_prompts_cost_more(self): p = report.Prices(); self.assertAlmostEqual(p.of('gpt-6.2-sol', (300000, 0, 0, 0, 1000)), (300000 * 4 + 1000 * 15) / 1e6); self.assertAlmostEqual(p.of('claude-haiku-5-5', (100001, 0, 0, 0, 0)), 100001 * .5 / 1e6); self.assertIsNone(p.of('nobody-knows', (1, 0, 0, 0, 1)))
    def test_a_quiet_log_is_not_work(self): self.assertEqual(sorted(r['b'] - r['a'] for r in self.raw['runs'] if r['chat'] == 'grok:g1'), [2 * 60000, 5 * 60000])
    def test_long_work_is_one_stretch(self): self.assertEqual([r['b'] - r['a'] for r in self.raw['runs'] if r['chat'] == 'claude:agent-a2'], [49 * 60000])
    def test_work_handed_over(self): self.assertEqual([(p['a'], p['b'], p['n']) for p in self.r['agents']['pairs']], [('Opus 5.6', 'Haiku 5.5', 2), ('GPT-6.3 Astra', 'GPT-6.2 Sol', 1)]); self.assertEqual(self.r['agents']['advice'], 1); self.assertEqual((self.r['agents']['reports'], self.r['agents']['peers']), (1, 1))
    def test_model_names(self):
        for raw, name in {'claude-4.6-opus-high-thinking': 'Opus 4.6', 'claude-opus-4-6': 'Opus 4.6', 'claude-haiku-4-5-20251001': 'Haiku 4.5', 'claude-opus-5': 'Opus 5', 'claude-fable-5[1m]': 'Fable 5', 'gpt-6.3-astra': 'GPT-6.3 Astra', 'cursor-grok-4.6-high-fast': 'Grok 4.6', 'gemini-4-neon-xhigh': 'Gemini 4 Neon', 'default': 'Cursor Auto', 'composer-2-fast': 'Composer 2'}.items(): self.assertEqual(report.model_name(raw), name)
    def test_history_is_untouched(self): self.assertEqual(self.before, fingerprint(self.home))
    def test_no_message_text_is_kept(self):
        kept = self.html + gzip.decompress(data(self.home + '/.local/share/wrapped/2026.json.gz')).decode() + text(self.home + '/Desktop/Wrapped 2026/wrapped-2026-numbers.json')
        for words in (SECRET, 'build it', 'late night', 'You are a', 'fix the shop', 'hi gemini', 'make a page', self.home): self.assertNotIn(words, kept)
    def test_private_files(self): self.assertEqual({os.stat(os.path.join(d, x)).st_mode & 0o77 for d in (self.home + '/Desktop/Wrapped 2026', self.home + '/.local/share/wrapped') for x in os.listdir(d)}, {0})
    def test_the_page_can_not_call_home(self):
        self.assertIn("default-src 'none'", self.html); self.assertIn("connect-src 'none'", self.html); self.assertEqual(set(re.findall(r'https?://[\w.]+', self.html)) - {'http://www.w3.org'}, set())
        for tag, kind in (('script', 'script-src'), ('style', 'style-src')): body = re.search(rf'<{tag}>(.*?)</{tag}>', self.html, re.S).group(1); self.assertIn(f"{kind} 'sha256-{base64.b64encode(hashlib.sha256(body.encode()).digest()).decode()}'", self.html)
    def test_no_direction_marks(self): self.assertFalse(re.search('[\u200e\u200f\u202a-\u202e\u2066-\u2069]', self.html))
    def test_a_deleted_chat_stays_counted(self):
        with tempfile.TemporaryDirectory() as h:
            make_home(h); go = lambda: subprocess.run([sys.executable, SCRIPTS + '/wrapped.py', '--home', h, '--no-open', '--no-web', '--year', '2026', '--out', h + '/out'], capture_output=True, text=True); go(); a = json.loads(text(h + '/out/wrapped-2026-numbers.json'))
            for n in ('chat1', 'fork1'): os.remove(f'{h}/.claude/projects/-g/{n}.jsonl')
            self.assertEqual(go().returncode, 0); b = json.loads(text(h + '/out/wrapped-2026-numbers.json')); self.assertEqual((a['prompts'], a['agents']['sessions'], a['spend'], a['chats']), (b['prompts'], b['agents']['sessions'], b['spend'], b['chats']))
    def test_an_empty_home(self):
        with tempfile.TemporaryDirectory() as h: ran = subprocess.run([sys.executable, SCRIPTS + '/wrapped.py', '--home', h, '--no-open'], capture_output=True, text=True); self.assertEqual(ran.returncode, 2); self.assertIn('No AI chats', ran.stderr)
    def test_the_same_twice(self): self.assertEqual(json.dumps(self.r), json.dumps(report.build(json.loads(json.dumps(scan.scan(self.home, workers=3))), 2026, datetime(2026, 11, 20))))


if __name__ == '__main__': unittest.main(verbosity=1)

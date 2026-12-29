"""A made-up person's year, in the records scan.py returns. For trying the page without anyone's history."""
import random
from datetime import datetime, timedelta

def records(year=2026, seed=7):
    rnd, out = random.Random(seed), {k: [] for k in ('prompts', 'briefs', 'runs', 'agents', 'spawns', 'models', 'usage', 'notes', 'days', 'chats', 'lost')}
    ms = lambda d: int(d.timestamp() * 1000)
    models = [('cursor', 'gpt-5.3-codex', 1), ('cursor', 'claude-opus-4-6', 2), ('claude', 'claude-opus-4-8', 5), ('claude', 'claude-opus-5', 7), ('claude', 'claude-opus-5-5', 9), ('claude', 'claude-opus-5-6', 12)]
    uid = 0
    d = datetime(year, 1, 11)
    while d < datetime(year, 12, 28):
        d += timedelta(days=1)
        special = (d.month, d.day) in ((11, 10), (12, 15), (12, 16))
        if not special and (rnd.random() > (.35 + d.month / 19) or (d.weekday() in (4, 5) and rnd.random() < .7)): continue
        tool, model, _ = [m for m in models if m[2] <= d.month][-1]
        if tool == 'claude' and rnd.random() < .2: tool, model = rnd.choice([('codex', 'gpt-6.2-sol'), ('cursor', 'composer-2'), ('gemini', None)])
        chat = f'{tool}:{"long" if tool == "claude" and d.month in (10, 11) else d.strftime("%m%d")}'
        out['models'].append((chat, ms(d), model))
        t = d + timedelta(hours=9 if special else rnd.choice([8, 9, 10, 10, 11]), minutes=rnd.randrange(60))
        for _ in range(62 if special else int(rnd.gammavariate(2.2, 2 + d.month * 1.5)) + 1):
            t += timedelta(minutes=13.6 if special else rnd.expovariate(1 / 13) + .2); uid += 1
            said = rnd.choice(['go on', 'go on', 'push', 'why?', 'כן'] + [None] * 60)
            out['prompts'].append(dict(at=ms(t), tool=tool, chat=chat, model=model, id=uid, text=uid, head=uid, words=2 if said else rnd.randrange(4, 60), said=said, project=rnd.choices(['garden-app', 'thesis', 'home', 'recipes'], [9, 4, 2, 1])[0]))
        out['runs'].append(dict(a=ms(d + timedelta(hours=10)), b=ms(t) + 200_000, tool=tool, chat=chat, model=model, kind='chat'))
        if d.month < 8: continue
        crowd, night = (d.month, d.day) == (11, 10), (d.month, d.day) == (12, 15)      # the two days the story is told about
        for n in range(170 if crowd else 90 if night else rnd.choice([0, 4, 9, 16, 30])):
            who, m = rnd.choices([('codex', 'gpt-6.2-sol'), ('claude', 'claude-haiku-5-5'), ('claude', 'claude-sonnet-5-5'), ('grok', 'grok-4.6')], [5, 4, 2, 2])[0]
            hour = 14 + rnd.gauss(0, .12) if crowd else 24 + rnd.uniform(0, 7) if night else rnd.uniform(9, 23)
            start = d + timedelta(hours=hour); uid += 1; chat2 = f'{who}:a{uid}'
            end = start + timedelta(minutes=rnd.lognormvariate(3.1, .8))
            out['agents'].append(dict(at=ms(start), tool=who, chat=chat2, model=m, project='garden-app')); out['runs'].append(dict(a=ms(start), b=ms(end), tool=who, chat=chat2, model=m, kind='agent'))
            out['usage'].append(dict(id=uid, at=ms(start), tool=who, model=m, usd=rnd.uniform(.2, 6), tok=(9000, 900000, 40000, 0, 12000), fast=False)); out['notes'].append(dict(at=ms(end), kind='report'))
            if who == 'claude': out['spawns'].append(dict(at=ms(start), id=uid, parent=chat, to=m, tool=who, kind='task'))
        for n in range(rnd.randrange(3)): uid += 1; out['spawns'].append(dict(at=ms(t), id=uid, giver=model, to='claude-fable-5-2', tool='claude', kind='advice'))
        if tool == 'claude': out['usage'].append(dict(id=-uid, at=ms(t), tool=tool, model=model, usd=rnd.uniform(3, 60), tok=(90000, 9000000, 400000, 0, 120000), fast=False))
    for n in range(19): out['chats'].append(dict(chat=f'web:{n}', tool='chatgpt', times=[ms(datetime(year, 10, 1) + timedelta(days=n * 3, hours=12))], web=True))
    for n in range(24): out['lost'].append(dict(chat=f'claude:gone{n}', tool='claude', since=ms(datetime(year, 4, 2))))
    return out

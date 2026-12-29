"""Puts the report, the story and the fonts into one HTML file that makes no requests."""
import base64, hashlib, html, json, os, re

ASSETS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'assets')
FONTS = {400: 'Regular', 500: 'Medium', 700: 'Bold'}


def read(name):
    with open(os.path.join(ASSETS, name), encoding='utf-8') as f: return f.read()


def page(report):
    faces = ''
    for weight, name in FONTS.items():
        with open(os.path.join(ASSETS, 'fonts', f'IBMPlexSansHebrew-{name}.ttf'), 'rb') as f: data = base64.b64encode(f.read()).decode()
        faces += f'@font-face{{font-family:"Plex Hebrew";font-weight:{weight};src:url(data:font/ttf;base64,{data})}}\n'
    style = faces + read('story.css')
    scenes = ''.join(read(f) for f in sorted(os.listdir(ASSETS)) if f.startswith('scenes') and f.endswith('.js'))
    script = '"use strict";\nconst SCENES = {};\n' + scenes + '\n' + read('sound.js') + '\n' + read('story.js')
    sha = lambda s: 'sha256-' + base64.b64encode(hashlib.sha256(s.encode()).digest()).decode()
    data = json.dumps(report, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')
    who = f"השנה של {report['name']} עם AI" if report.get('name') else 'השנה שלך עם AI'
    # The policy names the exact style and script, so nothing else can run in the page. One pass, so a name can not look like a mark.
    fill = dict(TITLE=html.escape(who), STYLE_HASH=sha(style), SCRIPT_HASH=sha(script), STYLE=style, DATA=data, SCRIPT=script)
    return re.sub('__(TITLE|STYLE_HASH|SCRIPT_HASH|STYLE|DATA|SCRIPT)__', lambda m: fill[m[1]], read('story.html'))

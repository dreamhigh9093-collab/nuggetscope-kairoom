"""Captions + on-screen text (ASS) and sound cues for a Kai's Room job.  usage: python subs.py <project>
Needs data/lines.json, words.json (voice) and data/prop_cues.json (written by scene.py)."""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from anchors import Timeline, norm

P = Path(sys.argv[1])
S = json.load(open(P / 'script.json', encoding='utf-8-sig'))
WD = json.load(open(P / 'data' / 'words.json'))
TL = Timeline(json.load(open(P / 'data' / 'lines.json')), WD); LN = TL.LN; DUR = TL.DUR; CUT = TL.CUT; NL = len(LN)
def ts(t): t = max(0, t); return f'{int(t // 3600)}:{int(t % 3600 // 60):02d}:{t % 60:05.2f}'

hdr = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,Inter Black,98,&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,0,0,0,0,100,100,0,0,1,9,4,5,40,40,40,1
Style: Tag,Inter Black,78,&H00FFFFFF,&H00FFFFFF,&H00202020,&HE0101820,0,0,0,0,100,100,0,0,3,18,0,5,40,40,40,1
Style: Label,Inter Black,70,&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,0,0,0,0,100,100,0,0,1,7,3,5,40,40,40,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
ASSCOL = dict(white='&H00FFFFFF&', yellow='&H0033D7FF&', gold='&H0030C8FF&', red='&H004040FF&', blue='&H00FF9A40&',
              teal='&H00C8BE18&', green='&H006ED250&', pink='&H00AA6EFF&', orange='&H00288CFF&', purple='&H00FF6EAA&')
ev = []
# captions: "caps" groups (| between groups, * marks the yellow key word) -> word timings
for li, ln in enumerate(S['lines']):
    lw = [w for w in WD if w['line'] == li]; k = 0; items = []
    for g in [g.strip() for g in ln['caps'].split('|') if g.strip()]:
        n = len(g.replace('*', '').split()); ws = lw[k:k + n]; k += n
        if ws: items.append((g, ws[0]['s'], ws[-1]['e']))
    for j, (g, s, e) in enumerate(items):
        end = items[j + 1][1] if j + 1 < len(items) else min(e + .35, CUT[li + 1])
        txt = ' '.join((r'{\c' + ASSCOL['yellow'] + '}' + w[1:] + r'{\c&H00FFFFFF&}') if w.startswith('*') else w for w in g.split())
        ev.append(f'Dialogue: 2,{ts(s)},{ts(end)},Cap,,0,0,0,,{{\\pos(540,1450)\\fscx80\\fscy80\\t(0,90,\\fscx100\\fscy100)}}{txt}')

def two_lines(s):
    s = s.upper().replace('|', r'\N')
    if r'\N' in s or len(s) <= 14: return s
    w = s.split(); best = min(range(1, len(w)), key=lambda i: abs(len(' '.join(w[:i])) - len(' '.join(w[i:]))))
    return ' '.join(w[:best]) + r'\N' + ' '.join(w[best:])
def tag(s, e, text, y=230, col='white', x=540, style='Tag', pop=True, fs=None):
    anim = r'\fscx70\fscy70\t(0,120,\fscx100\fscy100)' if pop else ''
    size = rf'\fs{fs}' if fs else ''
    ev.append(f'Dialogue: 3,{ts(s)},{ts(e)},{style},,0,0,0,,{{\\pos({x},{y})\\c{ASSCOL.get(col, col)}{size}{anim}}}{text}')

# hook text already on frame 0 (no pop), big enough to read at feed size; comment question in gold on the loop shot, same place
tag(0, CUT[1], two_lines(S['hook_tag']), y=235, pop=False, fs=112)
tag(CUT[NL - 1], DUR + 1, two_lines(S['comment_question']), y=235, col='gold', pop=False, fs=100)
for li, ln in enumerate(S['lines']):
    for tg in ln.get('tags', []):
        s = TL.at(tg.get('at', 'L'), li); e = TL.at(tg['until'], li) if tg.get('until') else CUT[li + 1]
        tag(s, e, two_lines(tg['text']), y=int(tg.get('y', 230)), x=int(tg.get('x', 540)), col=tg.get('color', 'white'),
            style='Tag' if tg.get('box', True) else 'Label')
(P / 'data' / 'subs.ass').write_text(hdr + '\n'.join(ev) + '\n', encoding='utf-8')

# sound: swish on each cut (not into the loop line), prop sounds, rimshot after a "beat" line, extra per-line sfx
cues = [dict(t=c + .01, type='swish', gain=.35) for c in CUT[1:NL - 1]]
try: cues += json.load(open(P / 'data' / 'prop_cues.json'))['cues']
except FileNotFoundError: pass
acts0 = S['lines'][0].get('shot', {}).get('acts', [])
if len(acts0) > 1: cues.append(dict(t=TL.at(acts0[1].get('at', 'L'), 0), type='boing', gain=.35))
for li, ln in enumerate(S['lines']):
    if ln.get('beat'): cues.append(dict(t=LN[li]['end'] + .06, type='rimshot', gain=.55))
    for fx in ln.get('shot', {}).get('fx', []):
        if fx['type'] == 'sparkle': cues.append(dict(t=TL.at(fx.get('at', 'cut'), li, 'cut'), type='sparkle', gain=.4))
    for c in ln.get('sfx', []): cues.append(dict(t=TL.at(c.get('at', 'L'), li), type=c['type'], gain=float(c.get('gain', .5))))
cues = sorted([c for c in cues if 0 <= c['t'] < DUR], key=lambda c: c['t'])
json.dump({'duration': DUR, 'cues': cues}, open(P / 'data' / 'cues.json', 'w'), indent=1)
print('subs.ass', len(ev), 'events; cues', len(cues))

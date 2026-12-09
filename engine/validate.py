"""Check (and safely normalise) a Kai's Room job.  usage: python validate.py <project> [--post]
Without --post: structure, wording and option names; writes the normalised script.json back.
With --post (after the voice exists): every time anchor resolves to a spoken word, duration is 12-19 s.
Exit 0 = ok, 1 = errors (printed as JSON)."""
import json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from anchors import Timeline, norm, RX

POSES = {'idle', 'stretch', 'cheer', 'hips', 'present', 'presentB', 'shrug', 'cringe', 'pointup', 'think', 'wave', 'facepalm', 'sleep'}
EMOS = {'happy', 'excited', 'smug', 'deadpan', 'worried', 'curious', 'shocked', 'sleep'}
LOOKS = {'cam', 'prop', 'up'}
TODS = {'morning', 'day', 'night'}; CAMS = {'wide', 'medium', 'close', 'low'}; SPOTS = {'left', 'center', 'right', 'bed'}
PROPS = {'card', 'icon', 'orb', 'arrow', 'stack', 'bars'}; FXT = {'zzz', 'question', 'exclaim', 'sparkle'}
COLORS = {'gold', 'red', 'blue', 'teal', 'green', 'white', 'pink', 'orange', 'purple'}
SFX = {'swish', 'ding', 'rimshot', 'scratch', 'bonk', 'inhale', 'heartbeat', 'whoosh', 'slide', 'pop', 'plop', 'gulp', 'boing',
       'bubbles', 'sizzle', 'sparkle', 'thud', 'slam', 'tock', 'zip', 'alarm'}


def words(s): return [norm(w) for w in s.replace('|', ' ').replace('*', ' ').split() if norm(w)]


def pre(S):
    E = []
    for k in ('job_id', 'title', 'description', 'tags', 'comment_question', 'hook_tag', 'lines', 'sources'):
        if not S.get(k): E.append(f'missing "{k}"')
    if E: return E
    S.setdefault('voice', 'am_michael'); S.setdefault('speed', 1.2); S['loop'] = True; S.setdefault('music', 'auto')
    S.setdefault('lead', .12); S.setdefault('outro', .25)
    if len(S['title']) > 60 or '$' in S['title'] or '#' in S['title']: E.append('title: max 60 chars, no $ or #')
    if '$' in S['description']: E.append('description: no $ signs')
    q = S['comment_question'].strip()
    if not q.endswith('?') or len(q.split()) > 6: E.append('comment_question: max 6 words, ending in ?')
    if len(words(S['hook_tag'])) > 5: E.append('hook_tag: max 5 words')
    if len(S['sources']) < 2: E.append('sources: at least 2')
    L = S['lines']
    if not 5 <= len(L) <= 7: E.append(f'lines: need 5-7, got {len(L)}')
    total = 0
    for i, ln in enumerate(L):
        n = f'line {i + 1}'
        if not ln.get('text') or not ln.get('caps'): E.append(f'{n}: needs "text" and "caps"'); continue
        tw, cw = words(ln['text']), words(ln['caps']); total += len(tw)
        if tw != cw: E.append(f'{n}: caps words {cw} must equal the spoken words {tw}')
        sh = ln.setdefault('shot', {})
        for key, ok in (('tod', TODS), ('cam', CAMS), ('spot', SPOTS)):
            if key in sh and sh[key] not in ok: E.append(f'{n}: shot.{key} "{sh[key]}" not in {sorted(ok)}')
        for a in sh.get('acts', []):
            if a.get('pose', 'idle') not in POSES: E.append(f'{n}: pose "{a.get("pose")}" not in {sorted(POSES)}')
            if a.get('emo', 'happy') not in EMOS: E.append(f'{n}: emo "{a.get("emo")}" not in {sorted(EMOS)}')
            if a.get('look', 'cam') not in LOOKS: E.append(f'{n}: look "{a.get("look")}" not in {sorted(LOOKS)}')
        pr = sh.get('props', [])
        if len(pr) > 2: E.append(f'{n}: max 2 props per line')
        if pr and sh.get('spot') != 'bed' and sh.get('cam') in ('medium', 'close'): sh['cam'] = 'wide'   # props need the wide frame
        for p in pr:
            t = p.get('type')
            if t not in PROPS: E.append(f'{n}: prop type "{t}" not in {sorted(PROPS)}'); continue
            if t == 'card' and not (p.get('emoji') or p.get('text')): E.append(f'{n}: card needs emoji and/or text')
            if t == 'card' and len(str(p.get('text', ''))) > 10: E.append(f'{n}: card text max 10 chars (use "sub" for more)')
            if t == 'icon' and not p.get('emoji'): E.append(f'{n}: icon needs emoji')
            if t == 'bars' and not (2 <= len(p.get('values', [])) <= 3): E.append(f'{n}: bars need 2-3 values')
            if t == 'arrow' and p.get('dir', 'down') not in ('down', 'up', 'left', 'right'): E.append(f'{n}: arrow dir')
            for ck in ('color',):
                if ck in p and p[ck] not in COLORS: E.append(f'{n}: color "{p[ck]}" not in {sorted(COLORS)}')
            for c in p.get('colors', []):
                if c not in COLORS: E.append(f'{n}: color "{c}" not in {sorted(COLORS)}')
            if p.get('slot') not in (None, 'low', 'mid', 'high'): E.append(f'{n}: slot must be low/mid/high')
        for f in sh.get('fx', []):
            if f.get('type') not in FXT: E.append(f'{n}: fx "{f.get("type")}" not in {sorted(FXT)}')
        for tg in ln.get('tags', []):
            if len(words(tg.get('text', ''))) > 4: E.append(f'{n}: tag text max 4 words')
            if not 150 <= int(tg.get('y', 230)) <= 1180: E.append(f'{n}: tag y must be 150-1180 (captions sit at 1330)')
            if not 200 <= int(tg.get('x', 540)) <= 760: E.append(f'{n}: tag x must be 200-760 (YouTube buttons cover the right)')
            if tg.get('color', 'white') not in COLORS | {'yellow'}: E.append(f'{n}: tag color')
        for c in ln.get('sfx', []):
            if c.get('type') not in SFX: E.append(f'{n}: sfx "{c.get("type")}" not in {sorted(SFX)}')
    # every "w:word" anchor must be a word of its own line (checked again with real timings after the voice)
    for i, ln in enumerate(L):
        tw = words(ln.get('text', '')); sh = ln.get('shot', {})
        refs = [a.get('at') for a in sh.get('acts', [])] + [sh.get('punch')]
        for p in sh.get('props', []): refs += [p.get('at'), p.get('until'), p.get('squish'), p.get('grow')]
        for f in sh.get('fx', []): refs += [f.get('at'), f.get('until')]
        for x in ln.get('tags', []) + ln.get('sfx', []): refs += [x.get('at'), x.get('until')]
        for r in refs:
            if r is None or isinstance(r, (int, float)): continue
            m = RX.match(str(r).strip())
            if not m: E.append(f'line {i + 1}: bad anchor "{r}" (use "w:word", "L", "e", "cut", "w:word+0.2" or a number)'); continue
            if m.group(1) and tw.count(m.group(1)) < int(m.group(2) or 1):
                E.append(f'line {i + 1}: anchor "{r}" - "{m.group(1)}" is not a word of this line {tw}')
    if L and len(words(L[0].get('text', ''))) > 10: E.append('line 1 (hook): max 10 words')
    if not 30 <= total <= 55: E.append(f'total words {total}: aim for 40-45 (allowed 30-55)')
    # loop: the last shot repeats line 1's set, camera, spot and opening pose (no props)
    if L and not E:
        s0, last = L[0]['shot'], L[-1]['shot']
        for key in ('tod', 'cam', 'spot', 'turn'):
            if key in s0: last[key] = s0[key]
            else: last.pop(key, None)
        last['acts'] = [dict((s0.get('acts') or [{'pose': 'idle', 'emo': 'happy'}])[0])]
        last.pop('props', None); last.pop('punch', None)
    return E


def post(S, P):
    E = []
    TL = Timeline(json.load(open(P / 'data' / 'lines.json')), json.load(open(P / 'data' / 'words.json')))
    if not 12 <= TL.DUR <= 19: E.append(f'duration {TL.DUR:.1f} s: must be 12-19 s (shorten or lengthen the script)')
    for i, ln in enumerate(S['lines']):
        sh = ln.get('shot', {}); refs = [a.get('at') for a in sh.get('acts', [])[1:]] + [sh.get('punch')]
        for p in sh.get('props', []): refs += [p.get('at'), p.get('until'), p.get('squish'), p.get('grow')]
        for f in sh.get('fx', []): refs += [f.get('at'), f.get('until')]
        for x in ln.get('tags', []) + ln.get('sfx', []): refs += [x.get('at'), x.get('until')]
        for r in refs:
            if r is None: continue
            try: TL.at(r, i)
            except (KeyError, ValueError) as ex: E.append(str(ex))
    return E


if __name__ == '__main__':
    P = Path(sys.argv[1]); S = json.load(open(P / 'script.json', encoding='utf-8-sig'))
    E = post(S, P) if '--post' in sys.argv else pre(S)
    if not E and '--post' not in sys.argv:
        (P / 'script.json').write_text(json.dumps(S, indent=1, ensure_ascii=False), encoding='utf-8')
    print(json.dumps({'ok': not E, 'errors': E}, ensure_ascii=False)); sys.exit(1 if E else 0)

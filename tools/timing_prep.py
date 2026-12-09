#!/usr/bin/env python3
"""Run after voice.py (needs data/lines.json + data/narration.wav). Writes data/words.json (per-word timing, estimated from the real
line timings, used when Whisper can't download) and data/env.json (60 fps loudness envelope that drives Kai's mouth).
usage: python3 tools/timing_prep.py <project-folder>"""
import json, re, sys, wave
import numpy as np
P = sys.argv[1] if len(sys.argv) > 1 else '.'
L = json.load(open(f'{P}/data/lines.json'))['lines']
words = []
for ln in L:
    toks = ln['text'].split()
    sp = [max(2, len(re.sub(r'[^a-z]', '', w.lower()))) for w in toks]
    pause = [2.5 if w.endswith((',', '.', '?', '!')) else 0 for w in toks]
    tot = sum(sp) + sum(pause[:-1]); dur = ln['end'] - ln['start']; t = ln['start']
    for i, w in enumerate(toks):
        d = dur * sp[i] / tot
        words.append({'w': w, 'line': ln['i'], 's': round(t, 3), 'e': round(t + d, 3)})
        t += d + (dur * pause[i] / tot if i < len(toks) - 1 else 0)
json.dump(words, open(f'{P}/data/words.json', 'w'), indent=1)
w = wave.open(f'{P}/data/narration.wav'); sr = w.getframerate(); ch = w.getnchannels()
x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(float)
if ch > 1: x = x.reshape(-1, ch).mean(1)
x /= 32768; hop = sr // 60; n = len(x) // hop
r = np.array([np.sqrt(np.mean(x[i * hop:(i + 1) * hop] ** 2)) for i in range(n)])
r = np.clip(r / np.percentile(r, 95), 0, 1.2); r = np.convolve(r, [.25, .5, .25], 'same')
json.dump({'fps': 60, 'v': [round(float(v), 3) for v in r]}, open(f'{P}/data/env.json', 'w'))
print(f'words.json: {len(words)} words · env.json: {n} frames')

# ---- Rhubarb Lip Sync → data/visemes.json (real mouth shapes A-H/X). Optional: without it Kai uses the loudness flap. ----
# Finds rhubarb via $RHUBARB, PATH, ~/rhubarb*/, or ../tools/rhubarb*/ next to the engine. Cloud (Linux) setup:
#   curl -L -o rh.zip https://github.com/DanielSWolf/rhubarb-lip-sync/releases/download/v1.14.0/Rhubarb-Lip-Sync-1.14.0-Linux.zip && unzip -q rh.zip -d ~/
import glob, os, shutil, subprocess
from pathlib import Path
def find_rhubarb():
    if os.environ.get('RHUBARB') and Path(os.environ['RHUBARB']).exists(): return os.environ['RHUBARB']
    w = shutil.which('rhubarb')
    if w: return w
    here = Path(__file__).resolve().parent
    pats = [str(Path.home() / 'rhubarb*' / 'rhubarb*'), str(Path.home() / 'Rhubarb*' / 'rhubarb*')]
    for up in [here, *here.parents][:6]: pats.append(str(up / 'tools' / 'rhubarb' / '*' / 'rhubarb*'))
    for pat in pats:
        for f in glob.glob(pat):
            if Path(f).is_file() and Path(f).suffix in ('', '.exe'): return f
    return None
rb = find_rhubarb(); out = Path(P) / 'data' / 'visemes.json'
if not rb:
    if out.exists(): out.unlink()
    print('rhubarb not found: Kai uses the loudness mouth (set RHUBARB=/path/to/rhubarb for lip sync)')
else:
    dlg = Path(P) / 'data' / 'dialog.txt'; dlg.write_text(' '.join(l['text'] for l in L), encoding='utf-8')
    rr = subprocess.run([rb, '-f', 'json', '--extendedShapes', 'GHX', '-d', str(dlg), '-o', str(out), str(Path(P) / 'data' / 'narration.wav')],
                        capture_output=True, text=True)
    if rr.returncode or not out.exists():
        print('rhubarb FAILED, falling back to the loudness mouth:', (rr.stderr or '')[-400:])
        if out.exists(): out.unlink()
    else:
        cues = json.load(open(out))['mouthCues']
        print(f'visemes.json: {len(cues)} mouth shapes (Rhubarb lip sync)')

"""Kai's Room laptop runner (NuggetScope v5).
The cloud morning task writes  G:/My Drive/nuggetscope_jobs/nuggetscope_job_<YYYY-MM-DD>.json  (see JOB_FORMAT.md).
This script (run by Windows Task Scheduler every 30 min) picks up a new job, makes voice + lip sync, renders Kai's Room in
Blender, adds captions and sound, encodes under 4.9 MB (Make Free file limit), makes a QA contact sheet and puts the results back in the same Drive folder:
  nuggetscope_v5_<id>.mp4, nuggetscope_v5_<id>_sheet.jpg, nuggetscope_job_<id>.status.json  (state: rendering|rendered|failed)
The cloud publish task uploads the mp4 (Make) once the status says "rendered"; if it isn't there in time it makes a v4 video.

usage:  python run_job.py                       scan the jobs folder (normal, scheduled use)
        python run_job.py --job FILE [--res 0.5] [--frames 0-89] [--local]   one job by hand (--local: don't copy to Drive)
"""
import argparse, datetime as dt, glob, json, os, shutil, subprocess, sys, time, traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENGINE, TOOLS, WORK = HERE / 'engine', HERE / 'tools', HERE / 'work'
JOBS = Path(os.environ.get('NS_JOBS', r'G:\My Drive\nuggetscope_jobs'))
BLENDER = os.environ.get('BLENDER', r'C:\Program Files\Blender Foundation\Blender 5.3\blender.exe')
PY = sys.executable.replace('pythonw.exe', 'python.exe')
RHUBARB = HERE.parent / 'tools' / 'rhubarb' / 'Rhubarb-Lip-Sync-1.14.0-Windows' / 'rhubarb.exe'
BLENDER_ARGS = os.environ.get('BLENDER_ARGS', '').split()          # Linux/GitHub: --gpu-backend opengl
HOST = os.environ.get('NS_HOST') or os.environ.get('COMPUTERNAME', '')
MAX_BYTES = 4_900_000        # Make Free plan accepts files up to 5,242,880 bytes; keep a margin
STALE_H = 3


def now(): return dt.datetime.now().isoformat(timespec='seconds')


class Run:
    def __init__(self, job_file, res, frames, local):
        self.job_file = Path(job_file); self.res, self.frames, self.local = res, frames, local
        self.S = json.loads(self.job_file.read_text(encoding='utf-8-sig'))
        self.id = str(self.S.get('job_id') or self.job_file.stem.replace('nuggetscope_job_', ''))
        self.P = WORK / self.id; self.log = None
        self.status_file = self.job_file.with_name(f'nuggetscope_job_{self.id}.status.json')

    def status(self, state, **kw):
        if state == 'failed' and os.environ.get('NS_RETRY_ON_FAIL'): kw['retry'] = 'yes'   # GitHub failed: laptop may take over
        d = dict(job_id=self.id, state=state, updated=now(), host=HOST, **kw)
        if self.local: (self.P / 'status.json').write_text(json.dumps(d, indent=1), encoding='utf-8')
        else:
            self.status_file.write_text(json.dumps(d, indent=1), encoding='utf-8')
            if os.environ.get('NS_PUSH'):                       # GitHub run: send results + status to Drive right away
                files = [JOBS / kw[k] for k in ('mp4', 'sheet', 'thumb') if state == 'rendered' and kw.get(k)] + [self.status_file]
                try: subprocess.run([PY, HERE / 'cloud' / 'drive_sync.py', 'push', *map(str, files)], check=True, timeout=600)
                except Exception as ex: self.say(f'Drive push failed: {ex}'); raise
        self.say(f'STATUS {state} {kw if kw else ""}')

    def say(self, msg):
        line = f'[{now()}] {msg}'; print(line, flush=True)
        if self.log: self.log.write(line + '\n'); self.log.flush()

    def sh(self, step, cmd, env=None, ok=(0,)):
        self.step = step; self.say(f'>> {step}: {" ".join(str(c) for c in cmd)[:300]}')
        r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, encoding='utf-8', errors='replace',
                           env={**os.environ, 'PYTHONUTF8': '1', 'PYTHONIOENCODING': 'utf-8', **(env or {})}, cwd=str(self.P),
                           creationflags=0x08000000 if os.name == 'nt' else 0)   # CREATE_NO_WINDOW: no console pop-ups
        out = (r.stdout or '') + (r.stderr or '')
        self.log.write(out[-20000:] + '\n')
        if r.returncode not in ok: raise RuntimeError(f'{step} failed (exit {r.returncode}): {out[-1500:]}')
        return out

    def nframes(self):
        sys.path.insert(0, str(ENGINE)); from anchors import Timeline
        TL = Timeline(json.load(open(self.P / 'data' / 'lines.json')), json.load(open(self.P / 'data' / 'words.json')))
        return int(TL.DUR * 30)                                   # same as scene.py NF

    def go(self, stage='all', chunks=16):
        """stage all = everything (laptop). GitHub splits it: prep (voice, lip sync, cards) -> render (one frame range
        per machine, in parallel) -> finish (captions, sound, encode, upload, status)."""
        if stage in ('all', 'prep'):
            if self.P.exists(): shutil.rmtree(self.P, ignore_errors=True)
            (self.P / 'frames').mkdir(parents=True); (self.P / 'review').mkdir(); (self.P / 'renders').mkdir()
        for d in ('frames', 'review', 'renders'): (self.P / d).mkdir(parents=True, exist_ok=True)
        self.log = open(self.P / ('run.log' if stage != 'render' else f'render_{self.frames}.log'), 'a', encoding='utf-8')
        t0 = time.time(); self.step = 'start'
        try:
            if stage in ('all', 'prep'):
                self.status('rendering', started=now())
                (self.P / 'script.json').write_text(json.dumps(self.S, indent=1, ensure_ascii=False), encoding='utf-8')
                self.sh('check job', [PY, ENGINE / 'validate.py', self.P])
                self.sh('voice', [PY, TOOLS / 'voice.py', self.P])
                self.sh('lip sync', [PY, TOOLS / 'timing_prep.py', self.P], env={'RHUBARB': str(RHUBARB)} if RHUBARB.exists() else None)
                self.sh('check timing', [PY, ENGINE / 'validate.py', self.P, '--post'])
                self.sh('cards', [PY, ENGINE / 'cards.py', self.P])
                if stage == 'prep':
                    nf = self.nframes(); k = -(-nf // chunks)
                    plan = [f'{a}-{min(a + k, nf) - 1}' for a in range(0, nf, k)]
                    (self.P / 'chunks.json').write_text(json.dumps(plan)); self.say(f'{nf} frames in {len(plan)} chunks: {plan}')
                    if os.environ.get('GITHUB_OUTPUT'):
                        with open(os.environ['GITHUB_OUTPUT'], 'a') as g: g.write(f'chunks={json.dumps(plan)}\nworkdir={self.P}\n')
                    return
            if stage in ('all', 'render'):
                self.sh('render 3D', [BLENDER, '-b', '--factory-startup', *BLENDER_ARGS, '-P', ENGINE / 'scene.py', '--', self.P, self.res, self.frames])
                if stage == 'render': return
            nfr = len(glob.glob(str(self.P / 'frames' / '*.jpg')))
            if stage == 'finish':
                want = self.nframes()
                if nfr != want: raise RuntimeError(f'render 3D: only {nfr} of {want} frames came back from the render machines')
            if nfr < 30: raise RuntimeError(f'render 3D produced only {nfr} frames')
            self.sh('captions', [PY, ENGINE / 'subs.py', self.P])
            self.sh('sound', [PY, TOOLS / 'mix.py', self.P])
            mp4 = self.encode()
            dur = float(self.sh('probe', ['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', mp4]).strip().split()[-1])
            sheet = self.P / 'review' / 'sheet.jpg'; n = nfr
            picks = '+'.join(f'eq(n\\,{int(n * k / 6)})' for k in range(6))
            self.sh('contact sheet', ['ffmpeg', '-v', 'error', '-y', '-i', mp4, '-vf', f"select='{picks}',scale=270:-1,tile=6x1",
                                      '-frames:v', '1', '-fps_mode', 'vfr', sheet])
            thumb = None
            try:                                                      # a thumbnail problem never blocks the video
                self.sh('thumbnail', [PY, ENGINE / 'thumb.py', self.P]); thumb = self.P / 'review' / 'thumb.jpg'
            except Exception as ex: self.say(f'thumbnail skipped: {ex}')
            size = mp4.stat().st_size
            problems = self.qa()
            if not 12 <= dur <= 19.5: problems.append(f'duration {dur:.1f}s')
            if size > MAX_BYTES: problems.append(f'size {size}')
            out = dict(mp4=mp4.name, bytes=size, seconds=round(dur, 2), frames=nfr, minutes=round((time.time() - t0) / 60, 1),
                       title=self.S.get('title'), problems=problems)
            if not self.local:
                shutil.copy2(mp4, JOBS / f'nuggetscope_v5_{self.id}.mp4'); shutil.copy2(sheet, JOBS / f'nuggetscope_v5_{self.id}_sheet.jpg')
                out.update(mp4=f'nuggetscope_v5_{self.id}.mp4', sheet=f'nuggetscope_v5_{self.id}_sheet.jpg')
                if thumb and thumb.exists():
                    shutil.copy2(thumb, JOBS / f'nuggetscope_v5_{self.id}_thumb.jpg'); out['thumb'] = f'nuggetscope_v5_{self.id}_thumb.jpg'
            self.status('failed' if problems else 'rendered', **out)
        except Exception as ex:
            self.say(traceback.format_exc())
            if stage == 'render': raise                                  # the finish stage reports it
            self.status('failed', step=self.step, error=str(ex)[-1800:], log=str(self.P / 'run.log'))
        finally:
            self.log.close()

    def qa(self):
        """Automatic checks of what was rendered, so nobody has to eyeball the contact sheet (the cloud publish task
        cannot open it). Any problem marks the render failed, and the publish task does not publish failed renders."""
        import wave
        import numpy as np
        from PIL import Image
        self.step = 'quality check'; problems = []
        frames = sorted(glob.glob(str(self.P / 'frames' / '*.jpg')))
        small, blank = [], []
        for i, f in enumerate(frames[::2]):                           # every 2nd frame, decoded small (fast)
            im = Image.open(f); im.draft('L', (135, 240)); a = np.asarray(im.convert('L').resize((90, 160)), dtype=np.float32)
            small.append(a)
            if a.mean() < 18 or a.std() < 6: blank.append(i * 2)       # black, white-out or flat colour
        if blank: problems.append(f'{len(blank)} blank/black frames (first at frame {blank[0]})')
        run = longest = 0                                             # frozen picture: Kai always moves (bob, blink, talk)
        for a, b in zip(small, small[1:]):
            run = run + 1 if float(np.abs(a - b).mean()) < .05 else 0; longest = max(longest, run)
        if longest * 2 >= 45: problems.append(f'picture frozen for {longest * 2 / 30:.1f}s')
        try:
            with wave.open(str(self.P / 'data' / 'mix.wav')) as w:
                pcm = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32)
            if pcm.size == 0 or float(np.sqrt((pcm ** 2).mean())) < 150: problems.append('soundtrack is silent')
        except Exception as ex: problems.append(f'soundtrack unreadable ({ex})')
        ass = (self.P / 'data' / 'subs.ass').read_text(encoding='utf-8') if (self.P / 'data' / 'subs.ass').exists() else ''
        if ass.count(',Cap,') < 3: problems.append('captions missing')
        self.say(f'quality check: {len(frames)} frames, longest still run {longest * 2} frames, problems: {problems or "none"}')
        return problems

    def encode(self):
        mp4 = self.P / 'renders' / 'final.mp4'
        # Best quality that fits: start at CRF 22 (was 28, which landed at ~1.8 MB and smeared detail), step up only if needed.
        for crf in (22, 24, 26, 28, 31, 34):
            self.sh(f'encode crf {crf}', ['ffmpeg', '-v', 'error', '-y', '-framerate', '30', '-start_number', '0', '-i', 'frames/%04d.jpg',
                     '-i', 'data/mix.wav', '-vf', f'subtitles=data/subs.ass:fontsdir={os.path.relpath(HERE / "fonts", self.P).replace(os.sep, "/")},format=yuv420p',
                     '-c:v', 'libx264', '-preset', 'slow', '-tune', 'animation', '-crf', str(crf), '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '128k',
                     '-shortest', '-movflags', '+faststart', 'renders/final.mp4'])
            if mp4.stat().st_size <= MAX_BYTES: break
        return mp4


def pick_job():
    if not JOBS.exists(): print('jobs folder missing:', JOBS); return None
    today = dt.date.today(); keep = {today.isoformat(), (today - dt.timedelta(days=1)).isoformat()}
    for f in sorted(JOBS.glob('nuggetscope_job_*.json')):
        if '.' in f.stem: continue   # .status / .published / .fallback markers are not jobs
        jid = f.stem.replace('nuggetscope_job_', '')
        if jid[:10] not in keep: continue
        st = f.with_name(f'nuggetscope_job_{jid}.status.json')
        if st.exists():
            try: s = json.loads(st.read_text(encoding='utf-8'))
            except Exception: continue
            stale = s.get('state') == 'rendering' and (dt.datetime.now() - dt.datetime.fromisoformat(s['updated'])).total_seconds() > STALE_H * 3600
            retry = s.get('state') == 'queued' or (s.get('state') == 'failed' and s.get('retry') == 'yes')
            if not (stale or retry): continue
        return f
    return None


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--job'); ap.add_argument('--res', default='1.0')
    ap.add_argument('--frames', default='all'); ap.add_argument('--local', action='store_true')
    ap.add_argument('--stage', default='all', choices=['all', 'prep', 'render', 'finish']); ap.add_argument('--chunks', type=int, default=16)
    a = ap.parse_args()
    if a.stage != 'all':                                                 # GitHub stages: no lock, no picking
        r = Run(a.job, a.res, a.frames, a.local or bool(a.job and not str(Path(a.job).resolve()).startswith(str(JOBS))))
        r.go(a.stage, a.chunks)
        st = (r.P / 'status.json') if r.local else r.status_file
        sys.exit(1 if a.stage != 'render' and st.exists() and '"state": "failed"' in st.read_text(encoding='utf-8') else 0)
    lock = WORK / 'runner.lock'; WORK.mkdir(exist_ok=True)
    if lock.exists() and time.time() - lock.stat().st_mtime < STALE_H * 3600: print('another run is busy'); sys.exit(0)
    backup_after = int(os.environ.get('NS_BACKUP_AFTER', '11' if HOST != 'github' else '0'))
    if not a.job and dt.datetime.now().hour < backup_after: print(f'[{now()}] laptop is the backup: waiting for GitHub until {backup_after}:00'); sys.exit(0)
    job = a.job or pick_job()
    if not job: print(f'[{now()}] no new job in {JOBS}'); sys.exit(0)
    lock.write_text(str(os.getpid()))
    try: Run(job, a.res, a.frames, a.local or bool(a.job and not str(Path(a.job).resolve()).startswith(str(JOBS)))).go()
    finally: lock.unlink(missing_ok=True)

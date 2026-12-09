"""Upload this folder to a GitHub repo through the GitHub API (no git install needed). Uses the GitHub CLI's login.

  python cloud/push_repo.py OWNER/REPO [--create-public] [--dry]

Sends every file except work/, __pycache__/, cloud/.secrets/ and secret-looking files; a file is only sent if it changed.
"""
import base64, hashlib, json, os, subprocess, sys, urllib.error, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKIP_DIRS = {'work', '__pycache__', '.secrets', '.git'}
SKIP = lambda p: (any(part in SKIP_DIRS for part in p.parts) or p.suffix == '.pyc' or (p.suffix == '.json' and 'token' in p.name.lower())
                  or p.name.startswith('client_secret'))
GH = os.environ.get('GH', 'gh')


def tok(): return subprocess.run([GH, 'auth', 'token'], capture_output=True, text=True, check=True).stdout.strip()


def api(method, path, body=None, T=None):
    req = urllib.request.Request('https://api.github.com' + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                                 headers={'Authorization': f'Bearer {T}', 'Accept': 'application/vnd.github+json', 'User-Agent': 'kairoom-push'})
    try:
        with urllib.request.urlopen(req, timeout=300) as r: return json.loads(r.read() or b'{}')
    except urllib.error.HTTPError as e:
        if e.code == 404: return None
        raise RuntimeError(f'{method} {path} -> {e.code} {e.read()[:300]!r}')


def blob_sha(data): return hashlib.sha1(b'blob %d\0' % len(data) + data).hexdigest()


def main():
    repo = sys.argv[1]; dry = '--dry' in sys.argv
    files = sorted(p for p in ROOT.rglob('*') if p.is_file() and not SKIP(p.relative_to(ROOT)))
    if dry:
        for p in files: print(p.relative_to(ROOT).as_posix(), p.stat().st_size)
        return
    T = tok()
    if api('GET', f'/repos/{repo}', T=T) is None:
        if '--create-public' not in sys.argv: sys.exit(f'{repo} does not exist (add --create-public)')
        api('POST', '/user/repos', dict(name=repo.split('/')[1], private=False, auto_init=True,
                                        description="NuggetScope v5 Kai's Room daily Shorts renderer"), T=T)
        print('created', repo)
    sent = 0
    for p in files:
        rel = p.relative_to(ROOT).as_posix(); data = p.read_bytes()
        cur = api('GET', f'/repos/{repo}/contents/{rel}', T=T)
        if cur and cur.get('sha') == blob_sha(data): continue
        api('PUT', f'/repos/{repo}/contents/{rel}', dict(message=f'update {rel}', content=base64.b64encode(data).decode(),
                                                          **({'sha': cur['sha']} if cur else {})), T=T)
        print('sent', rel); sent += 1
    print(f'{sent} file(s) sent, {len(files) - sent} unchanged')


if __name__ == '__main__':
    main()

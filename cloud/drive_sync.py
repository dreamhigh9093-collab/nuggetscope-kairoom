"""Google Drive <-> local mirror of the NuggetScope jobs folder, for the GitHub render (no Google libraries needed).

  python cloud/drive_sync.py pull DIR          download today's + yesterday's job/status files into DIR,
                                               then print (and write to $GITHUB_OUTPUT) job=<file to render or empty>
  python cloud/drive_sync.py push FILE...      upload files into the Drive folder (replaces a file of the same name)

Auth: env GDRIVE_TOKEN = JSON {"client_id", "client_secret", "refresh_token"} (made once by cloud/get_drive_token.py).
Folder: env NS_FOLDER_ID = Drive id of the nuggetscope_jobs folder (GitHub secret of the same name).
"""
import datetime as dt, json, os, sys, time, urllib.error, urllib.parse, urllib.request, uuid
from pathlib import Path

FOLDER = os.environ.get('NS_FOLDER_ID', '')
API, UP = 'https://www.googleapis.com/drive/v3', 'https://www.googleapis.com/upload/drive/v3'
_tok = None


def token():
    global _tok
    if _tok: return _tok
    t = json.loads(os.environ['GDRIVE_TOKEN'].strip().lstrip('﻿'))
    body = urllib.parse.urlencode(dict(client_id=t['client_id'], client_secret=t['client_secret'],
                                       refresh_token=t['refresh_token'], grant_type='refresh_token')).encode()
    _tok = json.load(urllib.request.urlopen('https://oauth2.googleapis.com/token', body, timeout=60))['access_token']
    return _tok


def call(url, data=None, method=None, headers=None, raw=False, tries=4):
    for k in range(tries):
        req = urllib.request.Request(url, data=data, method=method, headers={'Authorization': f'Bearer {token()}', **(headers or {})})
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                b = r.read(); return b if raw else json.loads(b or b'{}')
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and k < tries - 1: time.sleep(3 * (k + 1)); continue
            raise RuntimeError(f'Drive {method or "GET"} {url[:120]} -> {e.code}: {e.read()[:400]!r}')
        except urllib.error.URLError:
            if k < tries - 1: time.sleep(3 * (k + 1)); continue
            raise


def listing(prefix='nuggetscope_'):
    q = f"'{FOLDER}' in parents and trashed=false and name contains '{prefix}'"
    out, page = [], None
    while True:
        u = f'{API}/files?' + urllib.parse.urlencode(dict(q=q, pageSize=200, fields='nextPageToken,files(id,name,modifiedTime,size)',
                                                          orderBy='modifiedTime desc', **({'pageToken': page} if page else {})))
        r = call(u); out += r.get('files', []); page = r.get('nextPageToken')
        if not page: return out


def pull(d):
    d = Path(d); d.mkdir(parents=True, exist_ok=True)
    today = dt.date.today(); keep = (today.isoformat(), (today - dt.timedelta(days=1)).isoformat())
    seen = set()
    for f in listing('nuggetscope_job_'):
        n = f['name']
        if not n.endswith('.json') or n in seen or not any(n.startswith(f'nuggetscope_job_{k}') for k in keep): continue
        seen.add(n)                                                # newest copy wins if Drive holds duplicates
        (d / n).write_bytes(call(f"{API}/files/{f['id']}?alt=media", raw=True)); print('pulled', n)
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    os.environ['NS_JOBS'] = str(d)
    import run_job
    run_job.JOBS = d
    job = run_job.pick_job()
    print('job to render:', job or 'none')
    if os.environ.get('GITHUB_OUTPUT'):
        with open(os.environ['GITHUB_OUTPUT'], 'a') as g: g.write(f'job={job or ""}\n')


def push(files):
    have = {}
    for f in listing(): have.setdefault(f['name'], f['id'])
    for p in map(Path, files):
        if not p.exists(): print('skip (missing)', p); continue
        mime = {'.json': 'application/json', '.mp4': 'video/mp4', '.jpg': 'image/jpeg', '.txt': 'text/plain'}.get(p.suffix, 'application/octet-stream')
        data = p.read_bytes()
        if p.name in have:
            call(f"{UP}/files/{have[p.name]}?uploadType=media", data=data, method='PATCH', headers={'Content-Type': mime})
            print('updated', p.name)
        else:
            b = uuid.uuid4().hex
            body = (f'--{b}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n' + json.dumps({'name': p.name, 'parents': [FOLDER]}) +
                    f'\r\n--{b}\r\nContent-Type: {mime}\r\n\r\n').encode() + data + f'\r\n--{b}--\r\n'.encode()
            r = call(f'{UP}/files?uploadType=multipart&fields=id', data=body, method='POST', headers={'Content-Type': f'multipart/related; boundary={b}'})
            have[p.name] = r['id']; print('uploaded', p.name)


if __name__ == '__main__':
    if len(sys.argv) < 3 or sys.argv[1] not in ('pull', 'push'): sys.exit(__doc__)
    pull(sys.argv[2]) if sys.argv[1] == 'pull' else push(sys.argv[2:])

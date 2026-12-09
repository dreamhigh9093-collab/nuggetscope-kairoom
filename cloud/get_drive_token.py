"""One-time: let the GitHub render read/write the NuggetScope jobs folder on Google Drive.

  python cloud/get_drive_token.py CLIENT_SECRET_JSON OUT_JSON

Opens Google's sign-in page in the browser; after you allow access it writes OUT_JSON = {client_id, client_secret, refresh_token}
(put that file's content in the GitHub secret GDRIVE_TOKEN; never commit it). Uses only the standard library.
"""
import http.server, json, secrets, sys, threading, urllib.parse, urllib.request, webbrowser

cs = json.load(open(sys.argv[1]))
c = cs.get('installed') or cs.get('web')
srv = http.server.HTTPServer(('127.0.0.1', 0), http.server.BaseHTTPRequestHandler)
redirect = f'http://127.0.0.1:{srv.server_port}/'
state = secrets.token_urlsafe(16); got = {}


class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        q = dict(urllib.parse.parse_qsl(urllib.parse.urlparse(self.path).query))
        if q.get('state') == state: got.update(q)
        self.send_response(200); self.send_header('Content-Type', 'text/html'); self.end_headers()
        self.wfile.write(b'<h2>Done. You can close this tab and go back to Claude.</h2>' if 'code' in q else b'<h2>Not allowed.</h2>')

    def log_message(self, *a): pass


srv.RequestHandlerClass = H
url = 'https://accounts.google.com/o/oauth2/v2/auth?' + urllib.parse.urlencode(dict(
    client_id=c['client_id'], redirect_uri=redirect, response_type='code', scope='https://www.googleapis.com/auth/drive',
    access_type='offline', prompt='consent', state=state))
print('Opening Google sign-in in your browser. If it does not open, paste this link:\n' + url, flush=True)
webbrowser.open(url)
while 'code' not in got and 'error' not in got: srv.handle_request()
if 'error' in got: sys.exit('access was not given: ' + got['error'])
r = json.load(urllib.request.urlopen('https://oauth2.googleapis.com/token', urllib.parse.urlencode(dict(
    code=got['code'], client_id=c['client_id'], client_secret=c['client_secret'], redirect_uri=redirect,
    grant_type='authorization_code')).encode()))
if 'refresh_token' not in r: sys.exit('Google gave no refresh token; run again')
json.dump(dict(client_id=c['client_id'], client_secret=c['client_secret'], refresh_token=r['refresh_token']), open(sys.argv[2], 'w'))
print('saved', sys.argv[2])
if r.get('refresh_token_expires_in'):
    print(f"WARNING: this key expires in {int(r['refresh_token_expires_in']) // 86400} days because the Google Cloud app is in "
          "'Testing'. Set it to 'In production' (Google Cloud console > OAuth consent screen > Publish app) and run this again.")
else:
    print('key does not expire')

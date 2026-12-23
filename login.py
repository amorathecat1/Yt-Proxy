"""One-shot, PC-only OAuth test. The player container never sees Google credentials."""
import os, json, time, secrets, re, random
from pathlib import Path
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlsplit, parse_qs
from google_auth_oauthlib.flow import InstalledAppFlow
import requests

SCOPES = ['https://www.googleapis.com/auth/youtube.readonly']
HOST = '127.0.0.1:8765'
OUT = Path('/sample/uploads.json')

def google_flow(path):
    c = json.loads(Path(path).read_text(encoding='utf-8-sig'))['installed']
    # Fixed Google endpoints, regardless of contents of the client file.
    config = dict(client_id=c['client_id'], client_secret=c['client_secret'],
                  auth_uri='https://accounts.google.com/o/oauth2/v2/auth',
                  token_uri='https://oauth2.googleapis.com/token')
    return InstalledAppFlow.from_client_config({'installed':config}, SCOPES,
        redirect_uri='http://'+HOST+'/',autogenerate_code_verifier=True)

def fetch_sample(api):
    subs=api('subscriptions',part='snippet',mine='true',maxResults=50,order='relevance')
    ids=[i['snippet']['resourceId']['channelId'] for i in subs]
    if not ids: return []
    channels=api('channels',part='contentDetails',id=','.join(random.sample(ids,min(8,len(ids)))),maxResults=50)
    results={}
    for ch in channels:
        playlist=ch['contentDetails']['relatedPlaylists']['uploads']
        try:
            items=api('playlistItems',part='snippet,status',playlistId=playlist,maxResults=4)
        except requests.HTTPError as e:
            if e.response.status_code in (403,404): continue
            raise
        for i in items:
            s=i['snippet']
            vid=s['resourceId']['videoId']
            if i.get('status',{}).get('privacyStatus')=='public' and re.fullmatch('[a-zA-Z0-9_-]{11}',vid):
                results[vid]=dict(id=vid,title=s['title'],by=s.get('videoOwnerChannelTitle') or s.get('channelTitle',''),date=s.get('publishedAt',''))
                break
    return sorted(results.values(), key=lambda x:x['date'],reverse=True)

def run():
    flow=google_flow('/client.json')
    url,state=flow.authorization_url(access_type='online',prompt='select_account')
    done=False
    success=False
    class Local(BaseHTTPRequestHandler):
        timeout=5
        def log_message(self,*args): pass
        def reply(self,msg,code=200):
            self.send_response(code)
            self.send_header('Cache-Control','no-store')
            self.send_header('Referrer-Policy','no-referrer')
            self.send_header('Content-Type','text/plain; charset=utf-8')
            self.end_headers()
            self.wfile.write(msg.encode())
        def do_GET(self):
            nonlocal done,success
            if self.headers.get('Host')!=HOST: return self.reply('Local PC only',403)
            p=urlsplit(self.path)
            if p.path=='/start':
                self.send_response(302)
                self.send_header('Cache-Control','no-store')
                self.send_header('Location',url)
                self.end_headers()
                return
            q=parse_qs(p.query)
            if p.path!='/' or not secrets.compare_digest(q.get('state',[''])[0].encode(),state.encode()):
                return self.reply('Invalid or expired request',400)
            done=True
            if not q.get('code'): return self.reply('Cancelled. No changes.')
            stage='Google authorization'
            try:
                flow.fetch_token(code=q['code'][0],timeout=25)
                def api(method,**params):
                    nonlocal stage
                    stage='YouTube '+method
                    r=requests.get('https://www.googleapis.com/youtube/v3/'+method,params=params,
                        headers={'Authorization':'Bearer '+flow.credentials.token},timeout=12)
                    r.raise_for_status()
                    return r.json()['items']
                rows=fetch_sample(api)
                stage='Saving sample'
                tmp=OUT.with_suffix('.new')
                tmp.write_text(json.dumps(rows))
                os.replace(tmp,OUT)
                success=True
                msg='Connected. Imported %d public uploads. Tap Home on the iPad test page.'%len(rows)
                if not rows: msg+=' Check that the chosen YouTube channel has subscriptions.'
                print(msg)
                self.reply(msg)
            except Exception as e:
                msg=stage+' failed ('+type(e).__name__+'). Check the README and run login.bat again.'
                print(msg)
                self.reply(msg,502)
    with HTTPServer(('0.0.0.0',8765),Local) as server:
        server.timeout=1
        print('On this PC open http://'+HOST+'/start within 5 minutes.')
        deadline=time.monotonic()+300
        while not done and time.monotonic()<deadline: server.handle_request()
    return success

if __name__=='__main__':
    try: ok=run()
    except Exception as e:
        print('Sign-in helper failed:',type(e).__name__,'Check client.json is a Desktop app credential.')
        ok=False
    raise SystemExit(0 if ok else 1)

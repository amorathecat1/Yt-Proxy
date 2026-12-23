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

def snapshot(api,extended):
    def pages(method,limit,**params):
        token=None
        for n in range(limit):
            result=api(method,maxResults=50,**params,**({'pageToken':token} if token else {}))
            yield from result.get('items',[])
            token=result.get('nextPageToken')
            if not token: break
    subs={}
    for item in pages('subscriptions',10,part='snippet',mine='true',order='relevance'):
        sn=item['snippet']
        subs[sn['resourceId']['channelId']]=sn.get('title','')
    uploads=[]
    lists=[]
    likes=[]
    videos={}
    def collect(pid,maxpages,limit):
        out=[]
        try:
            for i in pages('playlistItems',maxpages,part='contentDetails,status',playlistId=pid):
                v=i.get('contentDetails',{}).get('videoId','')
                if re.fullmatch('[a-zA-Z0-9_-]{11}',v) and v not in out:
                    out.append(v)
                    if len(out)>=limit: break
        except requests.HTTPError as e:
            if e.response.status_code==403:
                reason=e.response.json().get('error',{}).get('errors',[{}])[0].get('reason')
                if reason!='playlistItemsNotAccessible': raise
            elif e.response.status_code!=404: raise
        return out
    channels=list(subs)[:50]
    if channels:
        for c in api('channels',part='contentDetails',id=','.join(channels),maxResults=50).get('items',[]):
            pid=c.get('contentDetails',{}).get('relatedPlaylists',{}).get('uploads')
            if pid: uploads.extend(collect(pid,1,4))
    def add(v):
        if v.get('status',{}).get('privacyStatus')!='public': return
        sn=v['snippet']
        key=v['id']
        if not re.fullmatch('[a-zA-Z0-9_-]{11}',key): return
        d=re.fullmatch(r'PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?',v.get('contentDetails',{}).get('duration',''))
        h,m,s=[int(x or 0) for x in d.groups()] if d else (0,0,0)
        duration=('%d:%02d:%02d'%(h,m,s) if h else '%d:%02d'%(m,s)) if h+m+s else ''
        videos[key]=dict(id=key,title=sn['title'],by=sn.get('channelTitle',''),date=sn.get('publishedAt',''),
            duration=duration,views=v.get('statistics',{}).get('viewCount',''))
    parts='snippet,contentDetails,statistics,status'
    if extended:
        for v in pages('videos',2,part=parts,myRating='like'):
            add(v)
            if v['id'] in videos: likes.append(v['id'])
        for pl in pages('playlists',1,part='snippet,status',mine='true'):
            if pl.get('status',{}).get('privacyStatus')=='public':
                lists.append(dict(title=pl['snippet']['title'],ids=collect(pl['id'],2,100)))
                if len(lists)>=20: break
    needed=list(dict.fromkeys(uploads+[k for p in lists for k in p['ids']]))
    for n in range(0,len(needed),50):
        for v in api('videos',part=parts,id=','.join(needed[n:n+50])).get('items',[]): add(v)
    recent=sorted((k for k in dict.fromkeys(uploads) if k in videos),key=lambda k:videos[k]['date'],reverse=True)
    for p in lists: p['ids']=[i for i in p['ids'] if i in videos]
    return dict(videos=videos,recent=recent,likes=likes,lists=lists,channels=list(subs.values()),
        extended=extended,updated=time.strftime('%Y-%m-%d %H:%M UTC',time.gmtime()))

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
                    return r.json()
                rows=snapshot(api,os.environ.get('LIBRARY_MODE')=='full')
                stage='Saving sample'
                tmp=OUT.with_suffix('.new')
                tmp.write_text(json.dumps(rows))
                os.replace(tmp,OUT)
                success=True
                msg='Imported %d uploads, %d likes and %d playlists. Tap Home on the Mini.'%(len(rows['recent']),len(rows['likes']),len(rows['lists']))
                if not rows['channels']: msg+=' Check that the chosen YouTube channel has subscriptions.'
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

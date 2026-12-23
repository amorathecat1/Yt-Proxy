"""Offline OAuth sync worker. No network listener and no shared credentials with the player."""
import json,os,time,threading
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import requests
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from google.auth.exceptions import RefreshError
from login import snapshot,SCOPES

AUTH=Path('/auth/account.json')
STATE=Path('/auth/cache.json')
BUDGET=Path('/auth/budget.json')
OUT=Path('/sample/uploads.json')
STATUS=Path('/sample/status.json')
FLAG=Path('/jobs/refresh')
def read(path):
    try:return json.loads(path.read_text())
    except (ValueError,OSError):return {}
def save(path,obj):
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(obj))
    os.replace(tmp,path)
def report(text,busy=False,linked=True):
    print(text,flush=True)
    save(STATUS,dict(text=text,busy=busy,linked=linked,at=time.time()))
class Limit(Exception):pass
class Budget:
    def __init__(self):
        self.lock=threading.Lock()
        self.remaining=0
    def charge(self):
        with self.lock:
            if not self.remaining:
                now=time.time()
                blocks=[t for t in read(BUDGET).get('blocks',[]) if t>now-86400]
                if len(blocks)>=425:raise Limit()
                save(BUDGET,dict(blocks=blocks+[now]))
                self.remaining=20
            self.remaining-=1

def refresh(account,old,full,api):
    def pages(method,**q):
        while True:
            r=api(method,maxResults=50,**q)
            yield from r.get('items',[])
            if not r.get('nextPageToken'):break
            q['pageToken']=r['nextPageToken']
    if old.get('key')!=account['key']:old={}
    now=time.time()
    rebuild=full or now-old.get('library_time',0)>=86400
    if rebuild:
        channels={}
        for row in pages('subscriptions',part='snippet',mine='true',order='relevance'):
            sn=row['snippet']
            channels[sn['resourceId']['channelId']]=sn.get('title','')
        ids=list(channels)
        lists={}
        for n in range(0,len(ids),50):
            for item in api('channels',part='contentDetails',id=','.join(ids[n:n+50]),maxResults=50).get('items',[]):
                pid=item.get('contentDetails',{}).get('relatedPlaylists',{}).get('uploads')
                if pid:lists[item['id']]=pid
        lib=snapshot(api,account['extended'])
    else:
        channels,lists,lib=old['channels'],old['lists'],old['library']
    entries={k:v for k,v in old.get('entries',{}).items() if k in lists}
    order=sorted(lists,key=lambda k:entries.get(k,{}).get('checked',0))
    check=order if full or not old else order[:125]
    def fetch(k):
        try:
            r=api('playlistItems',part='contentDetails,status',playlistId=lists[k],maxResults=50,
                  fields='items(contentDetails(videoId,videoPublishedAt),status/privacyStatus)')
        except requests.HTTPError as exc:
            if exc.response.status_code==404:r={}
            elif exc.response.status_code==403 and 'playlistItemsNotAccessible' in exc.response.text:r={}
            else:raise
        pairs=[]
        for item in r.get('items',[]):
            info=item.get('contentDetails',{})
            if item.get('status',{}).get('privacyStatus')=='public' and info.get('videoId'):
                pairs.append([info.get('videoPublishedAt') or '',info['videoId']])
        return k,dict(checked=time.time(),videos=pairs)
    with ThreadPoolExecutor(max_workers=4) as pool:
        for n in range(0,len(check),20):
            report('Checking channels %d–%d of %d'%(n+1,min(n+20,len(check)),len(check)),True)
            for k,v in pool.map(fetch,check[n:n+20]):entries[k]=v
    candidates=sorted((pair for x in entries.values() for pair in x['videos']),reverse=True)
    ids=list(dict.fromkeys(k for _,k in candidates))[:250]
    result=dict(lib,channels=list(channels.values()),videos=dict(lib['videos']))
    details=snapshot(api,False,ids)
    result['videos'].update(details['videos'])
    result['recent']=details['recent'][:200]
    result['updated']=time.strftime('%Y-%m-%d %H:%M UTC',time.gmtime())
    state=dict(key=account['key'],channels=channels,lists=lists,entries=entries,library=lib,
               library_time=now if rebuild else old['library_time'],updated=time.time())
    return result,state

def sync(account,old,full,budget):
    cred=Credentials(None,refresh_token=account['refresh_token'],token_uri='https://oauth2.googleapis.com/token',
                     client_id=account['client_id'],client_secret=account['client_secret'],scopes=SCOPES)
    cred.refresh(Request())
    local=threading.local()
    def api(method,**kw):
        budget.charge()
        if not hasattr(local,'session'):local.session=requests.Session()
        r=local.session.get('https://www.googleapis.com/youtube/v3/'+method,params=kw,
            headers={'Authorization':'Bearer '+cred.token},timeout=20)
        r.raise_for_status()
        return r.json()
    result,state=refresh(account,old,full,api)
    if read(AUTH).get('key')!=account['key']:return
    save(OUT,result)
    save(STATE,state)
    report('Updated %d uploads from %d subscriptions. Checked %d channels this pass.'%(
        len(result['recent']),len(state['channels']),len(state['lists']) if full or not old else min(125,len(state['lists']))))

def main():
    os.umask(0o077)
    budget=Budget()
    previous=None
    due=0
    manual_after=0
    while True:
        account=read(AUTH)
        key=account.get('key')
        if not key:
            if previous is not False:report('Run login.bat on your PC to enable refresh.',linked=False)
            previous=False
            FLAG.unlink(missing_ok=True)
        else:
            now=time.time()
            if previous!=key:
                old=read(STATE)
                due=old.get('updated',0)+1800 if old.get('key')==key else 0
                previous=key
                manual_after=0
                if due>now:report('Automatic refresh enabled.')
            manual=FLAG.exists()
            if manual:
                FLAG.unlink(missing_ok=True)
                if now<manual_after:
                    report('Please wait %d minutes before another full refresh.'%int((manual_after-now)//60+1))
                    manual=False
            if now>=due or manual:
                old=read(STATE)
                if old.get('key')!=key:old={}
                full=manual or not old
                report('Updating your library…',True)
                try:sync(account,old,full,budget)
                except RefreshError:report('Google authorization failed. Run login.bat again on the PC.',linked=False)
                except Limit:report('Local API budget reached. Keeping your last feed until quota frees up.')
                except Exception as exc:report('Refresh failed (%s). Previous feed retained.'%type(exc).__name__)
                FLAG.unlink(missing_ok=True)
                due=time.time()+1800
                if full:manual_after=time.time()+300
        time.sleep(3)
if __name__=='__main__':main()

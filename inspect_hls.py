"""Read-only benchmark. Never print signed media URLs, cookies or raw stderr."""
import json, re, subprocess, time
from urllib.parse import urlsplit, urljoin
from urllib.request import Request, urlopen, HTTPRedirectHandler, build_opener
from urllib.error import HTTPError

def validate(url):
    u = urlsplit(url)
    if u.scheme != 'https' or not (u.hostname or '').endswith('.googlevideo.com') or u.port not in (443,None):
        raise ValueError('Unexpected media host')
    return url

class Redirect(HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        return super().redirect_request(req,fp,code,msg,headers,validate(newurl))

def get(url, headers, size):
    req=Request(validate(url), headers={k:v for k,v in headers.items() if k.lower() in
        ('user-agent','accept','accept-language','origin','referer')})
    with build_opener(Redirect).open(req,timeout=12) as r:
        return r.read(size),r.geturl()

def probe(buf):
    tag=buf[4:8]
    if tag in (b'ftyp',b'styp',b'moof',b'moov',b'sidx'):
        kind='ISO BMFF / MP4'
    elif buf[:1]==buf[188:189]==buf[376:377]==b'G':
        kind='MPEG-TS'
    elif buf.startswith(b'ID3'):
        kind='ID3 prefix (possible packed audio)'
    else: kind='unknown'
    print('  First bytes indicate:',kind)
    r=subprocess.run(['ffprobe','-v','error','-protocol_whitelist','pipe','-show_entries',
      'format=format_name:stream=codec_name,profile,width,height,sample_rate,channels,avg_frame_rate',
      '-of','json','pipe:0'],input=buf,capture_output=True,timeout=12)
    data=json.loads(r.stdout or b'{}')
    print('  Container:',data.get('format',{}).get('format_name','inconclusive'))
    for stream in data.get('streams',[]): print('  Stream:',json.dumps(stream))

def inspect(f):
    h=f.get('http_headers') or {}
    raw,base=get(f['url'],h,2**21)
    if not raw.startswith(b'#EXTM3U'): print('  No readable playlist');return
    lines=[s.strip() for s in raw.decode().splitlines() if s.strip()]
    init=next((s for s in lines if s.startswith('#EXT-X-MAP:')),None)
    print('  Version:',next((s[15:] for s in lines if s.startswith('#EXT-X-VERSION:')),'unspecified'),
          'EXT-X-MAP:',bool(init),'ENDLIST:','#EXT-X-ENDLIST' in lines)
    if any(s.startswith(('#EXT-X-BYTERANGE:', '#EXT-X-STREAM-INF:', '#EXT-X-KEY:')) for s in lines) or (init and 'BYTERANGE' in init):
        print('  Nested, keyed or range-based playlist. Segment check skipped.');return
    first=next(s for s in lines if not s.startswith('#'))
    prefix=b''
    if init:
        prefix,_=get(urljoin(base,re.search(r'URI="([^"]+)"',init)[1]),h,524288)
    media,_=get(urljoin(base,first),h,4*1024*1024)
    probe(prefix+media)

def main():
    t=time.monotonic()
    r=subprocess.run(['yt-dlp','--no-playlist','--skip-download','-J','https://www.youtube.com/watch?v=aqz-KE-bpKQ'],
        capture_output=True,timeout=90)
    print('Lookup took %.1fs'%(time.monotonic()-t))
    if b'403' in r.stderr: print('Lookup reported HTTP 403.')
    if r.returncode: print('Lookup failed, exit',r.returncode);return
    formats=json.loads(r.stdout)['formats']
    for key in ('311','234'):
        print('Format',key)
        f=next((i for i in formats if i.get('protocol','').startswith('m3u8') and
                (i['format_id'].split('-')[0]==key or '/itag/'+key+'/' in i.get('url',''))),None)
        if not f: print('  Missing from this lookup.');continue
        try: inspect(f)
        except HTTPError as e: print('  Media request failed: HTTP',e.code)
        except Exception as e: print('  Check incomplete:',type(e).__name__)

if __name__=='__main__':
    try: main()
    except Exception as e: print('Check failed:',type(e).__name__)

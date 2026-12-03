"""Fetch the original project sources or the optional V3.3 spectrum reference, without login."""
from __future__ import annotations
import argparse, hashlib, json, os, shutil, subprocess as sp, tempfile, time
from pathlib import Path
import urllib.parse as parse
import urllib.request as req

ROOT = Path(__file__).resolve().parents[1]
TEMP_ROOT = Path(os.environ.get('TSAR_PV_TMP', r'D:\temp\codex\tsar-gem-pv-518090801'))
SONG, BV = '518090801', 'BV1Rx41157tT'
NET, API = 'https://music.163.com/', 'https://api.bilibili.com/x/'
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36'
MUSIC_FILE = '518090801 - 鏡面の波 (TSAR Remix).mp3'
REF_FILE = 'BV1Rx41157tT - 坚硬的身体 温柔的心.mp4'
SPECTRUM_BV = 'BV1Fm411r7in'
SPECTRUM_FILE = SPECTRUM_BV + ' - Tell Your World (TSAR Remix).mp4'
BILI_FILES = {BV: REF_FILE, SPECTRUM_BV: SPECTRUM_FILE}

def request(url, ref):
    return req.urlopen(req.Request(url, headers={'Referer':ref, 'User-Agent':UA, 'Accept-Encoding':'identity'}), timeout=45)

def api(url, ref, **params):
    with request(url + '?' + parse.urlencode(params), ref) as r:
        d = json.load(r)
    if d.get('code') not in (0, 200):
        raise RuntimeError(f'API returned {d.get("code")}: {d.get("message", "")}')
    return d

def download(urls, ref, dest):
    last = None
    for url in dict.fromkeys(u for u in urls if u):
        url = 'https://' + url[7:] if url.startswith('http://') else url
        for attempt in range(2):
            try:
                with request(url,ref) as r, dest.open('wb') as f:
                    shutil.copyfileobj(r, f, 1024*1024)
                    total = r.headers.get('Content-Length')
                if not dest.stat().st_size or (total and int(total) != dest.stat().st_size):
                    raise ValueError('incomplete HTTP body')
                return
            except (OSError, ValueError) as ex:
                last = ex
                time.sleep(.4*(attempt+1))
    raise RuntimeError(f'Unable to fetch media: {last}')

def inspect(p, expected, types):
    d = json.loads(sp.check_output(['ffprobe','-v','error','-show_format','-show_streams','-of','json',str(p)],encoding='utf-8'))
    if not types <= {s['codec_type'] for s in d['streams']} or abs(float(d['format']['duration'])-expected) > 2:
        raise RuntimeError(f'{p.name}: missing stream or not the full recording')
    return d

def install(tmp,dst):
    if tmp.drive.lower()==dst.drive.lower(): os.replace(tmp,dst)
    else: shutil.move(str(tmp),str(dst))

def text(tmp,dst,s):
    staged=tmp/dst.name
    staged.write_text(s.rstrip('\r\n')+'\n',encoding='utf-8',newline='\n')
    install(staged,dst)

def meta(tmp,dst,d):
    text(tmp,dst,json.dumps(d,ensure_ascii=False,indent=2))

def netease(tmp,force):
    audio,lyrics=ROOT/'music',ROOT/'lyric'
    for folder in (audio,lyrics): folder.mkdir(exist_ok=True)
    detail=api(NET+'api/song/detail/',NET,id=SONG,ids=f'[{SONG}]')['songs'][0]
    l=api(NET+'api/song/lyric',NET,id=SONG,lv=-1,kv=-1,tv=-1,rv=-1)
    for key,lang in [('lrc','ja'),('tlyric','zh'),('romalrc','romaji')]:
        s=(l.get(key) or {}).get('lyric','')
        if not s and lang=='ja': raise RuntimeError('No timed source lyrics')
        if s: text(tmp,lyrics/f'{SONG}.{lang}.lrc',s)
    track=api(NET+'api/song/enhance/player/url',NET,ids=f'[{SONG}]',br=320000)['data'][0]
    if track.get('type','').lower()!='mp3' or track.get('freeTrialInfo') or not track.get('url'):
        raise RuntimeError('No full public MP3; not using a trial or another recording')
    out=audio/MUSIC_FILE
    src=tmp/'audio.mp3' if force or not out.exists() else out
    if src!=out: download([track['url']],NET,src)
    with src.open('rb') as f: digest=hashlib.file_digest(f,'md5').hexdigest()
    if (track.get('md5') and digest!=track['md5']) or (track.get('size') and src.stat().st_size!=track['size']):
        raise RuntimeError('Source MP3 integrity mismatch (use --force for a damaged existing file)')
    inspect(src,detail['duration']/1000,{'audio'})
    if src!=out: install(src,out)
    meta(tmp,audio/f'{SONG}.info.json',{'id':SONG,'url':NET+'song?id='+SONG,'title':detail['name'],
         'artists':[a['name'] for a in detail['artists']],'album':detail['album']['name'],
         'duration_ms':detail['duration'],'bitrate':track['br'],'md5':digest,
         'lyric_contributors':{k:l[k] for k in ['lyricUser','transUser'] if k in l}})
    print('Verified:',out,flush=True)

def sha256(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def bilibili(tmp,force,bv=BV):
    folder=ROOT/'video'; folder.mkdir(exist_ok=True)
    ref=f'https://www.bilibili.com/video/{bv}/'
    out=folder/BILI_FILES[bv]
    receipt=folder/(bv+'.info.json')
    spectrum=bv==SPECTRUM_BV
    if spectrum and out.exists() and not force:
        saved=json.loads(receipt.read_text(encoding='utf8')) if receipt.exists() else {}
        if saved.get('bvid')!=bv or not isinstance(saved.get('duration_s'),(int,float)) or saved.get('sha256')!=sha256(out):
            raise RuntimeError('Existing spectrum reference lacks a matching receipt. Inspect it or use --force.')
        inspect(out,saved['duration_s'],{'video','audio'})
        print('Verified offline:',out,flush=True)
        return
    d=api(API+'web-interface/view',ref,bvid=bv)['data']; page=d['pages'][0]
    if d['bvid']!=bv:
        raise RuntimeError('Unexpected Bilibili work')
    if force or not out.exists():
        play=api(API+'player/playurl',ref,bvid=bv,cid=page['cid'],qn=80,fnval=4048,fnver=0,fourk=1)['data']
        if play.get('is_preview') in (1,True,'1','true'): raise RuntimeError('Only a preview')
        dash=play.get('dash') or {}
        if not dash.get('video') or not dash.get('audio'):
            raise RuntimeError('No public full DASH video/audio pair offered')
        v=max(dash['video'],key=lambda s:(s['height'],s['codecs'].startswith('avc'),s['bandwidth']))
        a=max(dash['audio'],key=lambda s:(s['bandwidth'],s.get('id',0) if spectrum else 0))
        for s,name in [(v,'v.m4s'),(a,'a.m4s')]:
            download([s.get('baseUrl') or s.get('base_url')]+(s.get('backupUrl') or s.get('backup_url') or []),ref,tmp/name)
        mux=tmp/'reference.mp4'
        sp.run(['ffmpeg','-nostdin','-v','error','-y','-i',str(tmp/'v.m4s'),'-i',str(tmp/'a.m4s'),
                '-map','0:v:0','-map','1:a:0','-c','copy','-movflags','+faststart',str(mux)],check=True)
        inspect(mux,page['duration'],{'audio','video'})
        if spectrum:
            sp.run(['ffmpeg','-nostdin','-v','error','-xerror','-i',str(mux),'-map','0:v:0','-map','0:a:0','-f','null','-'],check=True)
        install(mux,out)
    actual=inspect(out,page['duration'],{'audio','video'}); vs=next(s for s in actual['streams'] if s['codec_type']=='video')
    details={'url':ref,'bvid':bv,'cid':page['cid'],'title':d['title'],
         'uploader':d['owner']['name'],'description':d['desc'],'duration_s':page['duration'],
         'downloaded_resolution':[vs['width'],vs['height']]}
    if spectrum:
        details.update(duration_actual_s=float(actual['format']['duration']),fps=vs['avg_frame_rate'],
                       bytes=out.stat().st_size,sha256=sha256(out),purpose='V3.3 sky-disc spectrum: reference only')
    meta(tmp,receipt,details)
    print('Verified:',out,flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--only',choices=['all','netease','bilibili','spectrum-reference'],default='all',
                   help='all = original two sources; spectrum-reference = only the optional Tell Your World reference')
    p.add_argument('--force',action='store_true',help='replace existing media with fresh downloads')
    args=p.parse_args(); TEMP_ROOT.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='fetch-',dir=TEMP_ROOT) as work:
        if args.only in ('all','netease'): netease(Path(work),args.force)
        if args.only in ('all','bilibili'): bilibili(Path(work),args.force)
        if args.only=='spectrum-reference': bilibili(Path(work),args.force,SPECTRUM_BV)

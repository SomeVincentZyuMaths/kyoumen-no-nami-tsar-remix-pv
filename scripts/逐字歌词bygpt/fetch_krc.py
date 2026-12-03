"""Get this exact public KuGou lyric; keep timing evidence, never an access key."""
import argparse, base64, json, re, zlib
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'lyric' / '逐字bygpt' / 'kugou.163817951.json'
ID = '163817951'

def api(endpoint, **q):
    req = Request('https://lyrics.kugou.com/' + endpoint + '?' + urlencode(q),
                  headers={'User-Agent': 'KuGou2012-9020-Metadata-SearchArtistLyric'})
    with urlopen(req, timeout=20) as response:
        return json.loads(response.read().decode('utf-8-sig'))

def fetch():
    choices = api('search', ver=1, man='yes', client='pc', keyword='TSAR 鏡面の波', duration=268930)['candidates']
    c = next(c for c in choices if str(c['id']) == ID and int(c['duration']) == 268930)
    body = api('download', ver=1, client='android', id=ID, accesskey=c['accesskey'], fmt='krc', charset='utf8')
    raw = base64.b64decode(body['content'], validate=True)
    if raw[:4] != b'krc1': raise ValueError('Not the expected word-timed KRC')
    key = bytes([64,71,97,119,94,50,116,71,81,54,49,45,206,210,110,105])
    text = zlib.decompress(bytes(v ^ key[i % 16] for i,v in enumerate(raw[4:]))).decode('utf-8-sig')
    language = json.loads(base64.b64decode(re.search(r'\[language:([^\]]+)\]', text)[1]))['content']
    roma = next(x['lyricContent'] for x in language if int(x['type']) == 0)
    rows = []
    for line in text.splitlines():
        m = re.match(r'^\[(\d+),(\d+)\]', line)
        if not m: continue
        words = [[w.strip(), int(m[1])+int(s), int(m[1])+int(s)+int(d)]
                 for s,d,w in re.findall(r'<(\d+),(\d+),\d+>([^<]*)', line)]
        rows.append(words)
    if len(roma) != len(rows): raise ValueError('Romanization rows shifted; inspect manually')
    result = []
    for words,r in zip(rows,roma):
        if not words or words[0][1] < 10000: continue
        if len(r) != len(words): raise ValueError(('Reading count mismatch',words[0],len(r)))
        result.append([[w,s,e,reading.strip()] for (w,s,e),reading in zip(words,r)])
    if len(result)!=31 or sum(map(len,result))!=272: raise ValueError('Candidate changed; review before overwriting')
    return {'candidate':ID,'duration_ms':268930,'unit':'ms','columns':['ja','start','end','romaji'],'rows':result}

if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--out',type=Path,default=OUT)
    a=p.parse_args(); data=fetch(); a.out.parent.mkdir(parents=True,exist_ok=True)
    a.out.write_text(json.dumps(data,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf-8',newline='\n')
    print(f'{len(data["rows"])} sung lines / 272 anchors -> {a.out}')

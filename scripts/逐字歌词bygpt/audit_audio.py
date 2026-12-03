"""Optional acoustic rebuild, using the local MMS_FA environment. No audio leaves this machine."""
import argparse, hashlib, os, subprocess
from pathlib import Path
os.environ.setdefault('TORCH_HOME',r'D:\cache\torch')
import numpy as np
import torch
import torchaudio
from editorial import ROOT, FROZEN, evidence, put

SR=16000
def pcm(path):
    return np.frombuffer(subprocess.check_output(['ffmpeg','-nostdin','-v','error','-i',str(path),'-ac','1','-ar',str(SR),'-f','f32le','pipe:1']),'<f4').copy()

def release(rms,start,next_start,ctc_end,k_end,gem_end):
    # Keep voiced vowels through CTC blanks; release only on a sustained energy valley.
    cap=next_start; stop=min(cap,max(ctc_end+520,k_end or 0,gem_end or 0,start+85))
    a,b=start//10,max(start//10+1,(stop+9)//10); band=rms[a:b]
    if not len(band):return min(cap,start+65)
    level=max(-46.,float(np.percentile(band,88))-21.); quiet=0
    for j in range(max(a,(max(start+60,ctc_end-90))//10),b):
        quiet=quiet+1 if rms[j]<level else 0
        if quiet>=15: return min(cap,max(start+55,(j-quiet+2)*10))
    return min(cap,max(start+55,stop))

def features(w):
    frames=np.lib.stride_tricks.sliding_window_view(w,640)[::160]; amp=np.abs(np.fft.rfft(frames*np.hanning(640))).astype('f4')
    edges=np.unique(np.geomspace(4,260,42).astype(int)); mel=np.stack([np.log(np.maximum(amp[:,a:b].mean(1),.00003)) for a,b in zip(edges,edges[1:])],axis=1)
    delta=np.diff(mel,axis=0,prepend=mel[:1]); return np.concatenate([mel-mel.mean(1,keepdims=True),delta*1.7],axis=1)

def echo_probe(mix):
    f=features(mix); out=[]
    for src,target in [(232.80,254.91),(233.05,255.15),(233.23,255.38),(234.02,256.14)]:
        # Same recording, not a rigid copy of the previous line. Independently compare local spectral dynamics.
        a=round(src*100); cand=range(round((target-.30)*100),round((target+.30)*100)+1); n=38
        def norm(q):q=q-q.mean(0);return q/(np.linalg.norm(q)+1e-9)
        ref=norm(f[a:a+n]); scores=[float(np.sum(ref*norm(f[j:j+n]))) for j in cand]; i=int(np.argmax(scores))
        out.append([round(src*1000),cand[i]*10,round(scores[i],3)])
    return out

def compare_prefixes(w,mix,model,dic,dev,ev):
    """Score equal-length windows in the *same* emission sequence against the all-blank path.
    A stem is not a second recording: vocal separation can remove a real syllable. Keep both scores."""
    base,end=128300,149720; result={}
    spans=[(20,0,3,1400),(20,3,5,1300),(20,5,8,1350),(21,0,3,1400),(21,3,6,1400)]
    for label,wave in [('mix',mix),('stem',w)]:
        segment=torch.from_numpy(wave[base*16:end*16]).unsqueeze(0).to(dev)
        em=model(segment)[0].log_softmax(-1);step=(end-base)/em.shape[1]
        for line,i,j,duration in spans:
            group=ev[line-1][i:j];text=''.join(u['roma'] for u in group)
            candidates={src:group[0][src][0] for src in ('k','g')}
            entry=result.setdefault(text,dict(line=line,start_ms=candidates,window_ms=duration))
            target=torch.tensor([[dic[c] for c in text]],device=dev,dtype=torch.long);scores={}
            for src,t in candidates.items():
                start=round((t-base)/step);e=em[:,start:start+round(duration/step)]
                loss=torch.nn.functional.ctc_loss(e.transpose(0,1),target,[e.shape[1]],[len(text)],reduction='sum')
                scores[src]=round(-loss.item()-e[0,:,0].sum().item(),2)
            entry[label]=scores
    return result

def main(vocals,music):
    if hashlib.md5(music.read_bytes()).hexdigest()!='da49c23a864e15e28eac648250f2f698': raise ValueError('Use the full local TSAR master')
    w=pcm(vocals);mix=pcm(music)
    if abs(len(w)-len(mix))>SR*.1:raise ValueError('Stem/master duration mismatch')
    rms=10*np.log10(np.maximum(1e-12,(w[:len(w)//160*160].reshape(-1,160)**2).mean(1))); ev=evidence()
    dev='cuda' if torch.cuda.is_available() else 'cpu';torch.set_num_threads(4)
    bundle=torchaudio.pipelines.MMS_FA;model=bundle.get_model(with_star=False).to(dev).eval();dic=bundle.get_dict(star=None)
    rows=[]; disputed={}; echoes=echo_probe(mix)
    with torch.inference_mode():
        prefixes=compare_prefixes(w,mix,model,dic,dev,ev)
        for no,units in enumerate(ev,1):
            pairs=[v for u in units for v in (u['k'],u['g']) if v];lo=max(0,min(v[0] for v in pairs)-440);hi=max(v[1] for v in pairs)+320
            seg=torch.from_numpy(w[lo*16:hi*16]).unsqueeze(0).to(dev);em=model(seg)[0].log_softmax(-1);step=seg.shape[-1]/16/em.shape[1]
            letters=''.join(u['roma'] for u in units)
            def targets(s):return torch.tensor([[dic[c] for c in s]],device=dev,dtype=torch.int32)
            aligned,scores=torchaudio.functional.forced_align(em,targets(letters),blank=0)
            tokens=torchaudio.functional.merge_tokens(aligned[0],scores[0].exp());assert len(tokens)==len(letters)
            if no==30:
                for s in ['utanikaeteiku','futarikaeteiku']:
                    loss=torch.nn.functional.ctc_loss(em.transpose(0,1),targets(s).long(),[em.shape[1]],[len(s)],reduction='sum')
                    disputed[s]=round(-loss.item(),2)
            i=0;r=[]
            for j,u in enumerate(units):
                spans=tokens[i:i+len(u['roma'])];i+=len(spans)
                ct=[round(lo+spans[0].start*step),round(lo+spans[-1].end*step)]; qual=round(sum(s.score for s in spans)/len(spans),3)
                k,g=u['k'],u['g']; candidates=[(v[0],name) for v,name in ((k,'KRC'),(g,'Gemini')) if v and v[1]>v[0]]
                if not candidates or no==30 and j<2:candidates=[(k[0],'KRC')]
                nearest,name=min(candidates,key=lambda x:abs(x[0]-ct[0]));st=nearest
                if len(candidates)==2 and abs(k[0]-g[0])<=150:st=nearest
                elif abs(nearest-ct[0])>100 and qual>=.12 and (not k or abs(ct[0]-k[0])<560):st,name=ct[0],'MMS/re-reading'
                if no==1 and j==0:st,name=g[0],'Gemini/stem-onset'
                # Two "dareka..." entrances within six seconds. Only switch the reviewed phrase
                # if the *recording* distinguishes its two candidate windows by a clear margin.
                if no in (20,21):
                    prefix=('darekao' if j<3 else 'omou' if j<5 else 'kotobawa') if no==20 else ('darekano' if j<3 else 'omoini' if j<6 else None)
                    if prefix and prefixes[prefix]['mix']['k']-prefixes[prefix]['mix']['g']>=5.:
                        st,name=k[0],'KRC/mix-window-review'
                if no==22:st,name=k[0],'KRC/zero-span-repair'
                if no==30 and j<2:st,name=k[0],'KRC/corrected-text'
                if no==35:
                    # Weak echo mostly rejected by the stem separator. Work against the mix;
                    # bound the first two intervals with repeat matching, keep the weak suffix as ONE word.
                    st=[254900,max(255050,min(255360,echoes[1][1])),max(255395,min(255730,echoes[2][1])),max(256050,min(256450,echoes[3][1]))][j]
                    name='mix/reprise-onset' if j==0 else 'mix/reprise-estimate'
                r.append(dict(ja=u['ja'],k=k,g=g,ctc=ct,p=qual,start=st,source=name,
                              review=not k or not g or (g[1]<=g[0] or abs(k[0]-g[0])>150 or k[1]-k[0]>850 or g[1]-g[0]>850)))
            rows.append(r)
    flat=[u for row in rows for u in row];starts=[u['start'] for u in flat]
    # Enforce at least two display frames without moving stable earlier evidence unnecessarily.
    for i in range(len(flat)-2,-1,-1):starts[i]=min(starts[i],starts[i+1]-68)
    for i,u in enumerate(flat):
        st=starts[i];nxt=starts[i+1] if i+1<len(flat) else 260000
        if st!=u['start']:u['source']+='/order';u['review']=True
        u['start']=st
        u['end']=release(rms,st,nxt,u['ctc'][1],(u['k'] or [0,0])[1],(u['g'] or [0,0])[1])
        if nxt-u['end']<120:u['end']=nxt
        if u['source'].startswith('mix/reprise'):u['end']=nxt if i+1<len(flat) else 257820
    data={'unit':'ms','source_md5':'da49c23a864e15e28eac648250f2f698','mms':'MMS_FA / local separated vocals',
          'disputed_ctc_log_likelihood':disputed,'prefix_window_ctc_vs_blank':prefixes,'weak_echo_mix_matches_ms_score':echoes,'lines':rows}
    put(FROZEN,data);print('Frozen',len(flat),'units;',sum(u['review'] for u in flat),'flagged and compared;',disputed,echoes)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--vocals',required=True,type=Path);p.add_argument('--music',type=Path,default=next((ROOT/'music').glob('518090801*.mp3'),None));a=p.parse_args();main(a.vocals,a.music)

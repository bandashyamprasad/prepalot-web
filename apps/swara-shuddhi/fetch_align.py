import urllib.request
"""Fetches a free recitation, checks its sound, and times every subtitle line to it with real forced alignment.
Usage: python fetch_align.py <chant id> <path to mantra-helper/site/data>
Source: Vedamantram.org recitations by Sri Venkata Sastry, copies on archive.org (free to share with credit, religious use).
Writes out/<id>/<id>.mp3 (mono), out/<id>/report.json (sound checks, voice steadiness, start/end and a confidence score per line)."""
import os,sys,re,json,subprocess,urllib.request,numpy as np,torch
SRC={
 "lalita-sahasranama":("LalitaSahasranam","lalitasahasranama.mp3"),
 "vishnu-sahasranama":("VishnuSahasranam","VishnuSahasranam.mp3"),
 "ramaraksha-stotram":("RamaRakshaStotra","RamaRakshaStotra.mp3"),
 "ganapati-atharvashirsha":("GanapatiAtharvashirsha","GanapatiAtharvashirsha.mp3"),
 "narayana-suktam":("NarayanaSuktam","NarayanaSuktam.mp3"),
 "purusha-suktam":("PurushaSukta","PurushaSukta.mp3"),
 "ganesha-pancharatnam":("GaneshaPancharathnam","GaneshaPancharatnamFromAdiSankara.mp3"),
 "subramanya-ashtakam":("SubramanyaAshtakam","SubramanyaAshtakam.mp3"),
}
cid,data=sys.argv[1],sys.argv[2];ident,fn=SRC[cid];out=f"out/{cid}";os.makedirs(out,exist_ok=True)
# full source page from Sanskrit Wikisource, kept beside the report so opening and closing parts can be added as text
PAGE={"narayana-suktam":2197,"vishnu-sahasranama":269,"lalita-sahasranama":5369}
if cid in PAGE:
    try:
        rq=urllib.request.Request(f"https://sa.wikisource.org/w/index.php?curid={PAGE[cid]}&action=raw",headers={"User-Agent":"swarashuddhi-text-check/1.0"})
        open(f"{out}/source.txt","wb").write(urllib.request.urlopen(rq,timeout=60).read())
    except Exception as ex:print("source page not fetched",ex,flush=True)
url=f"https://archive.org/download/{ident}/{fn}";raw=f"{out}/raw.mp3"
urllib.request.urlretrieve(url,raw);print("downloaded",os.path.getsize(raw),"bytes",flush=True)
def pcm(f,sr=16000):
    return np.frombuffer(subprocess.run(["ffmpeg","-v","error","-i",f,"-ac","1","-ar",str(sr),"-f","f32le","-"],capture_output=True,check=True).stdout,dtype=np.float32)
x=pcm(raw);dur=len(x)/16000
# sound checks (same bars as tools/audio_gate.py in the app repo)
n=1<<int(np.log2(len(x)));n=min(n,1<<24);sp=np.abs(np.fft.rfft(x[:n]*np.hanning(n)));fr=np.fft.rfftfreq(n,1/16000);e=sp**2
low=100*e[fr<100].sum()/e.sum();voice=100*e[(fr>=200)&(fr<=3000)].sum()/e.sum()
med=np.median(sp[(fr>=100)&(fr<=2000)]);b=(fr>=40)&(fr<=90);tone=20*np.log10(sp[b].max()/med)
w=800;rms=np.sqrt(np.convolve(x**2,np.ones(w)/w,"valid")[::w]);floor=20*np.log10(np.percentile(rms,10)+1e-9);pk=20*np.log10(np.abs(x).max()+1e-9)
gate={"under100_pct":round(float(low),1),"tone40_90_db":round(float(tone)),"floor_db":round(float(floor)),"voice_pct":round(float(voice)),"peak_db":round(float(pk),1)}
gate["pass"]=bool(low<5 and tone<=30 and floor<-35 and voice>15)
# voice steadiness: median pitch in 20 s windows
def f0(s):
    fs=[];m=640
    for i in range(0,len(s)-m*2,1600):
        q=s[i:i+m*2]
        if np.sqrt((q**2).mean())<0.02:continue
        q=q-q.mean();ac=np.correlate(q,q,"full")[len(q)-1:];k=40+np.argmax(ac[40:230])
        if ac[k]/ac[0]>0.5:fs.append(16000/k)
    return float(np.median(fs)) if len(fs)>5 else 0
win=[f0(x[i:i+320000]) for i in range(0,len(x)-160000,320000)];vw=[v for v in win if v]
gm=float(np.median(vw)) if vw else 0;odd=[(i*20,round(v)) for i,v in enumerate(win) if v and abs(v-gm)/gm>0.25]
pitch={"median_hz":round(gm),"windows":len(vw),"odd_windows":odd[:40],"odd_count":len(odd)}
subprocess.run(["ffmpeg","-v","error","-y","-i",raw,"-af","highpass=f=70,loudnorm=I=-18:TP=-2","-ac","1","-ar","44100","-b:a","64k",f"{out}/{cid}.mp3"],check=True)
# SHIP=1 keeps the file exactly as published, for the app (the reciter asked that it stays unchanged)
os.replace(raw,f"{out}/{cid}-orig.mp3") if os.environ.get("SHIP")=="1" else os.remove(raw)
# forced alignment of our text
chant=json.load(open(f"{data}/{cid}.json"))
def clean(t):
    t=re.sub(r"[॥।|]+\s*[०-९0-9]*\s*[॥।|]*"," ",t.replace("\n"," "));t=re.sub(r"[^\u0900-\u097F\s]"," ",t);t=re.sub(r"[०-९]"," ",t);return re.sub(r"\s+"," ",t).strip()
# optional notes on how this reciter's version differs from our text: content/recension/<id>.json in the app repo
# {"drop":[line numbers he does not recite], "before":["extra lines he recites first"], "after":["extra lines at the end"]}
rp=os.path.join(os.path.dirname(os.path.dirname(data.rstrip("/"))),"content","recension",cid+".json")
rec=json.load(open(rp)) if os.path.exists(rp) else {}
seq=[("before-%d"%(i+1),t) for i,t in enumerate(rec.get("before",[]))]+[(n,l["dev"]) for n,l in enumerate(chant["lines"],1) if n not in rec.get("drop",[])]+[("after-%d"%(i+1),t) for i,t in enumerate(rec.get("after",[]))]
# "order": the full recited sequence, each item one of our line numbers or a line of extra text
if rec.get("order"):
    seq=[(x,chant["lines"][x-1]["dev"]) if isinstance(x,int) else ("extra-%d"%(k+1),x) for k,x in enumerate(rec["order"])]
# "alt": the same words written pada by pada, used only for matching where a long joined word blurs a line boundary
seq=[(k,rec.get("alt",{}).get(str(k),t)) for k,t in seq]
ids=[k for k,_ in seq];lines=[clean(re.sub(r"\([^)]*\)"," ",t)) for _,t in seq];counts=[len(l.split()) for l in lines];text=" ".join(lines)
from ctc_forced_aligner import load_audio,load_alignment_model,generate_emissions,preprocess_text,get_alignments,get_spans,postprocess_results
model,tok=load_alignment_model("cpu",dtype=torch.float32)
wav=load_audio(f"{out}/{cid}.mp3",model.dtype,model.device)
em,stride=generate_emissions(model,wav,batch_size=4)
ts,tx=preprocess_text(text,romanize=True,language="san")
seg,sc,blank=get_alignments(em,ts,tok);spans=get_spans(ts,seg,blank);res=postprocess_results(tx,spans,stride,sc)
words=[r for r in res if r.get("text") and r["text"]!="<star>"]
print("words in text",sum(counts),"words aligned",len(words),flush=True)
rep=[];i=0;ok=len(words)==sum(counts)
if ok:
    for n,(l,c) in zip(ids,zip(lines,counts)):
        ws=words[i:i+c];i+=c
        if not ws:rep.append({"line":n,"start":None,"end":None,"score":None});continue
        rep.append({"line":n,"start":round(ws[0]["start"],2),"end":round(ws[-1]["end"],2),"score":round(float(np.mean([w.get("score",0) for w in ws])),2),"words":c})
good=[r for r in rep if r.get("start") is not None]
if good:
    pace=float(np.median([(r["end"]-r["start"])/r["words"] for r in good]))
    for r in good:
        if (r["end"]-r["start"])/r["words"]>2.5*pace:
            # an over-long first line means a word was matched inside an opening we do not have, so keep its end; elsewhere keep the start
            if r is good[0]:r["start_raw"]=r["start"];r["start"]=round(r["end"]-1.3*pace*r["words"],2)
            else:r["end_raw"]=r["end"];r["end"]=round(r["start"]+1.3*pace*r["words"],2)
    # first line pulled into an opening we do not have: it shows as stretched, or as a long silence before line 2
    if len(good)>1:
        f,g=good[0],good[1];span=1.15*pace*f["words"]
        if g["start"]-f["end"]>5 or (f["end"]-f["start"])>1.6*span:
            f.setdefault("start_raw",f["start"]);f["end"]=round(g["start"]-0.2,2);f["start"]=round(max(0,f["end"]-span),2);f["placed"]="by pace"
    a0=max(0,good[0]["start"]-0.3);b0=min(good[min(3,len(good)-1)]["end"]+0.4,a0+45)
    subprocess.run(["ffmpeg","-v","error","-y","-ss",str(a0),"-t",str(b0-a0),"-i",f"{out}/{cid}.mp3","-af","afade=t=in:d=0.05,afade=t=out:st=%.2f:d=0.3"%(b0-a0-0.3),"-b:a","64k",f"{out}/sample.mp3"],check=True)
# sync audit, every line: (1) match it again inside a small window of its neighbours and see how far its start moves,
# (2) match the NEXT line's words onto this line's sound; the right words must score clearly better than the wrong ones
audit={}
if ok and len(rep)>2:
    fr=lambda t:int(max(0,t)*1000/stride)
    def fit(txt,t0,t1):
        e=em[fr(t0):fr(t1)];a,b=preprocess_text(txt,romanize=True,language="san");sg,s2,bl=get_alignments(e,a,tok)
        return [x for x in postprocess_results(b,get_spans(a,sg,bl),stride,s2) if x.get("text") and x["text"]!="<star>"]
    dr=[];wrong=[]
    for i,r in enumerate(rep):
        try:
            a=max(0,i-1);b=min(len(rep)-1,i+1);t0=max(0,rep[a]["start"]-1.5)
            w=fit(" ".join(lines[a:b+1]),t0,rep[b]["end"]+1.5);k=sum(counts[a:i])
            r["drift"]=round(abs(t0+w[k]["start"]-r["start"]),2);dr.append(r["drift"])
            if i+1<len(rep) and lines[i+1]!=lines[i]:
                t0=max(0,r["start"]-0.3);own=fit(lines[i],t0,r["end"]+0.3);oth=fit(lines[i+1],t0,r["end"]+0.3)
                r["own"]=round(float(np.mean([x.get("score",0) for x in own])),2);r["other"]=round(float(np.mean([x.get("score",0) for x in oth])),2)
                if r["own"]<=r["other"]+0.15:wrong.append(r["line"])
        except Exception as ex:r["audit_error"]=str(ex)[:80]
    if dr:audit={"lines_checked":len(dr),"drift_max_s":max(dr),"drift_p95_s":round(float(np.percentile(dr,95)),2),"drift_median_s":round(float(np.median(dr)),2),
        "drift_over_half_s":[r["line"] for r in rep if r.get("drift",0)>0.5][:60],"words_not_clearly_right":wrong[:60]}
# "clip": [from, to] seconds, a short piece for a person to listen to where the check cannot decide
if rec.get("clip"):
    ca,cb=rec["clip"];subprocess.run(["ffmpeg","-v","error","-y","-ss",str(ca),"-t",str(cb-ca),"-i",f"{out}/{cid}.mp3","-b:a","64k",f"{out}/clip.mp3"],check=False)
scores=[r["score"] for r in rep if r.get("score") is not None]
summary={"id":cid,"source":url,"duration_s":round(dur,1),"gate":gate,"pitch":pitch,"aligned":ok,"lines":len(lines),
 "first_line_start":rep[0]["start"] if rep else None,"last_line_end":rep[-1]["end"] if rep else None,
 "audit":audit,"score_median":round(float(np.median(scores)),2) if scores else None,"score_p10":round(float(np.percentile(scores,10)),2) if scores else None,
 "weak_lines":[r["line"] for r in rep if r.get("score") is not None and r["score"]<(np.median(scores)-3*np.std(scores))][:60]}
json.dump({"summary":summary,"lines":rep},open(f"{out}/report.json","w"),ensure_ascii=False,indent=1)
print("SUMMARY",json.dumps(summary,ensure_ascii=False),flush=True)
for r in rep[:6]+rep[-4:]:print("LINE",json.dumps(r),flush=True)

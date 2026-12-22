"""Makes several candidate readings of each subtitle line with AI4Bharat Indic Parler-TTS (Apache 2.0), listens to each with
faster-whisper, scores it against the subtitle text, and keeps the best one. Catches extra words at the start, missing words and garbled lines.
Usage: python parler_select.py <chant.json> <from> <to> <voice-family: female|male> [candidates_per_description=2]
Writes out/<chant>/NNN.mp3 (volume evened out), out/<chant>/report.json (every candidate's error rate, the pick, flags). Needs HF_TOKEN."""
import os,sys,re,json,time,subprocess,torch,numpy as np,soundfile as sf
from transformers import AutoTokenizer
from parler_tts import ParlerTTSForConditionalGeneration
from faster_whisper import WhisperModel
path,a,b,fam=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]),sys.argv[4];K=int(sys.argv[5]) if len(sys.argv)>5 else 2
DESC={
 "female":[
  "Divya delivers a slow, calm, melodious devotional chant in a warm, gentle, loving voice, with a soft rising and falling musical tone and long smooth vowels. Very clear audio, very close recording, no background noise.",
  "Anjali recites very slowly in a soft, sweet, motherly voice, like a bhajan sung gently, expressive and smooth, with natural pauses between phrases. Very clear audio, very close recording, no background noise.",
 ],
 "male":[
  "Rohit chants in a deep, calm, warm and gentle voice, very slowly, with a soft musical rise and fall and long smooth vowels. Very clear audio, very close recording, no background noise.",
  "Aryan recites very slowly in a soothing, kind voice, like a devotional singer at rest, expressive and smooth, with natural pauses. Very clear audio, very close recording, no background noise.",
 ]}[fam]
chant=json.load(open(path));cid=chant["id"]
def clean(t):
    t=t.replace("\n"," ");t=re.sub(r"[॥|]+\s*[०-९0-9]*\s*[॥|]*","।",t);return re.sub(r"\s+"," ",t).strip()
def letters(t):return re.sub(r"[^\u0900-\u097F]|[।॥०-९\u093C]","",t.replace("ऽ",""))
def lev(x,y):
    p=list(range(len(y)+1))
    for i,cx in enumerate(x,1):
        c=[i]
        for j,cy in enumerate(y,1):c.append(min(p[j]+1,c[j-1]+1,p[j-1]+(cx!=cy)))
        p=c
    return p[-1]
M="ai4bharat/indic-parler-tts";tok=os.environ.get("HF_TOKEN")
model=ParlerTTSForConditionalGeneration.from_pretrained(M,token=tok).to("cpu").eval()
tk=AutoTokenizer.from_pretrained(M,token=tok);dk=AutoTokenizer.from_pretrained(model.config.text_encoder._name_or_path)
sr=model.config.sampling_rate;asr=WhisperModel("small",device="cpu",compute_type="int8")
os.makedirs(f"out/{cid}",exist_ok=True);rep=[]
def f0(w):
    x=w[np.arange(0,len(w),sr/16000).astype(int)];fs=[];n=640
    for i in range(0,len(x)-n*2,320):
        s=x[i:i+n*2]
        if np.sqrt((s**2).mean())<0.02:continue
        s=s-s.mean();ac=np.correlate(s,s,'full')[len(s)-1:];lo,hi=40,230;k=lo+np.argmax(ac[lo:hi])
        if ac[k]/ac[0]>0.5:fs.append(16000/k)
    return float(np.median(fs)) if fs else 0
for n,l in enumerate(chant["lines"],1):
    if n<a or n>b:continue
    txt=clean(l["dev"]);tgt=letters(txt);cands=[]
    for di,d in enumerate(DESC):
        ids=dk(d,return_tensors="pt").input_ids
        for s in range(K):
            seed=1000*n+10*di+s;torch.manual_seed(seed);t0=time.time()
            with torch.no_grad():g=model.generate(input_ids=ids,prompt_input_ids=tk(txt,return_tensors="pt").input_ids)
            w=g.cpu().numpy().squeeze().astype("float32");k=np.where(np.abs(w)>0.01)[0]
            if len(k):w=w[max(0,k[0]-int(.12*sr)):k[-1]+int(.25*sr)]
            sf.write("tmp.wav",w,sr);seg,_=asr.transcribe("tmp.wav",language="hi",beam_size=3,vad_filter=False)
            heard=" ".join(x.text for x in seg);hl=letters(heard);cer=lev(tgt,hl)/max(1,len(tgt))
            secs=len(w)/sr;cps=len(tgt)/secs
            pen=cer+(0.3 if cps>11 else 0)+(0.3 if cps<2.5 else 0)
            cands.append({"desc":di,"seed":seed,"cer":round(cer,3),"seconds":round(secs,2),"chars_per_s":round(cps,1),"heard":heard,"score":round(pen,3),"f0":round(f0(w))})
            sf.write(f"out/{cid}/_{n:03d}_{di}_{s}.wav",w,sr);print(n,di,s,"cer",round(cer,2),round(secs,1),"s",int(time.time()-t0),"s to make",flush=True)
    rep.append({"line":n,"text":txt,"all":cands})
# one voice for the whole chant: the description whose best takes are closest to the text on average
D=min(range(len(DESC)),key=lambda di:np.mean([min(c["score"] for c in r["all"] if c["desc"]==di) for r in rep]))
print("voice description chosen for every line:",D,flush=True)
for r in rep:
    n=r["line"];mine=[c for c in r["all"] if c["desc"]==D];best=min(mine,key=lambda c:c["score"]);si=mine.index(best)
    src=f"out/{cid}/_{n:03d}_{D}_{si}.wav"
    subprocess.run(["ffmpeg","-v","error","-y","-i",src,"-af","afade=t=in:d=0.03,loudnorm=I=-18:TP=-2,aresample=44100","-ac","1","-b:a","96k",f"out/{cid}/{n:03d}.mp3"],check=True)
    r["pick"]=best;r["flag"]=best["cer"]>0.5
    print("line",n,"cer",best["cer"],"f0",best["f0"],"heard:",best["heard"],flush=True)
for f in os.listdir(f"out/{cid}"):
    if f.startswith("_"):os.remove(f"out/{cid}/"+f)
fl=[r["line"] for r in rep if r["flag"]]
json.dump({"id":cid,"family":fam,"flagged_lines":fl,"mean_best_cer":round(float(np.mean([r["pick"]["cer"] for r in rep])),3),"lines":rep},open(f"out/{cid}/report.json","w"),ensure_ascii=False,indent=1)
print("done; flagged lines:",fl)

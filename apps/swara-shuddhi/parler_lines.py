"""Makes one audio file per subtitle line with AI4Bharat Indic Parler-TTS (Apache 2.0).
Usage: python parler_lines.py <chant.json> <from_line> <to_line> <voice>
One fixed voice description and a fixed seed per line keep the voice the same across the whole chant.
Writes out/<id>/NNN.wav and out/<id>/manifest.json (line number, text, seconds). Needs HF_TOKEN."""
import os,sys,re,json,time,torch,numpy as np,soundfile as sf
from transformers import AutoTokenizer
from parler_tts import ParlerTTSForConditionalGeneration
path,a,b,voice=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]),sys.argv[4]
D={
 "hi-male":"Rohit speaks in a deep, calm, warm voice, slowly and clearly, like a teacher reciting a prayer. Very clear audio, no background noise.",
 "hi-female":"Divya speaks in a soft, calm, warm voice, slowly and clearly, like a teacher reciting a prayer. Very clear audio, no background noise.",
 "sa-male":"Aryan speaks in a deep, calm voice, slowly and clearly, with long pauses, reciting a Sanskrit prayer. Very clear audio, no background noise.",
 "sweet-female":"Divya speaks in a sweet, warm, gentle voice with a soft smile, at a slow devotional pace, melodious and expressive, not robotic. Very clear audio, very close recording, no background noise.",
 "warm-female":"Anjali speaks in a calm, warm, motherly voice at a slow devotional pace, soft and expressive with natural pauses. Very clear audio, very close recording, no background noise.",
 "gentle-male":"Aryan speaks in a gentle, warm, soothing voice at a slow devotional pace, soft and expressive with natural pauses, not robotic. Very clear audio, very close recording, no background noise.",
 "sa-female":"Anjali speaks in a soft, calm voice, slowly and clearly, with long pauses, reciting a Sanskrit prayer. Very clear audio, no background noise.",
}
VOICES=["sweet-female","warm-female","gentle-male"] if voice=="all" else [voice]
chant=json.load(open(path));cid=chant["id"]
def clean(t):
    t=t.replace("\n"," ")
    t=re.sub(r"[॥|]+\s*[०-९0-9]*\s*[॥|]*","।",t)   # verse numbers and double dandas become one pause
    t=re.sub(r"\s+"," ",t).strip()
    return t
M="ai4bharat/indic-parler-tts";tok=os.environ.get("HF_TOKEN")
model=ParlerTTSForConditionalGeneration.from_pretrained(M,token=tok).to("cpu").eval()
tk=AutoTokenizer.from_pretrained(M,token=tok);dk=AutoTokenizer.from_pretrained(model.config.text_encoder._name_or_path)
sr=model.config.sampling_rate
for voice in VOICES:
 dids=dk(D[voice],return_tensors="pt").input_ids
 out=f"out/{voice}/{cid}";os.makedirs(out,exist_ok=True);man=[]
 for n,l in enumerate(chant["lines"],1):
  if n<a or n>b:continue
  txt=clean(l["dev"]);t0=time.time()
  try:
   torch.manual_seed(1000+n)
   with torch.no_grad():
    g=model.generate(input_ids=dids,prompt_input_ids=tk(txt,return_tensors="pt").input_ids)
   w=g.cpu().numpy().squeeze().astype("float32")
   k=np.where(np.abs(w)>0.01)[0]
   if len(k):w=w[max(0,k[0]-int(.15*sr)):k[-1]+int(.25*sr)]
   sf.write(f"{out}/{n:03d}.wav",w,sr);man.append({"line":n,"text":txt,"seconds":round(len(w)/sr,2)})
   print(voice,n,"ok",round(len(w)/sr,1),"s in",int(time.time()-t0),"s",flush=True)
  except Exception as e:
   print(voice,n,"FAILED",e,flush=True);man.append({"line":n,"text":txt,"failed":str(e)})
 json.dump({"id":cid,"voice":voice,"model":M,"sample_rate":sr,"lines":man},open(f"{out}/manifest.json","w"),ensure_ascii=False,indent=1)

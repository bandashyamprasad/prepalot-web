"""Makes short Gayatri samples with AI4Bharat Indic Parler-TTS (Apache 2.0) in a male and a female voice,
so a person can listen before we decide anything. Needs HF_TOKEN (read) because the model asks you to accept its terms."""
import os,sys,time,torch,soundfile as sf
from transformers import AutoTokenizer
from parler_tts import ParlerTTSForConditionalGeneration
M="ai4bharat/indic-parler-tts";tok=os.environ.get("HF_TOKEN")
t0=time.time();model=ParlerTTSForConditionalGeneration.from_pretrained(M,token=tok).to("cpu").eval()
tk=AutoTokenizer.from_pretrained(M,token=tok);dk=AutoTokenizer.from_pretrained(model.config.text_encoder._name_or_path)
print("loaded in",int(time.time()-t0),"s",flush=True)
TXT="ॐ भूर्भुवः स्वः। तत्सवितुर्वरेण्यं भर्गो देवस्य धीमहि। धियो यो नः प्रचोदयात्।"
D={
 "hi-male":"Rohit speaks in a deep, calm, warm voice, slowly and clearly, like a teacher reciting a prayer. Very clear audio, no background noise.",
 "hi-female":"Divya speaks in a soft, calm, warm voice, slowly and clearly, like a teacher reciting a prayer. Very clear audio, no background noise.",
 "sa-male":"Aryan speaks in a deep, calm voice, slowly and clearly, with long pauses, reciting a Sanskrit prayer. Very clear audio, no background noise.",
 "sa-female":"Anjali speaks in a soft, calm voice, slowly and clearly, with long pauses, reciting a Sanskrit prayer. Very clear audio, no background noise.",
}
os.makedirs("out",exist_ok=True)
for k,d in D.items():
    t=time.time()
    try:
        with torch.no_grad():
            g=model.generate(input_ids=dk(d,return_tensors="pt").input_ids,prompt_input_ids=tk(TXT,return_tensors="pt").input_ids)
        a=g.cpu().numpy().squeeze();sf.write(f"out/sample-{k}.wav",a,model.config.sampling_rate);print(k,"ok",round(len(a)/model.config.sampling_rate,1),"s audio in",int(time.time()-t),"s",flush=True)
    except Exception as e:print(k,"FAILED",e,flush=True)

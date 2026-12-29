# Searches Wikisource for popular songs Swara Shuddhi does not have yet. usage: python3 wsfind.py <out.json.gz>
import json,sys,time,gzip,urllib.parse,urllib.request
Q={'mr':['सुखकर्ता दुखहर्ता','दुर्गे दुर्घट भारी','येई हो विठ्ठले माझे','आरती साईबाबा सौख्यदातारा','युगें अठ्ठावीस विटेवरी'],
'hi':['आरती कुंजबिहारी की','श्री रामचन्द्र कृपालु भज मन','रघुपति राघव राजाराम','ठुमक चलत रामचन्द्र','वैष्णव जन तो तेने कहिये'],
'sa':['संकटनाशन गणेश स्तोत्रम् प्रणम्य शिरसा देवं','या कुन्देन्दुतुषारहारधवला सरस्वती','नारायणकवचम्','श्रीरामचन्द्र कृपालु'],
'te':['వాతాపి గణపతిం భజే','నగుమోము గనలేని','బంటురీతి కొలువియ్యవయ్య','బ్రోచేవారెవరురా','సామజవరగమన','బ్రహ్మమొక్కటే పరబ్రహ్మమొక్కటే','పిబరే రామరసం','మానస సంచర రే','ఎందరో మహానుభావులు'],
'kn':['ಕೃಷ್ಣಾ ನೀ ಬೇಗನೆ ಬಾರೋ','ಭಾಗ್ಯದ ಲಕ್ಷ್ಮೀ ಬಾರಮ್ಮ','ಲಂಬೋದರ ಲಕುಮಿಕರ'],
'ta':['அபிராமி அந்தாதி','சுப்ரமணிய புஜங்கம்','வாதாபி கணபதிம்'],
'gu':['વૈષ્ણવ જન તો તેને કહીએ']}
def api(lang,p):
    for a in range(5):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(f'https://{lang}.wikisource.org/w/api.php?'+urllib.parse.urlencode(p),headers={'User-Agent':'SwaraShuddhiTextCheck/1.0 (https://swarashuddhi.pinakl.in)'}),timeout=60))
        except Exception as ex: print(lang,ex);time.sleep(15*(a+1))
    return {}
out={}
for lang,qs in Q.items():
    for q in qs:
        d=api(lang,{'action':'query','format':'json','formatversion':'2','generator':'search','gsrsearch':q,'gsrlimit':'6','gsrnamespace':'0','prop':'revisions','rvprop':'content','rvslots':'main'})
        ps=sorted(d.get('query',{}).get('pages',[]),key=lambda p:p.get('index',0))
        out[lang+'|'+q]=[(p['title'],p['revisions'][0]['slots']['main']['content'][:30000]) for p in ps if p.get('revisions')]
        print(lang,q,[t for t,_ in out[lang+'|'+q]]);time.sleep(1.5)
gzip.open(sys.argv[1],'wt',encoding='utf-8').write(json.dumps(out,ensure_ascii=False))

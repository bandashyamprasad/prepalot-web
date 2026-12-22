"""Cross-checks every Swara Shuddhi chant text against two independent sources and writes a report.
Usage: python textcheck.py <path to mantra-helper/site/data> <out dir>
Sources: vignanam.org (Sanskrit pages) and sanskritdocuments.org. Only verse text is read, to compare with ours;
nothing from those sites is copied into the app by this script. Matching ignores spaces, verse numbers,
accent marks and the two ways of writing a nasal, so only real letter differences are reported."""
import sys,os,re,json,time,html,unicodedata,difflib,urllib.request
data,out=sys.argv[1],sys.argv[2];os.makedirs(out,exist_ok=True)
UA={"User-Agent":"Mozilla/5.0 (compatible; text-compare/1.0)"}
ERR={}
def get(u,tries=4):
    for i in range(tries):
        try:
            b=urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=40).read()
            for enc in("utf-8","utf-16","latin-1"):
                try:return b.decode(enc)
                except Exception:pass
        except Exception as ex:
            k=str(getattr(ex,"code",type(ex).__name__));ERR[k]=ERR.get(k,0)+1;time.sleep(4+6*i)
    return ""
def text_of(h):
    h=re.sub(r"(?is)<(script|style|head|nav|footer)[^>]*>.*?</\1>"," ",h);h=re.sub(r"(?s)<[^>]+>"," ",h);return html.unescape(h)
NAS={"ङ":"ं","ञ":"ं","ण":"ं","न":"ं","म":"ं"}
def norm(t):
    t=unicodedata.normalize("NFC",t)
    t=re.sub(r"[\u0951-\u0954\u1cd0-\u1cff\ua8e0-\ua8ff\u200c\u200d]","",t)      # accents, joiners
    t=re.sub(r"[^\u0901-\u0939\u093c-\u094d\u0950\u0958-\u0963]","",t)            # letters and signs only
    t=t.replace("\u0901","ं")
    t=re.sub(r"([ङञणनम])\u094d(?=[क-ह])",lambda m:"ं",t)                           # nasal + consonant = anusvara
    t=re.sub(r"ं$","म्",t)
    return t
def grams(s,n=7):return {s[i:i+n] for i in range(0,max(1,len(s)-n+1))}
# ---------- our chants
idx=json.load(open(f"{data}/index.json"));ours={}
for m in idx:
    d=json.load(open(f"{data}/{m['id']}.json"));ours[m["id"]]={"title":d.get("title",""),"lines":[l["dev"] for l in d["lines"]]}
# ---------- source 1: vignanam (all Sanskrit pages, matched by content)
src={"vignanam":{},"sanskritdocuments":{}}
h=get("https://vignanam.org/samskritam.htm");links=sorted(set(re.findall(r'href="(?:https://vignanam\.org)?/?(samskritam/[^"#]+\.html)"',h)))
print("vignanam pages",len(links),flush=True)
# The site stops answering after about 140 pages in a row, so read only the likely pages for each chant
# (by name), the recorded chants first, plus the pages that hold the short daily verses.
def key(s):
    s=s.lower();s=re.sub(r"(stotram?|stotra|shrii|shri|sri|sree|\.html|-|_|\s)","",s)
    for x,y in(("aa","a"),("ii","i"),("uu","u"),("sh","s"),("ee","i"),("oo","u"),("th","t"),("w","v"),("ch","c"),("x","ks"),("hru","hri"),("ru","ri")):s=s.replace(x,y)
    return s
lk=[(l,key(os.path.basename(l))) for l in links]
FIRST=["narayana-suktam","purusha-suktam","ganapati-atharvashirsha","ramaraksha-stotram","lalita-sahasranama","vishnu-sahasranama","subramanya-ashtakam","ganesha-pancharatnam","hanuman-chalisa","aditya-hridayam","venkateshwara-suprabhatam"]
order=FIRST+[c for c in ours if c not in FIRST];want=[l for l in links if re.search(r"nitya|shanti-mantra|sandhya|daily",l)][:6]
for rank in range(2):
    for cid in order:
        k1,k2=key(cid),key(ours[cid]["title"])
        sc=sorted(((max(difflib.SequenceMatcher(None,k1,k).ratio(),difflib.SequenceMatcher(None,k2,k).ratio()),l) for l,k in lk),reverse=True)
        if len(sc)>rank and sc[rank][0]>=0.6 and sc[rank][1] not in want:want.append(sc[rank][1])
want=want[:132];print("vignanam pages to read",len(want),flush=True)
for i,l in enumerate(want):
    t=norm(text_of(get("https://vignanam.org/"+l)))
    if len(t)>40:src["vignanam"]["https://vignanam.org/"+l]=t
    time.sleep(1.5)
print("vignanam pages with text",len(src["vignanam"]),"errors",ERR,flush=True)
# ---------- source 2: sanskritdocuments (category lists, candidates by title, confirmed by content)
cats=["doc_ganesha","doc_shiva","doc_vishnu","doc_devii","doc_veda","doc_hanumaana","doc_raama","doc_subrahmanya","doc_deities_misc","doc_z_misc_shankara","doc_upanishhat","doc_krishna","doc_z_misc_major_works","doc_giitaa"]
cand=[]
for c in cats:
    h=get(f"https://sanskritdocuments.org/{c}/")
    print(" index",c,len(h),"errors",ERR,re.sub(r"\s+"," ",h[:160]),flush=True)
    for href,name in re.findall(r'href="([^"]+\.html)"[^>]*>([^<]{2,80})<',h):
        if href.startswith("http"):u=href
        elif href.startswith("/"):u="https://sanskritdocuments.org"+href
        else:u=f"https://sanskritdocuments.org/{c}/{href}"
        cand.append((u,name.strip()))
    for href in re.findall(r'href="([^"]+\.html)"',h):
        u=href if href.startswith("http") else ("https://sanskritdocuments.org"+href if href.startswith("/") else f"https://sanskritdocuments.org/{c}/{href}")
        cand.append((u,os.path.basename(href)))
    time.sleep(0.3)
cand=list({u:(u,n) for u,n in cand if "/doc_" in u}.values());print("sanskritdocuments candidates",len(cand),flush=True)
ck=[(u,key(n),key(os.path.basename(u))) for u,n in cand];fetched={}
for cid,o in ours.items():
    k1,k2=key(cid),key(o["title"]);sc=[]
    for u,a,b in ck:
        r=max(difflib.SequenceMatcher(None,k1,a).ratio(),difflib.SequenceMatcher(None,k2,a).ratio(),difflib.SequenceMatcher(None,k1,b).ratio(),difflib.SequenceMatcher(None,k2,b).ratio())
        sc.append((r,u))
    for r,u in sorted(set(sc),reverse=True)[:6]:
        if r<0.55:break
        if u not in fetched:
            fetched[u]=norm(text_of(get(u)));time.sleep(0.25)
        if len(fetched[u])>40:src["sanskritdocuments"][u]=fetched[u]
print("sanskritdocuments pages read",len(src["sanskritdocuments"]),flush=True)
# ---------- compare
G={s:{u:grams(t) for u,t in pages.items()} for s,pages in src.items()}
def best_page(sn,full):
    g=grams(full);b=(0,None)
    for u,pg in G[sn].items():
        if not pg:continue
        r=len(g&pg)/max(1,len(g))
        if r>b[0]:b=(r,u)
    return b
def cmp_line(s,t):
    if s in t:return {"same":True}
    # find where the line sits in the source through shared 6-letter pieces, then diff a window
    pos=[t.find(s[i:i+6]) - i for i in range(0,max(1,len(s)-6),3)];pos=[p for p in pos if p>=-len(s)]
    if not pos:return {"found":False}
    pos.sort();p=max(0,pos[len(pos)//2]-6);w=t[p:p+len(s)+12]
    sm=difflib.SequenceMatcher(None,s,w,autojunk=False);r=sm.ratio()
    if r<0.6:return {"found":False}
    ops=[(s[a:b] or "∅",w[c:d] or "∅") for tag,a,b,c,d in sm.get_opcodes() if tag!="equal" and not (a==0 and tag=="insert") and not (b==len(s) and tag=="insert")]
    return {"same":not ops,"ratio":round(r,3),"diff":ops[:6]} if ops else {"same":True}
rep={}
for cid,o in ours.items():
    ls=[norm(x) for x in o["lines"]];full="".join(ls);row={"lines":len(ls),"sources":{}}
    per=[{} for _ in ls]
    for sn in src:
        cov,u=best_page(sn,full)
        if not u or cov<0.25:row["sources"][sn]={"page":None,"cover":round(cov,2)};continue
        t=src[sn][u];res=[cmp_line(s,t) if len(s)>5 else {"same":True} for s in ls]
        row["sources"][sn]={"page":u,"cover":round(cov,2),"same":sum(1 for r in res if r.get("same")),"differ":sum(1 for r in res if r.get("diff")),"not_found":sum(1 for r in res if r.get("found") is False)}
        for i,r in enumerate(res):per[i][sn]=r
    flagged=[]
    for i,p in enumerate(per):
        d={sn:r for sn,r in p.items() if not r.get("same")}
        if not d:continue
        agree=len(d)==2 and all(r.get("diff") for r in d.values()) and d["vignanam"]["diff"]==d["sanskritdocuments"]["diff"]
        flagged.append({"line":i+1,"ours":o["lines"][i][:160],"both_sources_agree_on_change":agree,"sources":d,"clean_in":[sn for sn,r in p.items() if r.get("same")]})
    row["flagged"]=flagged;rep[cid]=row
    print(cid,json.dumps(row["sources"],ensure_ascii=False),"flagged",len(flagged),flush=True)
json.dump(rep,open(f"{out}/textcheck.json","w"),ensure_ascii=False,indent=1)
tot=sum(r["lines"] for r in rep.values());fl=sum(len(r["flagged"]) for r in rep.values());two=sum(1 for r in rep.values() if all(v.get("page") for v in r["sources"].values()));one=sum(1 for r in rep.values() if sum(1 for v in r["sources"].values() if v.get("page"))==1)
print("SUMMARY",json.dumps({"chants":len(rep),"lines":tot,"flagged_lines":fl,"chants_with_two_sources":two,"chants_with_one_source":one}),flush=True)

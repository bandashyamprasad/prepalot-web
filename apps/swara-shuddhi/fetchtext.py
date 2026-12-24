"""One-time job: fetches the visible text of given public devotional pages for Swara Shuddhi. Usage: fetchtext.py <out dir>, addresses in $URLS."""
import os,re,sys,html,time,urllib.request
out=sys.argv[1];os.makedirs(out,exist_ok=True)
UA={"User-Agent":"Mozilla/5.0 (compatible; text-compare/1.0)"}
def get(u):
    b=urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=40).read().decode("utf-8","replace");time.sleep(2);return b
def visible(b):
    b=re.sub(r"(?is)<(script|style|head|nav|footer)[^>]*>.*?</\1>"," ",b);b=re.sub(r"(?i)<(br|/p|/div|/li|/tr|/h\d)[^>]*>","\n",b)
    b=html.unescape(re.sub(r"(?s)<[^>]+>","",b));return re.sub(r"\n\s*\n+","\n",re.sub(r"[ \t]+"," ",b))
def keep(name,u,b):
    open(f"{out}/{name}.txt","w",encoding="utf-8").write(u+"\n"+visible(b));print("ok",name,u)
# A "+" before an address also reads the Devanagari copy of every vignanam page it links to (at most 150 in all).
slugs=[]
for u in os.environ["URLS"].split():
    try:
        b=get(u.lstrip("+"))
        keep(re.sub(r"\W+","-",u.split("//")[1]),u.lstrip("+"),b)
        if u.startswith("+"):
            slugs+=[x for x in re.findall(r'href="(?:https://vignanam\.org)?/?telugu/([a-z0-9-]+)\.html"',b) if x not in slugs]
    except Exception as e:print("FAIL",e,u)
for x in slugs[:150]:
    u=f"https://vignanam.org/devanagari/{x}.html"
    try:keep("dev-"+x,u,get(u))
    except Exception as e:print("FAIL",e,u)

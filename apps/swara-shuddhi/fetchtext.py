"""One-time job: fetches the visible text of given public devotional pages for Swara Shuddhi. Usage: fetchtext.py <out dir>, addresses in $URLS."""
import os,re,sys,html,time,urllib.request
out=sys.argv[1];os.makedirs(out,exist_ok=True)
UA={"User-Agent":"Mozilla/5.0 (compatible; text-compare/1.0)"}
for n,u in enumerate(os.environ["URLS"].split()):
    try:
        b=urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=40).read().decode("utf-8","replace")
        b=re.sub(r"(?is)<(script|style|head|nav|footer)[^>]*>.*?</\1>"," ",b);b=re.sub(r"(?i)<(br|/p|/div|/li|/tr|/h\d)[^>]*>","\n",b)
        b=html.unescape(re.sub(r"(?s)<[^>]+>","",b));b=re.sub(r"\n\s*\n+","\n",re.sub(r"[ \t]+"," ",b))
        open(f"{out}/{n:02d}.txt","w",encoding="utf-8").write(u+"\n"+b);print("ok",n,len(b),u)
    except Exception as e:print("FAIL",n,e,u)
    time.sleep(3)

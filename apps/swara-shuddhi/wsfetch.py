# Fetches the current Wikisource wikitext of every Swara Shuddhi song page. usage: python3 wsfetch.py <app/site/data> <out.json.gz>
import json,sys,re,time,gzip,urllib.parse,urllib.request,collections
D,OUT=sys.argv[1],sys.argv[2]
want=collections.defaultdict(set)
for e in json.load(open(D+'/songs.json',encoding='utf-8')):
    u=json.load(open(D+'/songs/%s.json'%e['id'],encoding='utf-8')).get('source_url','')
    m=re.match(r'https://(\w+)\.wikisource\.org/wiki/(.*)',u)
    if m: want[m[1]].add(urllib.parse.unquote(m[2]).replace('_',' '))
out={}
for lang,titles in want.items():
    titles=sorted(titles);got=out.setdefault(lang,{})
    for i in range(0,len(titles),40):
        q={'action':'query','format':'json','formatversion':'2','prop':'revisions','rvprop':'content','rvslots':'main','redirects':'1','titles':'|'.join(titles[i:i+40])}
        cont={}
        while True:
            for attempt in range(6):
                try:
                    r=urllib.request.urlopen(urllib.request.Request(f'https://{lang}.wikisource.org/w/api.php',urllib.parse.urlencode({**q,**cont}).encode(),{'User-Agent':'SwaraShuddhiTextCheck/1.0 (https://swarashuddhi.pinakl.in)'}),timeout=60);d=json.load(r);break
                except Exception as ex:
                    print(lang,i,ex);time.sleep(15*(attempt+1));d={}
            query=d.get('query',{})
            back={x['to']:x['from'] for x in query.get('normalized',[])+query.get('redirects',[])}
            for p in query.get('pages',[]):
                if p.get('revisions'):
                    t=p['title'];w=p['revisions'][0]['slots']['main']['content'];got[t]=w
                    while t in back: t=back.pop(t);got[t]=w
            cont=d.get('continue')
            if not cont: break
        time.sleep(1.2)
    print(lang,len(titles),'asked',len(got),'got')
gzip.open(OUT,'wt',encoding='utf-8').write(json.dumps(out,ensure_ascii=False))

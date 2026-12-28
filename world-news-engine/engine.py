import json, os, re, hashlib, time, urllib.parse, urllib.request, urllib.error, xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from datetime import datetime, timezone

API_KEY=os.environ.get("NEWS_GEMINI_API_KEY","")
DATA_FILE="world-news/articles.json"
MODEL=os.environ.get("GEMINI_MODEL","gemini-3.5-flash-lite")
UA="DARKSTAR-WorldwideNews/1.0"
REGIONS=[("World","en-US","US","US:en"),("UK","en-GB","GB","GB:en"),("India","en-IN","IN","IN:en"),("Pakistan","en-PK","PK","PK:en")]
TOPICS={
 "World":"(world news OR international relations OR global affairs OR diplomacy)",
 "Politics":"(election OR parliament OR government OR policy OR legislation OR diplomacy)",
 "Business":"(global business OR companies OR industry OR trade OR economy OR jobs)",
 "Science":"(science OR space OR research OR discovery OR physics OR biology)",
 "Climate":"(climate OR environment OR energy OR conservation OR extreme weather)",
 "Health":"(public health OR medical research OR disease OR healthcare OR health policy)"
}
TRUSTED=("reuters","associated press","ap news","bbc","the guardian","al jazeera","dw","france 24","financial times","bloomberg","npr","pbs","nature","science.org","who.int","un.org","un news","national geographic")

def get(url):
    last=None
    for attempt in range(3):
        try:
            req=urllib.request.Request(url,headers={"User-Agent":UA})
            with urllib.request.urlopen(req,timeout=25) as r: return r.read()
        except urllib.error.HTTPError as e:
            last=e
            if e.code not in (408,429,500,502,503,504) or attempt==2: raise
            time.sleep(2*(attempt+1))
        except (urllib.error.URLError,TimeoutError) as e:
            last=e
            if attempt==2: raise
            time.sleep(2*(attempt+1))
    raise last

def parse_feed(url,category,region):
    root=ET.fromstring(get(url)); out=[]
    for node in root.findall(".//item"):
        title=(node.findtext("title") or "").strip()
        link=(node.findtext("link") or "").strip()
        pub=(node.findtext("pubDate") or "").strip()
        source=node.find("source")
        publisher=(source.text or "").strip() if source is not None else urllib.parse.urlparse(link).netloc
        if not title or not link: continue
        try:
            dt=parsedate_to_datetime(pub)
            if dt.tzinfo is None: dt=dt.replace(tzinfo=timezone.utc)
            age=(datetime.now(timezone.utc)-dt.astimezone(timezone.utc)).total_seconds()/3600
            if age < -2 or age > 48: continue
        except Exception: continue
        out.append({"category":category,"region":region,"title":title,"url":link,"published":pub,"source":publisher})
    return out

def collect():
    items=[]
    for category,terms in TOPICS.items():
        for region,hl,gl,ceid in REGIONS:
            url="https://news.google.com/rss/search?q="+urllib.parse.quote(terms+" when:2d")+f"&hl={hl}&gl={gl}&ceid={ceid}"
            try:
                got=parse_feed(url,category,region); print("Google News",category,region,"items:",len(got)); items.extend(got)
            except Exception as e:
                print("Google News unavailable",category,region,str(e)[:180])
                backup="https://www.bing.com/news/search?q="+urllib.parse.quote(terms)+"&format=rss&setlang=en-us"
                try:
                    got=parse_feed(backup,category,region); print("Bing backup",category,region,"items:",len(got)); items.extend(got)
                except Exception as be: print("RSS backup unavailable",category,region,str(be)[:180])
    unique=[]; seen=set()
    for x in items:
        key=re.sub(r"[^a-z0-9]+","",x["title"].lower())
        if key and key not in seen: seen.add(key); unique.append(x)
    return unique

def score(x):
    points=0
    try:
        dt=parsedate_to_datetime(x["published"])
        if dt.tzinfo is None: dt=dt.replace(tzinfo=timezone.utc)
        age=max(0,(datetime.now(timezone.utc)-dt.astimezone(timezone.utc)).total_seconds()/3600)
        points+=max(0,60-age)
    except Exception: pass
    if any(s in x.get("source","").lower() for s in TRUSTED): points+=25
    if x.get("region")=="World": points+=4
    return points

def load():
    try:
        with open(DATA_FILE,encoding="utf-8") as f:
            v=json.load(f); return v if isinstance(v,list) else []
    except Exception: return []

def generate(candidate,context):
    prompt="""You are the international desk of DARKSTAR Worldwide News.
Write an original, careful English news report based ONLY on supplied headlines, publisher names, dates and source URLs.
Never invent facts, quotes, figures, motives, locations or details. Attribute every factual claim. If evidence is thin or conflicting, say so. Distinguish reported facts from analysis. Avoid sensationalism, propaganda, partisan framing and unsupported allegations. Do not provide medical, legal or financial advice.
Return ONLY valid JSON with keys title, summary, body, tags.
Body: Markdown with sections What happened, Why it matters, Global context, What to watch, and Sources. Link supplied source URLs. Aim for 400-500 words.
SELECTED STORY: """+json.dumps(candidate,ensure_ascii=False)+"""
OTHER CURRENT HEADLINES: """+json.dumps(context,ensure_ascii=False)
    models=[]
    for n in [MODEL]+os.environ.get("GEMINI_FALLBACK_MODELS","gemini-3.5-flash-lite").split(","):
        n=n.strip()
        if n and n not in models: models.append(n)
    last=None
    for model in models:
        url=f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={urllib.parse.quote(API_KEY)}"
        payload={"contents":[{"parts":[{"text":prompt}]}],"generationConfig":{"temperature":0.2,"responseMimeType":"application/json"}}
        for attempt in range(4):
            req=urllib.request.Request(url,data=json.dumps(payload).encode(),headers={"Content-Type":"application/json","User-Agent":UA},method="POST")
            try:
                with urllib.request.urlopen(req,timeout=100) as r: data=json.loads(r.read())
                article=json.loads(data["candidates"][0]["content"]["parts"][0]["text"])
                if article.get("title") and article.get("body"): return article
                raise ValueError("Incomplete article JSON")
            except urllib.error.HTTPError as e:
                last=f"Gemini HTTP {e.code}: {e.read().decode('utf-8','replace')[:500]}"
                if e.code not in (408,429,500,502,503,504): raise SystemExit(last)
                if attempt<3: time.sleep(5*(attempt+1)); continue
                break
            except (urllib.error.URLError,TimeoutError) as e:
                last=str(e)
                if attempt<3: time.sleep(5*(attempt+1)); continue
                break
            except (KeyError,IndexError,TypeError,json.JSONDecodeError,ValueError) as e:
                raise SystemExit("Invalid Gemini response: "+str(e))
    raise SystemExit("All Gemini models failed: "+str(last))

def slugify(s):
    return re.sub(r"[^a-z0-9]+","-",s.lower()).strip("-")[:80] or hashlib.sha256(s.encode()).hexdigest()[:12]

def main():
    if not API_KEY: raise SystemExit("Missing NEWS_GEMINI_API_KEY GitHub Actions secret.")
    candidates=collect()
    if not candidates: raise SystemExit("No fresh worldwide news candidates.")
    old=load(); old_urls={a.get("source_url") for a in old}
    try:
        with open("news/articles.json",encoding="utf-8") as f:
            for a in json.load(f):
                if a.get("source_url"): old_urls.add(a["source_url"])
    except Exception: pass
    candidates=[x for x in candidates if x["url"] not in old_urls]
    if not candidates: raise SystemExit("No fresh non-duplicate worldwide story.")
    ranked=sorted(candidates,key=score,reverse=True)
    recent={}
    for a in old[:10]: recent[a.get("category","")]=recent.get(a.get("category",""),0)+1
    ranked.sort(key=lambda x:score(x)-recent.get(x["category"],0)*8,reverse=True)
    selected=ranked[0]; now=datetime.now(timezone.utc)
    article=generate(selected,ranked[:10])
    record={"id":hashlib.sha256(selected["url"].encode()).hexdigest()[:16],"slug":slugify(article["title"]),"category":selected["category"],"region":selected["region"],"title":article["title"],"summary":article.get("summary",""),"body":article["body"],"tags":article.get("tags",[]),"source":selected["source"],"source_url":selected["url"],"source_published_at":selected["published"],"published_at":now.isoformat(),"editorial_note":"AI-assisted reporting based on linked source material. Verify original reporting; developing stories may change."}
    if any(a.get("slug")==record["slug"] for a in old): record["slug"]+="-"+record["id"][:6]
    old.insert(0,record); os.makedirs("world-news",exist_ok=True); os.makedirs("world-news-engine",exist_ok=True)
    with open(DATA_FILE,"w",encoding="utf-8") as f: json.dump(old[:500],f,ensure_ascii=False,indent=2)
    with open("world-news-engine/daily-shortlist.json","w",encoding="utf-8") as f: json.dump({"updated_at":now.isoformat(),"candidates":ranked[:30],"selected":selected},f,ensure_ascii=False,indent=2)
    print("Published worldwide story:",record["title"],"|",record["category"],"|",record["region"])

if __name__=="__main__": main()

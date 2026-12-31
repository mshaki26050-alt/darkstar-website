import json, os, re, hashlib, time, urllib.parse, urllib.request, urllib.error, xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from datetime import datetime, timezone, timedelta
from html import escape

API_KEY = os.environ.get("NEWS_GEMINI_API_KEY", "")
DATA_FILE = "news/articles.json"
MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.8-flash")
FEEDS = []
for region, hl, gl, ceid in [("US","en-US","US","US:en"),("UK","en-GB","GB","GB:en"),("India","en-IN","IN","IN:en")]:
    FEEDS.append(("Trading", "https://news.google.com/rss/search?q="+urllib.parse.quote('(trading OR stock market OR forex OR cryptocurrency OR commodities) when:2d')+f"&hl={hl}&gl={gl}&ceid={ceid}"))
    FEEDS.append(("AI", "https://news.google.com/rss/search?q="+urllib.parse.quote('("artificial intelligence" OR AI OR machine learning OR generative AI) when:2d')+f"&hl={hl}&gl={gl}&ceid={ceid}"))

BACKUP_FEEDS = [
    ("Trading", "https://feeds.bbci.co.uk/news/business/rss.xml"),
    ("Trading", "https://www.cnbc.com/id/100003114/device/rss/rss.html"),
    ("Trading", "https://feeds.marketwatch.com/marketwatch/topstories/"),
    ("Trading", "https://www.coindesk.com/arc/outboundfeeds/rss/"),
    ("AI", "https://techcrunch.com/feed/"),
    ("AI", "https://www.theverge.com/rss/index.xml"),
]
# Syntax validation trigger: feed fallback configuration above.
UA = "DARKSTAR-NewsEngine/1.0 (news research; contact: site owner)"

def get(url):
    # Retry transient RSS throttling/network failures with bounded exponential backoff.
    last_error=None
    for attempt in range(3):
        try:
            req=urllib.request.Request(url, headers={"User-Agent":UA})
            with urllib.request.urlopen(req, timeout=25) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            last_error=e
            if e.code not in (408,429,500,502,503,504) or attempt==2:
                raise
            retry_after=e.headers.get("Retry-After","")
            try: delay=min(30,max(2,int(retry_after)))
            except (TypeError,ValueError): delay=2*(attempt+1)
            print(f"RSS HTTP {e.code}; retry {attempt+1}/2 in {delay}s")
            time.sleep(delay)
        except (urllib.error.URLError,TimeoutError) as e:
            last_error=e
            if attempt==2: raise
            delay=2*(attempt+1)
            print(f"RSS network error; retry {attempt+1}/2 in {delay}s: {e}")
            time.sleep(delay)
    raise last_error

def collect():
    items=[]
    def add_feed(category, url, label):
        try:
            root=ET.fromstring(get(url))
            nodes=root.findall(".//item")
            if not nodes:
                nodes=[node for node in root.iter() if node.tag.rsplit("}",1)[-1]=="entry"]
            added=0
            for node in nodes:
                def child_text(names):
                    for child in list(node):
                        if child.tag.rsplit("}",1)[-1] in names:
                            value=(child.text or "").strip()
                            if value: return value
                    return ""
                title=child_text({"title"})
                link=child_text({"link"})
                if not link:
                    for child in list(node):
                        if child.tag.rsplit("}",1)[-1]=="link":
                            link=child.attrib.get("href","").strip()
                            if link: break
                pub=child_text({"pubDate","published","updated","date"})
                source=node.find("source")
                publisher=(source.text or "").strip() if source is not None else urllib.parse.urlparse(link).netloc
                if title and link:
                    items.append({"category":category,"title":title,"url":link,"published":pub,"source":publisher or label})
                    added+=1
            print(label, category, "items:", added)
        except Exception as e:
            print(label, category, "feed unavailable:", str(e)[:240])

    for category,url in FEEDS:
        add_feed(category,url,"Google News")
    counts={cat:sum(1 for x in items if x["category"]==cat) for cat in ("Trading","AI")}
    tried={}
    for category,url in BACKUP_FEEDS:
        if counts.get(category,0)>=8 or tried.get(category,0)>=3:
            continue
        before=len(items)
        add_feed(category,url,urllib.parse.urlparse(url).netloc)
        counts[category]=counts.get(category,0)+(len(items)-before)
        tried[category]=tried.get(category,0)+1

    seen=set(); unique=[]
    for x in items:
        key=re.sub(r'[^a-z0-9]+','',x["title"].lower())
        if key and key not in seen:
            seen.add(key)
            unique.append(x)
    return unique

def rank_score(item):
    score=0
    try:
        published=parsedate_to_datetime(item.get("published",""))
        age=max(0,(datetime.now(timezone.utc)-published.astimezone(timezone.utc)).total_seconds()/3600)
        score += max(0,72-age)
    except Exception:
        pass
    publisher=item.get("source","").lower()
    trusted=("reuters","associated press","ap news","bbc","bloomberg","financial times","wall street journal","cnbc","marketwatch","techcrunch","mit technology review","the verge","nature","wired")
    if any(name in publisher for name in trusted): score += 18
    title=item.get("title","").lower()
    impact=("fed","rate","inflation","earnings","market","stocks","bitcoin","crypto","forex","chip","semiconductor","openai","google","microsoft","nvidia","regulation","breakthrough")
    score += sum(2 for word in impact if word in title)
    return score

def load():
    try:
        with open(DATA_FILE,encoding="utf-8") as f: return json.load(f)
    except Exception: return []

def make_article(candidate, daily_top):
    prompt = """You are the editorial desk of DARKSTAR, a global technology and markets publication.
Create a factual, original English news analysis article based ONLY on the supplied headlines, publishers, dates and URLs.
Do not invent facts, quotes, prices, statistics, causes or events. If evidence is thin, say so and keep the article brief.
Explain what happened, why it may matter, what to watch next, and clearly separate reported facts from analysis.
Do not give buy/sell/hold recommendations or personalized financial advice.
Return ONLY valid JSON with keys: title, summary, body, tags.
body must be Markdown with 4-6 useful sections and include a final "Sources" section with the supplied URLs as links.
Target 450-650 words. Cite links inline where relevant.
SELECTED STORY: """+json.dumps(candidate,ensure_ascii=False)+"""
OTHER CURRENT HEADLINES FOR CONTEXT: """+json.dumps(daily_top,ensure_ascii=False)

    # Primary model first; use a lightweight model if the primary is throttled/unavailable.
    fallback_models=os.environ.get("GEMINI_FALLBACK_MODELS","gemini-3.5-flash-lite").split(",")
    models=[]
    for name in [MODEL]+fallback_models:
        name=name.strip()
        if name and name not in models: models.append(name)

    last_error=None
    for model in models:
        url=f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={urllib.parse.quote(API_KEY)}"
        payload={"contents":[{"parts":[{"text":prompt}]}],"generationConfig":{"temperature":0.25,"responseMimeType":"application/json"}}
        for attempt in range(3):
            req=urllib.request.Request(url,data=json.dumps(payload).encode(),headers={"Content-Type":"application/json","User-Agent":UA},method="POST")
            try:
                with urllib.request.urlopen(req,timeout=120) as r:
                    data=json.loads(r.read())
                raw=data["candidates"][0]["content"]["parts"][0]["text"]
                article=json.loads(raw)
                print("Article generated with model:",model)
                return article
            except urllib.error.HTTPError as e:
                details=e.read().decode("utf-8","replace")
                last_error=f"Gemini HTTP {e.code} ({model}): {details[:1200]}"
                if e.code not in (408,429,500,502,503,504):
                    raise SystemExit(last_error) from e
                if attempt<2:
                    delay=3*(attempt+1)
                    print(f"{last_error}; retry {attempt+1}/2 in {delay}s")
                    time.sleep(delay)
                    continue
                print(f"Primary/fallback model unavailable: {model}; trying next configured model.")
                break
            except (urllib.error.URLError,TimeoutError) as e:
                last_error=f"Gemini network error ({model}): {e}"
                if attempt<2:
                    delay=3*(attempt+1)
                    print(f"{last_error}; retry {attempt+1}/2 in {delay}s")
                    time.sleep(delay)
                    continue
                break
            except (KeyError,IndexError,TypeError,json.JSONDecodeError) as e:
                raise SystemExit(f"Gemini returned an invalid or incomplete response ({model}): {e}") from e
    raise SystemExit("All configured Gemini models failed after retries. "+str(last_error))

def slugify(s):
    s=re.sub(r'[^a-z0-9]+','-',s.lower()).strip('-')
    return s[:75] or hashlib.sha1(s.encode()).hexdigest()[:10]

def main():
    if not API_KEY: raise SystemExit("Missing NEWS_GEMINI_API_KEY GitHub Actions secret.")
    candidates=collect()
    if not candidates:\n        print("No news candidates from any configured feed; preserving existing articles and exiting successfully.")\n        return
    # Rank by freshness, source reputation signals and headline relevance.
    trading=sorted((x for x in candidates if x["category"]=="Trading"),key=rank_score,reverse=True)[:5]
    ai=sorted((x for x in candidates if x["category"]=="AI"),key=rank_score,reverse=True)[:5]
    shortlist=trading+ai
    old=load()
    old_urls={a.get("source_url") for a in old}
    # Alternate categories and select the first fresh, not-yet-published candidate.
    run_number=len(old)
    preferred="Trading" if run_number%2==0 else "AI"
    ordered=sorted(shortlist,key=lambda x:(x["category"]!=preferred))
    selected=next((x for x in ordered if x["url"] not in old_urls),None)
    if not selected:
        print("No new, non-duplicate story in today's top-five shortlist. Skipping publish.")
        return
    article=make_article(selected,shortlist)
    if not article.get("title") or not article.get("body"): raise SystemExit("AI returned an incomplete article.")
    now=datetime.now(timezone.utc)
    slug=slugify(article["title"])
    article_record={"id":hashlib.sha1(selected["url"].encode()).hexdigest()[:12],"slug":slug,"category":selected["category"],"title":article["title"],"summary":article.get("summary",""),"body":article["body"],"tags":article.get("tags",[]),"source":selected["source"],"source_url":selected["url"],"published_at":now.isoformat(),"editorial_note":"AI-assisted article. Source links are provided; analysis is informational and not investment advice."}
    os.makedirs("news",exist_ok=True)
    os.makedirs("news-engine",exist_ok=True)
    old.insert(0,article_record)
    with open(DATA_FILE,"w",encoding="utf-8") as f: json.dump(old[:300],f,ensure_ascii=False,indent=2)
    with open("news-engine/daily-shortlist.json","w",encoding="utf-8") as f: json.dump({"updated_at":now.isoformat(),"top_trading":trading,"top_ai":ai},f,ensure_ascii=False,indent=2)
    print("Published:",article_record["title"])

if __name__=="__main__": main()

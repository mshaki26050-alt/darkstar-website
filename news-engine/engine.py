import json, os, re, hashlib, urllib.parse, urllib.request, xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from datetime import datetime, timezone, timedelta
from html import escape

API_KEY = os.environ.get("NEWS_GEMINI_API_KEY", "")
DATA_FILE = "news/articles.json"
MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.8-flash")
FEEDS = []
for region, hl, gl, ceid in [("US","en-US","US","US:en"),("UK","en-GB","GB","GB:en"),("India","en-IN","IN","IN:en")]:
    FEEDS.append(("Trading", "https://news.google.com/rss/search?q="+urllib.parse.quote('(trading OR stock market OR forex OR cryptocurrency OR commodities) when:2d')+f"&hl={hl}&gl={gl}&ceid={ceid}"))
    FEEDS.append(("AI", "https://news.google.com/rss/search?q="+urllib.parse.quote('(\"artificial intelligence\" OR AI OR machine learning OR generative AI) when:2d')+f"&hl={hl}&gl={gl}&ceid={ceid}"))
UA = "DARKSTAR-NewsEngine/1.0 (news research; contact: site owner)"

def get(url):
    req=urllib.request.Request(url, headers={"User-Agent":UA})
    with urllib.request.urlopen(req, timeout=25) as r: return r.read()

def collect():
    items=[]
    for category,url in FEEDS:
        try:
            root=ET.fromstring(get(url))
            for node in root.findall(".//item"):
                title=(node.findtext("title") or "").strip()
                link=(node.findtext("link") or "").strip()
                pub=(node.findtext("pubDate") or "").strip()
                source=node.find("source")
                publisher=(source.text or "").strip() if source is not None else urllib.parse.urlparse(link).netloc
                if title and link:
                    items.append({"category":category,"title":title,"url":link,"published":pub,"source":publisher})
        except Exception as e: print("Feed error",category,str(e))
    seen=set(); unique=[]
    for x in items:
        key=re.sub(r'[^a-z0-9]+','',x["title"].lower())
        if key and key not in seen: seen.add(key); unique.append(x)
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
    url=f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent?key={urllib.parse.quote(API_KEY)}"
    payload={"contents":[{"parts":[{"text":prompt}]}],"generationConfig":{"temperature":0.25,"responseMimeType":"application/json"}}
    req=urllib.request.Request(url,data=json.dumps(payload).encode(),headers={"Content-Type":"application/json","User-Agent":UA},method="POST")
    try:
        with urllib.request.urlopen(req,timeout=120) as r:
            data=json.loads(r.read())
    except urllib.error.HTTPError as e:
        details=e.read().decode("utf-8","replace")
        raise SystemExit(f"Gemini API HTTP {e.code} for model {MODEL}: {details[:2000]}") from e
    raw=data["candidates"][0]["content"]["parts"][0]["text"]
    article=json.loads(raw)
    return article

def slugify(s):
    s=re.sub(r'[^a-z0-9]+','-',s.lower()).strip('-')
    return s[:75] or hashlib.sha1(s.encode()).hexdigest()[:10]

def main():
    if not API_KEY: raise SystemExit("Missing NEWS_GEMINI_API_KEY GitHub Actions secret.")
    candidates=collect()
    if not candidates: raise SystemExit("No fresh news candidates were retrieved; nothing published.")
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

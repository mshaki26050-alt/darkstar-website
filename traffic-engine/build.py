import json, re
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode

BASE = "https://darkstar-website.pages.dev"
NEWS_URL = BASE + "/news/"

def load(path):
    try:
        value = json.loads(Path(path).read_text(encoding="utf-8"))
        return value if isinstance(value, list) else []
    except (OSError, json.JSONDecodeError):
        return []

def slug(value):
    return re.sub(r"[^a-z0-9]+", "-", str(value).lower()).strip("-")[:90]

def tracked(url, source, campaign="daily_traffic"):
    base, marker, fragment = url.partition("#")
    params = urlencode({"utm_source": source, "utm_medium": "social", "utm_campaign": campaign})
    return base + ("&" if "?" in base else "?") + params + (marker + fragment if marker else "")

def main():
    global_articles = load("news/articles.json")
    worldwide_articles = load("world-news/articles.json")
    merged, seen = [], set()
    for item in global_articles + worldwide_articles:
        title = str(item.get("title", "")).strip()
        summary = str(item.get("summary", "")).strip()
        if not title or not summary or title.lower() in seen:
            continue
        seen.add(title.lower())
        merged.append(item)
    merged.sort(key=lambda x: str(x.get("published_at", "")), reverse=True)

    posts = []
    for article in merged[:5]:
        title = str(article["title"]).strip()
        summary = str(article["summary"]).strip()
        slug_value = str(article.get("slug") or slug(title))
        url = tracked(NEWS_URL + "#" + slug_value, "darkstar_global_news")
        posts.append({
            "article_title": title,
            "category": article.get("category", "World"),
            "url": url,
            "source_url": article.get("source_url", ""),
            "facebook": f"{title}\\n\\n{summary}\\n\\nRead the source-linked report: {url}\\n\\n#WorldNews #AI #Technology",
            "linkedin": f"{title}\\n\\n{summary}\\n\\nRead the report and sources: {url}\\n\\n#Technology #GlobalNews #AI",
            "short_video_script": f"Hook: {title}.\\n\\nWhat the linked report says: {summary}\\n\\nRead the source-linked report at DARKSTAR: {url}",
            "disclosure": "AI-assisted editorial summary. Check original sources; developing reports may change."
        })

    business_url = tracked(BASE + "/#contact", "darkstar_us_business")
    business_copy = (
        "US small-business owners: does your website turn visitors into enquiries? "
        "Make your services, service area, trust proof and contact route clear on mobile. "
        "DARKSTAR builds websites and practical business automations. Request a review: " + business_url
    )
    pack = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "status": "campaign_assets_ready_distribution_requires_connected_accounts",
        "campaigns": {
            "global_news": {
                "audience": "Global readers interested in AI, technology, markets and verified world news",
                "destination": NEWS_URL,
                "article_posts": posts,
                "channels": ["Facebook", "LinkedIn", "YouTube Shorts", "TikTok"],
                "note": "Share selectively where permitted. No spam, fake engagement, automated comments or click incentives."
            },
            "us_business": {
                "audience": "US shops, hotels, schools and local service businesses",
                "destination": business_url,
                "daily_topic": "Turn website visits into qualified enquiries",
                "linkedin": business_copy + "\\n\\n#SmallBusiness #WebDesign #BusinessAutomation",
                "facebook": business_copy,
                "short_video_script": "Hook: Your website should generate enquiries, not just look good.\\n\\nShow three checks: clear service, trust proof and easy mobile contact.\\n\\nCTA: Request a DARKSTAR website review.",
                "channels": ["Facebook", "LinkedIn", "YouTube Shorts", "TikTok"],
                "note": "Educational content only. No scraped lead lists, unsolicited bulk DMs or misleading claims."
            }
        },
        "measurement": {
            "utm_campaign": "daily_traffic",
            "analytics": "Not connected; generated links are not visitor counts.",
            "distribution": "Content assets are generated. Automatic posting requires authenticated platform integrations and user approval.",
            "global_articles_used": len(global_articles),
            "worldwide_articles_used": len(worldwide_articles),
            "unique_articles_used": len(merged),
            "revenue": "Never estimated from content or clicks; use provider-verified reports only."
        }
    }
    Path("traffic").mkdir(exist_ok=True)
    Path("traffic/daily-pack.json").write_text(json.dumps(pack, ensure_ascii=False, indent=2) + "\\n", encoding="utf-8")
    print(f"Traffic pack generated: {len(posts)} news assets; US business campaign ready.")
    print("Distribution remains disabled until social integrations are connected.")

if __name__ == "__main__":
    main()

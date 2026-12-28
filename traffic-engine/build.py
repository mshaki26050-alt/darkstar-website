import json, os, hashlib
from datetime import datetime, timezone
from pathlib import Path

ROOT=Path(".")
NEWS=ROOT/"news/articles.json"
OUT=ROOT/"traffic"
OUT.mkdir(exist_ok=True)
now=datetime.now(timezone.utc)
stamp=now.isoformat()
articles=json.loads(NEWS.read_text(encoding="utf-8")) if NEWS.exists() else []
articles=articles if isinstance(articles,list) else []

def clean(value):
    return " ".join(str(value or "").split())

def tag_url(url, campaign, medium):
    # Keep UTM parameters before any #article fragment so analytics can read them.
    base, marker, fragment = url.partition("#")
    sep = "&" if "?" in base else "?"
    tagged = f"{base}{sep}utm_source=darkstar_{campaign}&utm_medium={medium}&utm_campaign=daily_traffic"
    return tagged + (marker + fragment if marker else "")

# Campaign A: global readers — distribute only verified article titles and source links.
global_posts=[]
for article in articles[:3]:
    title=clean(article.get("title"))
    slug=clean(article.get("slug"))
    if not title or not slug:
        continue
    url=tag_url(f"https://www.darkstar.us.mw/news/#{slug}","global_news","social")
    summary=clean(article.get("summary"))
    global_posts.append({
        "article_title":title,
        "category":clean(article.get("category")),
        "url":url,
        "source_url":clean(article.get("source_url")),
        "linkedin":f"{title}\n\n{summary}\n\nRead the source-linked analysis: {url}\n\n#AI #Technology #GlobalMarkets",
        "facebook":f"{title}\n\n{summary}\n\nRead more: {url}",
        "short_video_script":f"Hook: {title}.\nContext: {summary}\nRead the full source-linked analysis at DARKSTAR Global News.",
        "disclosure":"AI-assisted editorial content; verify the linked sources before sharing."
    })

# Campaign B: US business owners — useful, non-deceptive educational posts.
us_topics=[
("A website should answer three questions quickly","Can a visitor understand what you offer, where you serve, and how to contact you within a few seconds? Review your homepage on mobile, simplify the next step, and make contact details easy to find."),
("Make your local business website easier to use on mobile","Check tap targets, page speed, readable text, working phone links, and a clear quote or booking path. Small usability fixes can remove friction for potential customers."),
("Turn repetitive customer questions into a simple workflow","List the questions your team answers every week. A well-designed FAQ, enquiry form, or AI-assisted support workflow can help organize responses while keeping a human in control."),
("A practical website check for shops, hotels and schools","Review opening hours, services, location, photos, contact details, and current announcements. Keep important information accurate and consistent across your website and business profiles."),
("What to prepare before requesting a website redesign","Gather your logo, service list, service area, preferred contact method, current website, and examples of sites you like. A clear brief makes project planning more efficient."),
("Do not let website enquiries disappear","Make sure every enquiry has an owner, a response process, and a follow-up reminder. Even a simple shared inbox and lead tracker can improve consistency."),
("Website accessibility is part of good customer service","Use clear headings, descriptive links, readable contrast, keyboard-friendly navigation, and useful image descriptions. Test key pages on both phone and desktop.")
]
day=int(now.strftime("%j"))
topic_title,topic_body=us_topics[(day-1)%len(us_topics)]
us_url="https://www.darkstar.us.mw/?utm_source=darkstar_us_business&utm_medium=social&utm_campaign=daily_traffic#contact"
us_post=f"{topic_title}\n\n{topic_body}\n\nNeed help reviewing your website or business workflow? Talk to DARKSTAR: {us_url}\n\n#SmallBusiness #WebsiteDesign #BusinessAutomation"

payload={
 "generated_at":stamp,
 "status":"content_ready_not_auto_published",
 "campaigns":{
  "global_news":{
   "audience":"Global readers interested in AI, technology and trading",
   "destination":"https://www.darkstar.us.mw/news/",
   "article_posts":global_posts,
   "channels":["Facebook","LinkedIn","YouTube Shorts","TikTok"],
   "note":"Posts are prepared for review. No social account is auto-posted until an approved publishing integration is connected."
  },
  "us_business":{
   "audience":"US shops, hotels, schools and local businesses",
   "destination":us_url,
   "daily_topic":topic_title,
   "linkedin":us_post,
   "facebook":us_post,
   "short_video_script":f"Opening: {topic_title}.\n\n{topic_body}\n\nCall to action: Ask DARKSTAR for a website or workflow review.",
   "channels":["Facebook","LinkedIn","YouTube Shorts","TikTok"],
   "note":"Educational content only. No automated cold messages, scraped lead lists, or mass outreach."
  }
 },
 "measurement":{
  "utm_campaign":"daily_traffic",
  "analytics":"Not connected yet; visitor totals must come from a real analytics provider.",
  "next_step":"Connect privacy-conscious website analytics and approved social publishing accounts."
 }
}
(OUT/"daily-pack.json").write_text(json.dumps(payload,ensure_ascii=False,indent=2),encoding="utf-8")
print("Traffic pack built:",len(global_posts),"global article posts; 1 US business post.")

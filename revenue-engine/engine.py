import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(".")
OUT = ROOT / "revenue"
OUT.mkdir(exist_ok=True)

def load_json(path, default):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return default

config = load_json("revenue/config.json", {})
traffic = load_json("traffic/daily-pack.json", {})
news = load_json("news/articles.json", [])
world = load_json("world-news/articles.json", [])

ad = config.get("adsterra", {})
partner = config.get("partnerstack", {})
social = config.get("social_publishing", {})

report = {
    "generated_at": datetime.now(timezone.utc).isoformat(),
    "engine": "DARKSTAR Revenue Readiness Engine",
    "mode": "readiness_only",
    "financial_truth": "No earnings are inferred. Revenue remains unverified until official provider reports or payment records are imported.",
    "integrations": {
        "adsterra": {
            "account_status": ad.get("account_status", "unknown"),
            "tracking_status": "ad_unit_configured_pending_provider_analytics" if ad.get("ad_unit_code_configured") else "needs_ad_unit_code",
            "verified_revenue": None,
            "currency": "USD",
            "next_action": "Confirm the site is approved in Adsterra and connect/import official impression and earnings reports; never infer revenue from page views."
        },
        "partnerstack": {
            "account_status": partner.get("account_status", "unknown"),
            "tracking_status": "blocked_pending_approval",
            "verified_commission": None,
            "currency": "USD",
            "next_action": "Wait for approval; then connect an official reporting/export integration and add disclosed affiliate links."
        },
        "social_publishing": {
            "account_status": social.get("account_status", "unknown"),
            "auto_publish": False,
            "next_action": "Connect approved platform publishing integrations before enabling automatic posting."
        }
    },
    "traffic_inputs": {
        "daily_campaign_pack_available": bool(traffic),
        "global_news_articles": len(news) if isinstance(news, list) else 0,
        "worldwide_news_articles": len(world) if isinstance(world, list) else 0,
        "visitor_analytics_verified": False,
        "note": "Article and campaign counts are operational inputs, not visitor or earnings figures."
    },
    "revenue_streams": [
        {"name": "Display advertising", "status": "ad_unit_configured_pending_provider_verification" if ad.get("ad_unit_code_configured") else "setup_required", "verified_revenue": None, "currency": "USD"},
        {"name": "Affiliate commissions", "status": "pending_partner_approval", "verified_revenue": None, "currency": "USD"},
        {"name": "Invoice Chaser AI subscriptions", "status": "product_not_live", "verified_revenue": None, "currency": "USD"},
        {"name": "Web agency leads and projects", "status": "lead_tracking_not_connected", "verified_revenue": None, "currency": "USD"}
    ],
    "controls": {
        "fake_traffic_or_clicks": "prohibited",
        "automatic_social_publishing": False,
        "revenue_guarantee": False,
        "provider_reports_required": True
    }
}
(OUT / "status.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print("DARKSTAR Revenue Readiness Engine completed.")
print("News:", report["traffic_inputs"]["global_news_articles"], "global /", report["traffic_inputs"]["worldwide_news_articles"], "worldwide articles")
print("Adsterra:", report["integrations"]["adsterra"]["account_status"], "| PartnerStack:", report["integrations"]["partnerstack"]["account_status"])
print("Verified revenue: unavailable until official reports are connected.")

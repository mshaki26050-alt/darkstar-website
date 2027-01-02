import json
from datetime import datetime, timezone
from pathlib import Path

OUT = Path("revenue")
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
analytics = config.get("analytics", {})
site_approved = ad.get("account_site_approval") == "approved"
ad_units = ad.get("active_ad_units", [])
active_units = [unit for unit in ad_units if unit.get("status") == "active"]

if site_approved and active_units:
    ad_tracking = "site_approved_units_active_provider_earnings_not_imported"
    ad_next = "Adsterra website and ad units are approved/active. Import the official Adsterra statistics or connect a supported reporting export to verify impressions, clicks and earnings."
elif ad.get("ad_unit_code_configured"):
    ad_tracking = "ad_unit_configured_pending_site_or_provider_verification"
    ad_next = "Verify site approval and active ad units in Adsterra, then import official provider statistics."
else:
    ad_tracking = "needs_ad_unit_code"
    ad_next = "Create and embed an Adsterra ad unit."

partner_status = partner.get("account_status", "unknown")
partner_tracking = "blocked_rejected" if partner_status == "rejected" else ("blocked_pending_approval" if partner_status == "pending" else "not_configured")
partner_next = "PartnerStack application was rejected; remove it from the active earning forecast and apply to a suitable alternative partner program." if partner_status == "rejected" else "Wait for approval before adding affiliate links." if partner_status == "pending" else "Connect an approved affiliate program and disclose affiliate links."

report = {
    "generated_at": datetime.now(timezone.utc).isoformat(),
    "engine": "DARKSTAR Revenue Readiness Engine",
    "mode": "readiness_only",
    "financial_truth": "No earnings are inferred. Revenue remains unverified until official provider reports or payment records are imported.",
    "integrations": {
        "adsterra": {
            "account_status": ad.get("account_status", "unknown"),
            "site_approval": ad.get("account_site_approval", "unknown"),
            "site_id": ad.get("site_id"),
            "active_ad_units": active_units,
            "tracking_status": ad_tracking,
            "provider_earnings_import_configured": bool(ad.get("provider_earnings_import_configured")),
            "verified_revenue": None,
            "currency": "USD",
            "next_action": ad_next
        },
        "partnerstack": {
            "account_status": partner_status,
            "tracking_status": partner_tracking,
            "verified_commission": None,
            "currency": "USD",
            "next_action": partner_next
        },
        "social_publishing": {
            "account_status": social.get("account_status", "unknown"),
            "auto_publish": False,
            "next_action": "Connect an approved publishing integration for the chosen social accounts; campaign drafts are ready but are not automatically published."
        },
        "analytics": {
            "ga4_tag_installed": bool(analytics.get("ga4_tag_installed")),
            "measurement_id": analytics.get("measurement_id"),
            "reporting_import_configured": bool(analytics.get("reporting_import_configured")),
            "visitor_analytics_verified": False,
            "next_action": "GA4 tag is installed, but visitor metrics are not imported into this dashboard. Connect GA4 reporting before displaying verified visitor totals."
        }
    },
    "traffic_inputs": {
        "daily_campaign_pack_available": bool(traffic),
        "global_news_articles": len(news) if isinstance(news, list) else 0,
        "worldwide_news_articles": len(world) if isinstance(world, list) else 0,
        "visitor_analytics_verified": False,
        "distribution_status": traffic.get("status", "unknown"),
        "note": "Article and campaign counts are operational inputs, not visitor or earnings figures."
    },
    "revenue_streams": [
        {"name": "Display advertising", "status": ad_tracking, "verified_revenue": None, "currency": "USD"},
        {"name": "Affiliate commissions", "status": "blocked_rejected" if partner_status == "rejected" else partner_tracking, "verified_revenue": None, "currency": "USD"},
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
print("Adsterra:", ad_tracking, "| Active ad units:", len(active_units))
print("PartnerStack:", partner_status)
print("GA4 tag installed:", analytics.get("ga4_tag_installed"), "| Reporting import configured:", analytics.get("reporting_import_configured"))
print("Verified revenue remains unavailable until official provider reports are connected.")

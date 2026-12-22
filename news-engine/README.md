# DARKSTAR Global News Engine

A lightweight GitHub Actions workflow that collects global Trading and AI headlines, keeps a daily top-five shortlist for each category, checks duplicates, uses Gemini to draft one source-linked analysis article, and commits it to `news/articles.json`.

## Schedule
Runs every four hours (six scheduled runs per day) plus manual dispatch. GitHub Actions uses UTC; scheduled starts can be delayed by GitHub.

## Required secret
In the GitHub repository, open **Settings → Secrets and variables → Actions → New repository secret**:
- Name: `NEWS_GEMINI_API_KEY`
- Value: your Gemini API key

This is a GitHub Actions secret. A key configured only in Cloudflare Pages is not automatically available to GitHub Actions.

## Safety and editorial limits
- Headlines are discovered from Google News RSS search feeds.
- Articles are generated only from the selected headline and supplied current shortlist.
- The model is instructed not to invent facts and to link original sources.
- Duplicate source URLs are not republished.
- Articles are informational and do not provide buy/sell recommendations.
- Automated source aggregation is not a guarantee that every claim is independently verified. Review important market-moving stories before relying on them.

Public article archive: `/news/`

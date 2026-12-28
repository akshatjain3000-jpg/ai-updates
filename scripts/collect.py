from __future__ import annotations

import html
import re
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import date, datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from common import load_digest, save_digest, yesterday

USER_AGENT = "AIUpdatesDigest/1.0 (personal daily briefing)"
STORY_LIMIT = 32

FEEDS = [
    "https://news.google.com/rss/search?q=artificial+intelligence+when:1d&hl=en-US&gl=US&ceid=US:en",
    "https://news.google.com/rss/search?q=new+AI+model+OR+AI+tool+when:1d&hl=en-US&gl=US&ceid=US:en",
    "https://news.google.com/rss/search?q=generative+AI+OR+ChatGPT+when:1d&hl=en-US&gl=US&ceid=US:en",
    "https://news.google.com/rss/search?q=OpenAI+when:1d&hl=en-US&gl=US&ceid=US:en",
    "https://news.google.com/rss/search?q=Anthropic+Claude+when:1d&hl=en-US&gl=US&ceid=US:en",
    "https://news.google.com/rss/search?q=Google+DeepMind+Gemini+when:1d&hl=en-US&gl=US&ceid=US:en",
    "https://news.google.com/rss/search?q=xAI+Grok+OR+SpaceX+AI+when:1d&hl=en-US&gl=US&ceid=US:en",
    "https://news.google.com/rss/search?q=Starlink+AI+when:1d&hl=en-US&gl=US&ceid=US:en",
    "https://news.google.com/rss/search?q=Meta+AI+OR+Microsoft+Copilot+when:1d&hl=en-US&gl=US&ceid=US:en",
    "https://news.google.com/rss/search?q=Mistral+AI+OR+Perplexity+AI+when:1d&hl=en-US&gl=US&ceid=US:en",
    "https://news.google.com/rss/search?q=NVIDIA+AI+OR+HBM+when:1d&hl=en-US&gl=US&ceid=US:en",
    "https://news.google.com/rss/search?q=DeepSeek+OR+Qwen+OR+Llama+AI+when:1d&hl=en-US&gl=US&ceid=US:en",
    "https://news.google.com/rss/search?q=AI+chip+OR+AI+regulation+OR+AI+startup+when:1d&hl=en-US&gl=US&ceid=US:en",
    "https://news.google.com/rss/search?q=Cursor+AI+OR+GitHub+Copilot+OR+coding+agent+when:1d&hl=en-US&gl=US&ceid=US:en",
    "https://openai.com/news/rss.xml",
    "https://blog.google/technology/ai/rss/",
    "https://deepmind.google/blog/rss.xml",
    "https://huggingface.co/blog/feed.xml",
    "https://techcrunch.com/category/artificial-intelligence/feed/",
    "https://www.theverge.com/rss/ai-artificial-intelligence/index.xml",
    "https://venturebeat.com/category/ai/feed/",
    "https://www.technologyreview.com/topic/artificial-intelligence/feed",
    "https://blogs.nvidia.com/feed/",
    "https://github.blog/feed/",
]

COMPANY_HINTS = [
    ("OpenAI", "openai", "OA", "#10a37f", "#d8f3ea"),
    ("Anthropic", "anthropic", "AN", "#d97757", "#f8e4db"),
    ("Claude", "anthropic", "AN", "#d97757", "#f8e4db"),
    ("Google DeepMind", "googledeepmind", "GD", "#4285f4", "#dbe8ff"),
    ("DeepMind", "googledeepmind", "GD", "#4285f4", "#dbe8ff"),
    ("Gemini", "googledeepmind", "GD", "#4285f4", "#dbe8ff"),
    ("Google", "googledeepmind", "GD", "#4285f4", "#dbe8ff"),
    ("SpaceX", "spacex", "SX", "#111111", "#e8e8e8"),
    ("xAI", "xai", "XA", "#111111", "#e8e8e8"),
    ("Grok", "xai", "XA", "#111111", "#e8e8e8"),
    ("Starlink", "starlink", "SL", "#000000", "#ececec"),
    ("Meta", "metaai", "ME", "#0668E1", "#d9e8ff"),
    ("Microsoft", "microsoft", "MS", "#00a4ef", "#d6f1fc"),
    ("Copilot", "microsoft", "MS", "#00a4ef", "#d6f1fc"),
    ("Mistral", "mistralai", "MI", "#fa520f", "#ffe4d6"),
    ("Perplexity", "perplexity", "PX", "#20808d", "#d4eef0"),
    ("NVIDIA", "nvidia", "NV", "#76b900", "#e5f4cc"),
    ("Nvidia", "nvidia", "NV", "#76b900", "#e5f4cc"),
    ("DeepSeek", "deepseek", "DS", "#4d6bfe", "#dce3ff"),
    ("Hugging Face", "huggingface", "HF", "#ffd21e", "#3a3410"),
    ("Amazon", "amazon", "AM", "#ff9900", "#3a2808"),
    ("Apple", "apple", "AP", "#a2aaad", "#2a2a2a"),
    ("Cursor", "cursor", "CU", "#f4f4f5", "#2a2a2a"),
    ("GitHub", "github", "GH", "#ffffff", "#2a2a2a"),
]

AI_TERMS = (
    "artificial intelligence",
    "machine learning",
    "large language",
    "generative",
    "chatbot",
    "neural",
    "openai",
    "anthropic",
    "deepmind",
    "gemini",
    "claude",
    "chatgpt",
    "copilot",
    "grok",
    "mistral",
    "perplexity",
    "nvidia",
    "deepseek",
    "huggingface",
    "hugging face",
    "inference",
    "foundation model",
    "ai model",
    "ai tool",
    "ai chip",
    "ai agent",
    "llm",
)


def fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=25) as response:
        return response.read()


def text_of(node: ET.Element | None) -> str:
    if node is None or node.text is None:
        return ""
    return html.unescape(re.sub(r"<[^>]+>", " ", node.text)).strip()


def parse_feed(xml_bytes: bytes) -> list[dict]:
    root = ET.fromstring(xml_bytes)
    items = []
    for item in root.findall(".//item"):
        title = text_of(item.find("title"))
        link = text_of(item.find("link"))
        summary = text_of(item.find("description"))
        published = text_of(item.find("pubDate"))
        items.append({"title": title, "link": link, "summary": summary, "published": published})
    ns = {"atom": "http://www.w3.org/2005/Atom"}
    for entry in root.findall(".//atom:entry", ns):
        title = text_of(entry.find("atom:title", ns))
        link_el = entry.find("atom:link", ns)
        link = link_el.get("href") if link_el is not None else ""
        summary = text_of(entry.find("atom:summary", ns) or entry.find("atom:content", ns))
        published = text_of(entry.find("atom:updated", ns) or entry.find("atom:published", ns))
        items.append({"title": title, "link": link, "summary": summary, "published": published})
    return items


def parse_published(published: str) -> datetime | None:
    if not published:
        return None
    try:
        parsed = parsedate_to_datetime(published)
    except (TypeError, ValueError, IndexError):
        try:
            parsed = datetime.fromisoformat(published.replace("Z", "+00:00"))
        except ValueError:
            return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def on_day(published: str, day: date) -> bool:
    parsed = parse_published(published)
    if parsed is None:
        return True
    local_day = parsed.astimezone().date()
    return local_day == day or parsed.date() == day


def clean_title(title: str) -> str:
    title = re.sub(r"\s+", " ", title).strip()
    title = re.sub(r"\s+[-|]\s+[^-|]{2,40}$", "", title).strip()
    return title


def title_key(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", title.lower()).strip()


def is_ai_story(title: str, summary: str) -> bool:
    blob = f"{title} {summary}".lower()
    if re.search(r"\b(ai|a\.i\.|agi|llm|gpt)\b", blob):
        return True
    return any(term in blob for term in AI_TERMS)


def classify(title: str, summary: str) -> tuple[str, str, str, str, str]:
    blob = f"{title} {summary}"
    for name, handle, avatar, color, accent in COMPANY_HINTS:
        if name.lower() in blob.lower():
            return name if name not in {"Claude", "Gemini", "Grok", "Copilot", "Nvidia"} else {
                "Claude": "Anthropic",
                "Gemini": "Google",
                "Grok": "xAI",
                "Copilot": "Microsoft",
                "Nvidia": "NVIDIA",
            }[name], handle, avatar, color, accent
    return "AI Industry", "aiupdates", "AI", "#e1306c", "#fde2ec"


def category_for(title: str, summary: str) -> str:
    lower = f"{title} {summary}".lower()
    if any(word in lower for word in ("hack", "breach", "intrusion", "safety", "align", "refus", "safeguard")):
        return "Safety"
    if any(word in lower for word in ("chip", "gpu", "hbm", "datacenter", "data center", "semiconductor")):
        return "Hardware"
    if any(word in lower for word in ("law", "ban", "regulat", "policy", "export", "court", "license")):
        return "Policy"
    if any(word in lower for word in ("tool", "app", "copilot", "cursor", "agent", "plugin", "studio", "gateway")):
        return "Tools"
    if any(word in lower for word in ("model", "gpt", "claude", "gemini", "grok", "llama", "weights", "benchmark")):
        return "Models"
    if any(word in lower for word in ("paper", "research", "arxiv", "proof", "dataset")):
        return "Research"
    return "Industry"


def impact_for(title: str, company: str) -> str:
    lower = title.lower()
    if any(word in lower for word in ("breach", "hack", "intrusion", "vulnerability")):
        return f"{company} users and security teams should check exposure and rotate credentials if they used the affected product."
    if any(word in lower for word in ("launch", "release", "unveil", "introduc", "roll")):
        return f"This is a product or model change from {company}. Teams using that stack should test the new capability before relying on it."
    if any(word in lower for word in ("chip", "hbm", "gpu", "data center", "datacenter")):
        return "Hardware supply and cost can shift quickly. Buyers of AI compute should watch availability and pricing."
    if any(word in lower for word in ("ban", "law", "export", "policy", "regulat")):
        return "Policy changes can alter which models, chips, or regions stay available. Plan for compliance and access risk."
    return f"This development from {company} can change model quality, cost, or competitive position over the next few weeks."


def story_id(title: str, used: set[str]) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", title.lower())[:48].strip("-") or "story"
    candidate = base
    n = 2
    while candidate in used:
        candidate = f"{base[:44]}-{n}"
        n += 1
    used.add(candidate)
    return candidate


def collect(day: date) -> dict:
    seen: set[str] = set()
    used_ids: set[str] = set()
    stories: list[dict] = []
    for feed in FEEDS:
        try:
            items = parse_feed(fetch(feed))
        except Exception:
            continue
        for item in items:
            title = clean_title(item["title"])
            key = title_key(title)
            if not title or key in seen:
                continue
            if not on_day(item["published"], day):
                continue
            if not is_ai_story(title, item["summary"]):
                continue
            seen.add(key)
            company, handle, avatar, color, accent = classify(title, item["summary"])
            summary = (item["summary"][:420] or title).strip()
            parsed = parse_published(item["published"])
            stories.append(
                {
                    "id": story_id(title, used_ids),
                    "company": company,
                    "handle": handle,
                    "avatar": avatar,
                    "color": color,
                    "accent": accent,
                    "category": category_for(title, item["summary"]),
                    "verified": "Collected from public feeds",
                    "title": title[:140],
                    "summary": summary,
                    "impact": impact_for(title, company),
                    "impact_score": 72,
                    "likes": "—",
                    "comments": "—",
                    "source_label": urllib.parse.urlparse(item["link"]).netloc or "source",
                    "source_url": item["link"] or feed,
                    "published": parsed.isoformat() if parsed else "",
                }
            )

    stories.sort(key=lambda story: story.get("published") or "", reverse=True)
    stories = stories[:STORY_LIMIT]
    for story in stories:
        story.pop("published", None)

    if not stories:
        raise RuntimeError(f"No stories collected for {day.isoformat()}")

    headline = stories[0]["title"]
    teaser = " ".join(story["title"] for story in stories[:4])
    return {
        "date": day.isoformat(),
        "weekday": day.strftime("%A"),
        "headline": headline,
        "email_teaser": f"Yesterday’s AI briefing: {teaser}",
        "stories": stories,
    }


def main() -> None:
    day = date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else yesterday()
    try:
        existing = load_digest(day)
        if existing.get("stories") and existing.get("curated"):
            print(f"Keeping curated digest for {day.isoformat()}")
            return
    except FileNotFoundError:
        pass
    digest = collect(day)
    path = save_digest(digest)
    print(path)


if __name__ == "__main__":
    main()

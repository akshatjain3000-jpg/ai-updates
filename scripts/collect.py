from __future__ import annotations

import gzip
import html
import re
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from common import load_digest, save_digest, yesterday
from summarize import (
    clean_feed_text,
    strip_html,
    fetch_article,
    fragment_paragraphs,
    is_real_summary,
    normalize,
    overlap,
    resolve_link,
    summarize,
    words,
)

USER_AGENT = "AIUpdatesDigest/1.0 (personal daily briefing)"
STORY_LIMIT = 32
PER_SOURCE_LIMIT = 5
BATCH_SIZE = 24
MAX_CANDIDATES = 128
# Stock tips and similar filler.
LOW_VALUE = re.compile(
    r"\b(\d+ (best |top |under-the-radar )?(ai )?stocks|stocks? to (buy|watch)|should you buy|buy now|"
    r"price prediction|sponsored|horoscope|coupon|promo code)\b",
    re.I,
)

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
    "https://arstechnica.com/ai/feed/",
    "https://www.wired.com/feed/tag/ai/latest/rss",
    "https://the-decoder.com/feed/",
    "https://www.marktechpost.com/feed/",
    "https://siliconangle.com/category/ai/feed/",
    "https://www.theregister.com/software/ai_ml/headlines.atom",
    "https://aws.amazon.com/blogs/machine-learning/feed/",
    "https://www.microsoft.com/en-us/research/feed/",
    "https://blogs.microsoft.com/feed/",
    "https://research.google/blog/rss/",
    "https://developer.nvidia.com/blog/feed",
    "https://machinelearning.apple.com/rss.xml",
    "https://www.aboutamazon.com/news/rss",
    "https://blog.cloudflare.com/tag/ai/rss/",
    "https://feeds.bbci.co.uk/news/technology/rss.xml",
    "https://www.theguardian.com/technology/artificialintelligenceai/rss",
    "https://www.tomshardware.com/feeds/tag/artificial-intelligence",
    "https://decrypt.co/feed",
    "https://www.unite.ai/feed/",
    "https://www.latent.space/feed",
    "https://importai.substack.com/feed",
    "https://www.interconnects.ai/feed",
    "https://simonwillison.net/atom/everything/",
    "https://analyticsindiamag.com/feed/",
    "https://restofworld.org/feed/latest/",
    "https://www.semafor.com/rss.xml",
    "https://www.scmp.com/rss/36/feed",
    "https://www.teslarati.com/feed/",
    "https://spacenews.com/feed/",
    "https://www.engadget.com/rss.xml",
    "https://www.techmeme.com/feed.xml",
]

# Feeds from these hosts are always about AI, even when the headline doesn't say so.
AI_ONLY_HOSTS = {
    "openai.com": "OpenAI",
    "deepmind.google": "Google DeepMind",
    "huggingface.co": "Hugging Face",
    "research.google": "Google",
    "blog.google": "Google",
    "developer.nvidia.com": "NVIDIA",
    "machinelearning.apple.com": "Apple",
    "aws.amazon.com": "Amazon",
}

# General news feeds, where a passing mention of AI isn't enough.
GENERAL_HOSTS = {"decrypt.co", "semafor.com", "scmp.com", "engadget.com", "teslarati.com", "spacenews.com"}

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
    ("AWS", "amazon", "AM", "#ff9900", "#3a2808"),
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
        body = response.read()
    return gzip.decompress(body) if body[:2] == b"\x1f\x8b" else body


def raw_of(node: ET.Element | None) -> str:
    if node is None:
        return ""
    if len(node):
        return ET.tostring(node, encoding="unicode", method="html")
    return node.text or ""


def text_of(node: ET.Element | None) -> str:
    return html.unescape(re.sub(r"<[^>]+>", " ", raw_of(node))).strip()


def parse_feed(xml_bytes: bytes) -> list[dict]:
    root = ET.fromstring(xml_bytes)
    items = []
    for item in root.findall(".//item"):
        items.append(
            {
                "title": text_of(item.find("title")),
                "link": text_of(item.find("link")),
                "summary": strip_html(raw_of(item.find("description"))),
                "content": raw_of(item.find("{http://purl.org/rss/1.0/modules/content/}encoded")),
                "source": text_of(item.find("source")),
                "published": text_of(item.find("pubDate")) or text_of(item.find("{http://purl.org/dc/elements/1.1/}date")),
            }
        )
    ns = {"atom": "http://www.w3.org/2005/Atom"}
    for entry in root.findall(".//atom:entry", ns):
        link_el = entry.find("atom:link", ns)
        items.append(
            {
                "title": text_of(entry.find("atom:title", ns)),
                "link": (link_el.get("href") or "") if link_el is not None else "",
                "summary": strip_html(raw_of(entry.find("atom:summary", ns))),
                "content": raw_of(entry.find("atom:content", ns)),
                "source": "",
                "published": text_of(entry.find("atom:published", ns)) or text_of(entry.find("atom:updated", ns)),
            }
        )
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
        if re.search(rf"\b{re.escape(name)}", blob, re.I):
            return name if name not in {"Claude", "Gemini", "Grok", "Copilot", "Nvidia", "AWS"} else {
                "AWS": "Amazon",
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


def host_of(url: str) -> str:
    return (urllib.parse.urlparse(url).hostname or "").removeprefix("www.")


def feed_for_day(feed: str, day: date) -> str:
    """Widen the Google News window when rebuilding an older day."""
    age = (datetime.now(timezone.utc).date() - day).days
    if "news.google.com" in feed and age > 1:
        window = f"after:{day - timedelta(days=1)}+before:{day + timedelta(days=1)}"
        return feed.replace("when:1d", window)
    return feed


def load_feed(feed: str) -> list[dict]:
    for attempt in range(2):
        try:
            return parse_feed(fetch(feed))
        except Exception as exc:
            if attempt or not isinstance(exc, ET.ParseError):
                print(f"Skipped feed {feed}: {exc}")
                break
    return []


def same_story(a: str, b: str) -> bool:
    shared = len(words(a) & words(b))
    return shared >= 3 and overlap(a, b) >= 0.5


def same_coverage(a: dict, b: dict) -> bool:
    """Catch differently worded headlines about the same event."""
    wa = {w[:6] for w in words(f"{a['title']} {a['final_summary']}")}
    wb = {w[:6] for w in words(f"{b['title']} {b['final_summary']}")}
    shared = len(wa & wb)
    ratio = shared / max(min(len(wa), len(wb)), 1)
    if shared >= 8 and ratio >= 0.3:
        return True
    company = classify(a["title"], "")[1]
    same_company = company != "aiupdates" and company == classify(b["title"], "")[1]
    return same_company and shared >= 7 and ratio >= 0.21


def company_for(item: dict) -> tuple[str, str, str, str, str]:
    found = classify(item["owner"] or item["title"], "")
    if found[0] != "AI Industry":
        return found
    # Only assign a company from the summary when the story keeps coming back to it.
    mentions: Counter[str] = Counter()
    for name, handle, *_ in COMPANY_HINTS:
        mentions[handle] += len(re.findall(rf"\b{re.escape(name)}\b", item["final_summary"], re.I))
    handle, count = mentions.most_common(1)[0]
    if count >= 2:
        return classify(next(name for name, h, *_ in COMPANY_HINTS if h == handle), "")
    return found


def gather(day: date) -> list[dict]:
    seen: set[str] = set()
    candidates: list[dict] = []
    with ThreadPoolExecutor(6) as pool:
        feeds = list(pool.map(load_feed, [feed_for_day(feed, day) for feed in FEEDS]))
    for feed, items in zip(FEEDS, feeds):
        host = host_of(feed)
        aggregated = host == "news.google.com"
        for item in items:
            raw_title = normalize(item["title"])
            suffix = f" - {normalize(item['source'])}"
            if item["source"] and raw_title.endswith(suffix):
                title = raw_title[: -len(suffix)].strip()
            else:
                title = clean_title(raw_title) if aggregated else raw_title
            key = title_key(title)
            if not title or key in seen or not on_day(item["published"], day):
                continue
            if LOW_VALUE.search(title):
                continue
            # Google News only repeats the headline and publisher in its description.
            lede = "" if aggregated else clean_feed_text(item["summary"])
            if not is_real_summary(title, lede):
                lede = ""
            if host not in AI_ONLY_HOSTS and not is_ai_story(title, lede):
                continue
            if host in GENERAL_HOSTS and not is_ai_story(title, ""):
                continue
            seen.add(key)
            parsed = parse_published(item["published"])
            candidates.append(
                {
                    **item,
                    "title": title,
                    "lede": lede,
                    "feed": feed,
                    "aggregated": aggregated,
                    "owner": AI_ONLY_HOSTS.get(host, ""),
                    "time": parsed.timestamp() if parsed else 0.0,
                }
            )

    # Stories covered by several outlets matter more.
    for item in candidates:
        item["coverage"] = sum(1 for other in candidates if other is not item and same_story(item["title"], other["title"]))

    def priority(item: dict) -> tuple:
        known = classify(item["title"], "")[0] != "AI Industry" or bool(item["owner"])
        return (not item["aggregated"], min(item["coverage"], 4) + (2 if known else 0), item["time"])

    candidates.sort(key=priority, reverse=True)

    picked: list[dict] = []
    per_source: Counter[str] = Counter()
    for item in candidates:
        source = item["source"] if item["aggregated"] else host_of(item["feed"])
        if per_source[source] >= PER_SOURCE_LIMIT + 2:
            continue
        if any(same_story(item["title"], other["title"]) for other in picked):
            continue
        per_source[source] += 1
        picked.append(item)
        if len(picked) >= MAX_CANDIDATES:
            break

    # Mix both kinds of source so publisher feeds don't crowd out wider coverage.
    direct = [item for item in picked if not item["aggregated"]]
    search = [item for item in picked if item["aggregated"]]
    mixed: list[dict] = []
    while direct or search:
        mixed += direct[:2] + search[:1]
        direct, search = direct[2:], search[1:]
    return mixed


def enrich(item: dict) -> dict | None:
    """Attach a real summary and a direct link, or drop the story."""
    try:
        title, lede = item["title"], item["lede"]
        url = resolve_link(item["link"]) if item["link"] else ""
        paragraphs = fragment_paragraphs(item["content"])
        if url and sum(len(p) for p in paragraphs) < 600:
            description, fetched = fetch_article(url)
            if fetched:
                paragraphs = fetched
            if not lede and is_real_summary(title, description):
                lede = description
        summary = summarize(title, lede, paragraphs)
        if not summary:
            return None
        return {**item, "url": url or item["link"] or item["feed"], "final_summary": summary}
    except Exception as exc:
        print(f"Skipped story {item['title'][:60]}: {exc}")
        return None


def collect(day: date) -> dict:
    used_ids: set[str] = set()
    stories: list[dict] = []
    chosen: list[dict] = []
    per_source: Counter[str] = Counter()
    candidates = gather(day)

    with ThreadPoolExecutor(12) as pool:
        for start in range(0, len(candidates), BATCH_SIZE):
            for item in pool.map(enrich, candidates[start : start + BATCH_SIZE]):
                if item is None or len(chosen) >= STORY_LIMIT:
                    continue
                host = host_of(item["url"])
                if per_source[host] >= PER_SOURCE_LIMIT or any(same_coverage(item, o) for o in chosen):
                    continue
                per_source[host] += 1
                chosen.append(item)
            if len(chosen) >= STORY_LIMIT:
                break

    chosen.sort(key=lambda item: item["time"], reverse=True)
    for item in chosen:
        title, summary = item["title"], item["final_summary"]
        company, handle, avatar, color, accent = company_for(item)
        stories.append(
            {
                "id": story_id(title, used_ids),
                "company": company,
                "handle": handle,
                "avatar": avatar,
                "color": color,
                "accent": accent,
                "category": category_for(title, summary),
                "verified": "Collected from public feeds",
                "title": title[:140],
                "summary": summary,
                "impact": impact_for(title, company),
                "impact_score": 72,
                "likes": "—",
                "comments": "—",
                "source_label": host_of(item["url"]) or item["source"] or "source",
                "source_url": item["url"],
            }
        )

    if not stories:
        raise RuntimeError(f"No stories collected for {day.isoformat()}")

    headline = stories[0]["title"]
    teaser = " · ".join(story["title"] for story in stories[:4])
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

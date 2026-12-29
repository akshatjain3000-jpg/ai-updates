"""Build short news summaries from the article itself instead of repeating the headline."""
from __future__ import annotations

import html
import ipaddress
import json
import re
import urllib.parse
import urllib.request
from collections import Counter
from html.parser import HTMLParser

BROWSER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/130.0 Safari/537.36"
)
MAX_BYTES = 2_500_000
TIMEOUT = 12
SUMMARY_LIMIT = 420
MIN_SUMMARY = 70

STOPWORDS = set(
    "a an and are as at be been but by for from has have he her his how i in into is it its "
    "more new not of on or our over said says she so than that the their them they this to "
    "up was we were what when which who will with you your about after all also can could "
    "just may now one out some these those would s ai".split()
)

BOILERPLATE = re.compile(
    r"(subscribe|newsletter|sign up (for|to|now)|sign in to|log in to|cookies?\b|all rights reserved|privacy policy|"
    r"terms of (use|service)|read more|read also|also read|click here|advertisement|"
    r"affiliate (link|commission)|earn (a )?commission|follow us|google news|preferred source|whatsapp channel|"
    r"telegram channel|download (the|our) app|appeared first on|continue reading|"
    r"this (article|story|post) (was|is) (originally|first|updated)|originally (published|appeared)|"
    r"image (credit|source)|photo (credit|by|:)|getty images|disclaimer|^(learn|discover|find out|read|watch) (what|how|more|why)|"
    r"enable javascript|javascript|captcha|access denied|are you a robot|"
    r"we use cookies|share this|leave a comment|copyright|©|stay (up to date|updated|informed)|"
    r"latest news|breaking news|catch all|for more (news|updates|stories)|"
    r"written by|edited by|views expressed|not (be )?(financial|investment) advice|"
    r"listen to (this|the) article|min read|minute read|press release|"
    r"support our|become a member|already a subscriber|unlock this|"
    r"full list|check out our|related (articles|stories|posts)|watch (the|this) video)",
    re.I,
)

ABBREVIATIONS = (
    "Mr", "Mrs", "Ms", "Dr", "Prof", "Inc", "Corp", "Ltd", "Co", "Jr", "Sr", "St", "vs", "No",
    "Jan", "Feb", "Mar", "Apr", "Jun", "Jul", "Aug", "Sep", "Sept", "Oct", "Nov", "Dec",
    "Gen", "Sen", "Rep", "Gov", "U.S", "U.K", "E.U", "e.g", "i.e", "a.m", "p.m", "A.I",
)
_ABBR = re.compile(r"\b(" + "|".join(re.escape(a) for a in ABBREVIATIONS) + r")\.")


def normalize(text: str) -> str:
    text = html.unescape(text or "")
    text = re.sub(r"[\u200b\u200c\u200d\ufeff]", "", text)
    return re.sub(r"\s+", " ", text).strip()


def strip_html(markup: str) -> str:
    markup = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", markup or "")
    # Keep paragraph breaks so a standfirst doesn't run into the first paragraph.
    markup = re.sub(r"(?i)</?(p|div|br|li|h[1-6])\b[^>]*>", "\n", markup)
    parts = [normalize(re.sub(r"<[^>]+>", " ", part)) for part in markup.split("\n")]
    return "\n".join(part for part in parts if part)


def words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOPWORDS and len(w) > 1}


def overlap(a: str, b: str) -> float:
    """Share of the smaller word set found in the other."""
    wa, wb = words(a), words(b)
    if not wa or not wb:
        return 0.0
    return len(wa & wb) / min(len(wa), len(wb))


def is_real_summary(title: str, summary: str) -> bool:
    """True when the summary adds information beyond the headline."""
    summary = normalize(summary)
    if len(summary) < MIN_SUMMARY:
        return False
    title_words, summary_words = words(title), words(summary)
    new_words = summary_words - title_words
    return len(new_words) >= 5 and len(new_words) / max(len(summary_words), 1) >= 0.4


def clean_feed_text(text: str) -> str:
    text = "\n".join(line for line in (normalize(p) for p in (text or "").split("\n")) if line)
    text = re.sub(r"The post .{0,300}? appeared first on .*$", "", text, flags=re.I | re.S)
    text = re.sub(r"(Continue reading|Read more|Read the full).{0,80}$", "", text, flags=re.I | re.S)
    text = re.sub(r"\[\s*(…|\.\.\.|&#8230;)\s*\]", "…", text)
    return text.strip()


def split_sentences(text: str) -> list[str]:
    return [s for line in (text or "").split("\n") for s in _split_line(line)]


def _split_line(text: str) -> list[str]:
    text = _ABBR.sub(lambda m: m.group(1).replace(".", "\x00") + "\x00", normalize(text))
    text = re.sub(r"\b([A-Z])\.(?=\s?[A-Z])", "\\1\x00", text)
    parts = re.split(r"(?<=[.!?])\s+(?=[\"“‘'(]?[A-Z0-9$])|(?<=[.!?][\"”’')])\s+(?=[\"“‘'(]?[A-Z0-9$])", text)
    return [p.replace("\x00", ".").strip() for p in parts if p.strip()]


def _clean_sentence(sentence: str) -> str:
    sentence = normalize(sentence)
    # Drop wire-service datelines such as "NEW YORK, Dec 28 (Reuters) - ".
    sentence = re.sub(r"^By [A-Z][\w.'’-]+(?: [A-Z][\w.'’-]+)?(?: and [A-Z][\w.'’-]+ [A-Z][\w.'’-]+)? (?=[A-Z][a-z]{2} \d)", "", sentence)
    sentence = re.sub(r"^.{0,60}?\((Reuters|AP|Bloomberg|AFP|ANI|PTI|IANS)\)\s*[-–—:]\s*", "", sentence)
    sentence = re.sub(r"^[A-Z][A-Z .,'’]{2,40}(,\s*[A-Z][a-z]{2,8}\.? \d{1,2}(,\s*\d{4})?)?\s*(\([^)]{1,20}\))?\s*[-–—:]+\s+", "", sentence)
    return sentence.strip()


def _usable(sentence: str, title: str, allow_open: bool = False) -> bool:
    if not 40 <= len(sentence) <= 340:
        return False
    if BOILERPLATE.search(sentence):
        return False
    if not allow_open and not re.search(r"[.!?][\"”’')]?$", sentence):
        return False
    if sentence.endswith(("...", "…")):
        return False
    letters = [c for c in sentence if c.isalpha()]
    if not letters or sum(c.isascii() for c in letters) / len(letters) < 0.9:
        return False
    if sentence[0].islower():
        return False
    if sentence.count("“") != sentence.count("”") or sentence.count('"') % 2:
        return False
    sw, tw = words(sentence), words(title)
    return len(sw - tw) >= 3


DANGLING = re.compile(
    r"(It|This|That|These|Those|They|He|She|But|And|However|Also|So|Still|Yet|Meanwhile)\b"
    r"|The (discovery|announcement|move|decision|news|attacks?|firm|company|development|report|incident|update|change)\b"
)


def summarize(title: str, lede: str = "", paragraphs: list[str] | None = None) -> str:
    """Pick a few informative sentences. Returns "" when nothing useful is available."""
    lede = clean_feed_text(lede)
    title_words = words(title)

    body: list[str] = []
    for paragraph in (paragraphs or [])[:14]:
        for sentence in split_sentences(paragraph):
            sentence = _clean_sentence(sentence)
            if _usable(sentence, title) and not any(overlap(sentence, s) > 0.6 for s in body):
                body.append(sentence)
        if len(body) >= 24:
            break

    # Ignore page text that has nothing to do with the headline (wrong page, paywall, sidebar).
    if body and title_words:
        joined = words(" ".join(body))
        if len(title_words & joined) < min(2, len(title_words)):
            body = []

    lede_sentences = []
    if is_real_summary(title, lede):
        pieces = split_sentences(lede)
        for i, sentence in enumerate(pieces):
            sentence = _clean_sentence(sentence)
            if not _usable(sentence, title, allow_open=True):
                continue
            if not re.search(r"[.!?][\"”’')]?$", sentence):
                # A cut-off description is only worth keeping when there is no article text.
                if i == len(pieces) - 1 and (body or len(pieces) > 1) and (len(body) >= 3 or lede_sentences):
                    continue
                sentence = sentence.rstrip(",;:-–— ") + "."
            lede_sentences.append(sentence)

    if not lede_sentences and not body:
        return ""

    freq = Counter(w for s in body for w in words(s))
    top = max(freq.values(), default=1)

    def score(index: int, sentence: str) -> float:
        sw = words(sentence)
        relevance = len(sw & title_words) / max(len(title_words), 1)
        centrality = sum(freq[w] / top for w in sw) / max(len(sw), 1)
        position = 1.0 / (1 + index * 0.35)
        value = 1.6 * position + 1.2 * relevance + 0.6 * centrality
        if re.search(r"\d", sentence):
            value += 0.15
        if DANGLING.match(sentence):
            value -= 0.8
        if sentence[0] in "\"“‘'":
            value -= 0.3
        if sentence.endswith("?"):
            value -= 0.5
        return value

    ranked = sorted(range(len(body)), key=lambda i: score(i, body[i]), reverse=True)
    chosen: list[tuple[int, str]] = []
    length = 0
    # A vague or backward-looking teaser makes a poor opening line.
    weak_lede = bool(lede_sentences and ranked) and (
        bool(DANGLING.match(lede_sentences[0]))
        or (not (words(lede_sentences[0]) & title_words) and len(words(body[ranked[0]]) & title_words) >= 2)
    )
    if not weak_lede:
        for i, sentence in enumerate(lede_sentences[:2]):
            if length + len(sentence) <= SUMMARY_LIMIT:
                chosen.append((-10 + i, sentence))
                length += len(sentence) + 1

    # Start at the best sentence and only add later ones, so the opening isn't restated.
    start = 0
    if ranked:
        start = next((i for i in ranked if len(body[i]) <= SUMMARY_LIMIT - length), 0)
    for i in ranked:
        if len(chosen) >= 3 or length >= 300:
            break
        sentence = body[i]
        if i < start or length + len(sentence) > SUMMARY_LIMIT:
            continue
        if any(overlap(sentence, s) > 0.45 for _, s in chosen):
            continue
        chosen.append((i, sentence))
        length += len(sentence) + 1

    if weak_lede and length < 200 and length + len(lede_sentences[0]) <= SUMMARY_LIMIT:
        if not any(overlap(lede_sentences[0], s) > 0.45 for _, s in chosen):
            chosen.append((100, lede_sentences[0]))

    summary = " ".join(s for _, s in sorted(chosen))
    return summary if is_real_summary(title, summary) else ""


# ---------- fetching articles ----------

def _safe_url(url: str) -> bool:
    parsed = urllib.parse.urlparse(url)
    host = parsed.hostname or ""
    if parsed.scheme not in {"http", "https"} or "." not in host or host.endswith(".local"):
        return False
    try:
        return ipaddress.ip_address(host).is_global
    except ValueError:
        return True


def _get(url: str, data: bytes | None = None, headers: dict | None = None) -> str:
    if not _safe_url(url):
        raise ValueError(f"Unsupported URL: {url}")
    request = urllib.request.Request(
        url,
        data=data,
        headers={"User-Agent": BROWSER_AGENT, "Accept-Language": "en-US,en;q=0.9", **(headers or {})},
    )
    with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
        kind = response.headers.get_content_type()
        if data is None and "html" not in kind and "xml" not in kind:
            raise ValueError(f"Not a web page: {kind}")
        charset = response.headers.get_content_charset() or "utf-8"
        return response.read(MAX_BYTES).decode(charset, "replace")


def resolve_link(url: str) -> str:
    """Turn a Google News redirect into the publisher's URL, or "" if that fails."""
    parsed = urllib.parse.urlparse(url)
    if parsed.hostname != "news.google.com":
        return url
    try:
        article = parsed.path.rstrip("/").split("/")[-1]
        page = _get(f"https://news.google.com/rss/articles/{article}")
        signature = re.search(r'data-n-a-sg="([^"]+)"', page)
        stamp = re.search(r'data-n-a-ts="(\d+)"', page)
        if not signature or not stamp:
            return ""
        inner = (
            '["garturlreq",[["X","X",["X","X"],null,null,1,1,"US:en",null,1,null,null,null,null,null,0,1],'
            f'"X","X",1,[1,1,1],1,1,null,0,0,null,0],"{article}",{stamp.group(1)},"{signature.group(1)}"]'
        )
        payload = urllib.parse.urlencode({"f.req": json.dumps([[["Fbv4je", inner, None, "generic"]]])})
        reply = _get(
            "https://news.google.com/_/DotsSplashUi/data/batchexecute",
            payload.encode(),
            {"Content-Type": "application/x-www-form-urlencoded;charset=UTF-8"},
        )
        for row in json.loads(reply.split("\n\n", 1)[1]):
            if row and row[0] == "wrb.fr" and row[2]:
                target = json.loads(row[2])[1]
                return target if _safe_url(target) else ""
    except Exception:
        pass
    return ""


class _ArticleParser(HTMLParser):
    SKIP = {"script", "style", "noscript", "nav", "header", "footer", "aside", "form", "figure", "figcaption", "button", "svg"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.meta: dict[str, str] = {}
        self.paragraphs: list[tuple[bool, str]] = []
        self.ld: list[str] = []
        self._skip = 0
        self._main = 0
        self._buf: list[str] | None = None
        self._ld: list[str] | None = None

    def _flush(self) -> None:
        if self._buf is not None:
            text = normalize("".join(self._buf))
            if len(text) >= 60:
                self.paragraphs.append((self._main > 0, text))
        self._buf = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "meta":
            key = (attrs.get("property") or attrs.get("name") or "").lower()
            if key and attrs.get("content"):
                self.meta.setdefault(key, attrs["content"])
            return
        if tag == "script" and "ld+json" in (attrs.get("type") or ""):
            self._ld = []
        if tag in self.SKIP:
            self._skip += 1
        elif tag in {"article", "main"}:
            self._main += 1
        elif tag == "p" and not self._skip:
            self._flush()
            self._buf = []

    def handle_endtag(self, tag):
        if tag == "script" and self._ld is not None:
            self.ld.append("".join(self._ld))
            self._ld = None
        if tag in self.SKIP:
            self._skip = max(0, self._skip - 1)
        elif tag == "p":
            self._flush()
        elif tag in {"article", "main"}:
            self._flush()
            self._main = max(0, self._main - 1)

    def handle_data(self, data):
        if self._ld is not None:
            self._ld.append(data)
        elif self._buf is not None and not self._skip:
            self._buf.append(data)


def _find_body(node) -> str:
    if isinstance(node, dict):
        body = node.get("articleBody")
        if isinstance(body, str) and len(body) > 200:
            return body
        node = list(node.values())
    if isinstance(node, list):
        for child in node:
            found = _find_body(child)
            if found:
                return found
    return ""


def extract_article(markup: str) -> tuple[str, list[str]]:
    """Return (description, paragraphs) from an HTML page or fragment."""
    parser = _ArticleParser()
    try:
        parser.feed(markup)
        parser.close()
    except Exception:
        pass
    description = ""
    for key in ("og:description", "description", "twitter:description"):
        if len(parser.meta.get(key, "")) > len(description):
            description = parser.meta[key]
    paragraphs = [text for inside, text in parser.paragraphs if inside]
    if len(paragraphs) < 2:
        paragraphs = [text for _, text in parser.paragraphs]
    if len(paragraphs) < 2:
        for block in parser.ld:
            try:
                body = _find_body(json.loads(block, strict=False))
            except ValueError:
                continue
            if body:
                paragraphs = [normalize(strip_html(p)) for p in re.split(r"\n+|</p>", body) if p.strip()]
                break
    return normalize(description), paragraphs


def fragment_paragraphs(markup: str) -> list[str]:
    if not markup:
        return []
    _, paragraphs = extract_article(markup)
    if paragraphs:
        return paragraphs
    text = strip_html(markup)
    return [text] if len(text) > 200 else []


def fetch_article(url: str) -> tuple[str, list[str]]:
    try:
        return extract_article(_get(url))
    except Exception:
        return "", []

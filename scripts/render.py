from __future__ import annotations

import html
import json
import re
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from common import DATA_DIR, PUBLIC_DIR, ROOT, digest_path, issue_date, load_digest, news_date, pretty_date, yesterday

FEED_CSS = r"""
:root {
  --bg: #07070a;
  --panel: #101014;
  --card: #14141a;
  --ink: #f4f4f5;
  --muted: #a1a1aa;
  --line: rgba(255,255,255,.08);
  --pink: #ff2d78;
  --gold: #f9ce34;
}
* { box-sizing: border-box; }
html, body { margin: 0; padding: 0; background:
  radial-gradient(1200px 500px at 50% -10%, rgba(255,45,120,.18), transparent 55%),
  radial-gradient(800px 400px at 100% 20%, rgba(98,40,215,.16), transparent 50%),
  var(--bg);
  color: var(--ink);
  font-family: "Segoe UI", "Avenir Next", -apple-system, BlinkMacSystemFont, sans-serif;
}
a { color: inherit; }
.shell { max-width: 1180px; margin: 0 auto; padding: 24px 16px 96px; }
.phone {
  max-width: 470px; margin: 0 auto; min-height: 100vh;
  background: rgba(16,16,20,.92);
  border: 1px solid var(--line);
  border-radius: 28px;
  overflow: visible;
  box-shadow: 0 30px 80px rgba(0,0,0,.45);
}
.topbar {
  position: sticky; top: 0; z-index: 8;
  display: flex; align-items: center; justify-content: space-between; gap: 8px;
  height: 60px; padding: 0 14px 0 16px;
  background: #101014;
  border-bottom: 1px solid var(--line);
}
.brand { font-weight: 800; letter-spacing: -.04em; font-size: 24px; white-space: nowrap; }
.brand span {
  background: linear-gradient(90deg, #f9ce34, #ff2d78, #7c3aed);
  -webkit-background-clip: text; background-clip: text; color: transparent;
}
.datechip { font-size: 11px; color: var(--muted); text-align: right; min-width: 0; line-height: 1.4; }
.datechip select {
  max-width: 100%; padding: 6px 8px;
  font: inherit; font-size: 12px; color: var(--ink);
  background: #1c1c24; border: 1px solid rgba(255,255,255,.22); border-radius: 8px;
  cursor: pointer; color-scheme: dark;
}
.datechip option { background: #1c1c24; color: #f4f4f5; }
.stories {
  display: flex; gap: 14px; overflow-x: auto; padding: 16px 14px 12px;
  scrollbar-width: none;
}
.stories::-webkit-scrollbar { display: none; }
.story {
  width: 72px; text-align: center; flex: 0 0 auto; text-decoration: none;
  border: 0; background: transparent; color: inherit; padding: 0; cursor: pointer;
}
.story.active .ring { box-shadow: 0 0 0 2px #fff; }
.ring {
  width: 66px; height: 66px; border-radius: 50%;
  padding: 3px; margin: 0 auto 7px;
  background: linear-gradient(45deg, #f9ce34, #ff2d78, #6228d7);
}
.ring .face {
  width: 100%; height: 100%; border-radius: 50%;
  display: grid; place-items: center;
  color: #fff; font-weight: 800; font-size: 13px;
  border: 3px solid #101014;
}
.story small { display: block; font-size: 11px; color: #d4d4d8; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.hero { padding: 8px 16px 16px; }
.hero.hidden, .filters.hidden { display: none; }
.narrator {
  position: sticky; top: 59px; z-index: 7;
  display: flex; gap: 8px;
  margin: 0; padding: 10px 14px 12px;
  border-bottom: 1px solid var(--line);
  background: #101014;
}
.narrator button {
  flex: 1; border: 0; border-radius: 999px; padding: 10px 8px;
  font-size: 13px; font-weight: 700; cursor: pointer;
}
.narrator .listen { background: linear-gradient(90deg, #f9ce34, #ff2d78); color: #111; }
.narrator .listen-hi { background: #fff; color: #111; }
.narrator .stop { background: rgba(255,255,255,.08); color: #fff; }
.post { scroll-margin-top: 236px; scroll-margin-bottom: 24px; }
.post.speaking { outline: 2px solid #ff2d78; outline-offset: -2px; }
.kicker-row { display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 10px; }
.chip {
  font-size: 11px; letter-spacing: .08em; text-transform: uppercase;
  padding: 5px 9px; border-radius: 999px; border: 1px solid var(--line);
  color: #f4f4f5; background: rgba(255,255,255,.04);
}
.hero h1 { font-size: 22px; line-height: 1.25; margin: 0 0 8px; letter-spacing: -.03em; }
.hero p { margin: 0; color: var(--muted); font-size: 14px; line-height: 1.5; }
.stats { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; margin-top: 14px; }
.stat { background: rgba(255,255,255,.04); border: 1px solid var(--line); border-radius: 14px; padding: 10px; }
.stat b { display: block; font-size: 18px; }
.stat span { color: var(--muted); font-size: 11px; }
.filters { display: flex; gap: 8px; overflow-x: auto; padding: 0 14px 14px; scrollbar-width: none; }
.filters::-webkit-scrollbar { display: none; }
.filter {
  border: 1px solid var(--line); background: transparent; color: #e4e4e7;
  border-radius: 999px; padding: 7px 12px; font-size: 12px; cursor: pointer; white-space: nowrap;
}
.filter.active { background: #fff; color: #111; border-color: #fff; }
.post { border-top: 1px solid var(--line); }
.post-head { display: flex; align-items: center; gap: 10px; padding: 12px 14px; }
.avatar {
  width: 38px; height: 38px; border-radius: 50%;
  display: grid; place-items: center; color: #111; font-weight: 800; font-size: 12px;
}
.who { flex: 1; }
.who b { display: block; font-size: 14px; }
.who span { color: var(--muted); font-size: 12px; }
.pill { font-size: 11px; padding: 4px 8px; border-radius: 999px; background: rgba(255,255,255,.06); color: #e4e4e7; }
.media {
  min-height: 280px; padding: 28px 20px 22px;
  display: flex; flex-direction: column; justify-content: flex-end;
  color: white; position: relative; overflow: hidden;
}
.media:before {
  content: ""; position: absolute; inset: 0;
  background:
    radial-gradient(circle at 20% 20%, rgba(255,255,255,.18), transparent 28%),
    linear-gradient(180deg, transparent 20%, rgba(0,0,0,.55));
}
.media > * { position: relative; z-index: 1; }
.media .tag { font-size: 11px; letter-spacing: .12em; text-transform: uppercase; opacity: .88; }
.media h2 { margin: 8px 0 0; font-size: 28px; line-height: 1.12; letter-spacing: -.04em; }
.actions { display: flex; align-items: center; gap: 14px; padding: 12px 14px 0; }
.icon-btn {
  width: 28px; height: 28px; border: 0; background: transparent; color: #fff; cursor: pointer; padding: 0;
}
.icon-btn svg { width: 26px; height: 26px; fill: none; stroke: currentColor; stroke-width: 1.8; }
.spacer { flex: 1; }
.caption { padding: 10px 14px 8px; font-size: 14px; line-height: 1.5; color: #e4e4e7; }
.caption b { margin-right: 6px; color: #fff; }
.impact {
  margin: 0 14px 12px; padding: 12px 12px 10px; border-radius: 16px;
  background: rgba(255,255,255,.04); border: 1px solid var(--line); font-size: 13px; line-height: 1.5;
}
.impact strong { display: block; margin-bottom: 6px; font-size: 11px; letter-spacing: .08em; text-transform: uppercase; color: #f9a8d4; }
.meter { height: 6px; border-radius: 99px; background: rgba(255,255,255,.08); overflow: hidden; margin-bottom: 8px; }
.meter > i { display: block; height: 100%; background: linear-gradient(90deg, #f9ce34, #ff2d78); }
.source { display: block; padding: 0 14px 16px; font-size: 13px; color: #93c5fd; text-decoration: none; }
.source.extra { padding-top: 0; margin-top: -10px; }
.footer { padding: 18px 16px 28px; color: var(--muted); font-size: 12px; line-height: 1.5; }
.bottom {
  position: relative; z-index: 1;
  display: flex; justify-content: space-around;
  padding: 12px 8px 14px; background: #101014; border-top: 1px solid var(--line);
  color: var(--muted); font-size: 11px;
}
.bottom b { display: block; color: #fff; font-size: 12px; }
@media (min-width: 900px) {
  .phone { margin-top: 8px; }
}
"""

SHARE = '<svg viewBox="0 0 24 24"><path d="M4 12v7a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-7"/><path d="M12 16V4"/><path d="M7 8l5-5 5 5"/></svg>'
SAVE = '<svg viewBox="0 0 24 24"><path d="M7 4h10a1 1 0 0 1 1 1v16l-6-3.5L6 21V5a1 1 0 0 1 1-1z"/></svg>'


def esc(value: object) -> str:
    return html.escape(str(value or ""), quote=True)


def avatar_ink(color: str) -> str:
    return "#111" if color.lower() in {"#ffffff", "#f5f5f5", "#cbd5e1"} else "#fff"


def load_narration(day: str) -> dict:
    path = DATA_DIR / f"{day}-narration.json"
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


DAY_PAGE = "????-??-??.html"
PICKER = re.compile(r'(<select id="date-picker"[^>]*>).*?(</select>)', re.S)


def available_days(current: str) -> list[str]:
    # On GitHub Actions, earlier pages sit in the repository root and public/ starts empty.
    # Pages are named after the send date; everything else here uses the news date.
    days = {current}
    for folder in (PUBLIC_DIR, ROOT):
        for path in folder.glob(DAY_PAGE):
            if digest_path(news_date(path.stem)).exists():
                days.add(news_date(path.stem))
    return sorted(days, reverse=True)


def date_options(days: list[str], current: str) -> str:
    return "".join(
        f'<option value="{esc(issue_date(day))}.html"{" selected" if day == current else ""}>'
        f'{datetime.strptime(issue_date(day), "%Y-%m-%d").strftime("%a, %d %b %Y")}</option>'
        for day in days
    )


def refresh_picker(day: str, days: list[str]) -> None:
    """Keep the date list on earlier pages up to date."""
    name = f"{issue_date(day)}.html"
    target = PUBLIC_DIR / name
    source = target if target.exists() else ROOT / name
    page = source.read_text(encoding="utf-8")
    if PICKER.search(page):
        options = date_options(days, day)
        updated = PICKER.sub(lambda m: m.group(1) + options + m.group(2), page, count=1)
    elif digest_path(day).exists():
        updated = render_feed(load_digest(day), days)
    else:
        return
    if updated != page:
        target.write_text(updated, encoding="utf-8")


def render_feed(digest: dict, days: list[str] | None = None) -> str:
    days = days or available_days(digest["date"])
    stories = digest["stories"]
    narration = load_narration(digest["date"])
    narration_json = json.dumps(narration, ensure_ascii=False).replace("<", "\\u003c")
    categories = []
    for story in stories:
        if story["category"] not in categories:
            categories.append(story["category"])

    story_html = [
        """<button class="story active" data-handle="All" type="button">
              <div class="ring"><div class="face" style="background:#ff2d78;color:#fff">AI</div></div>
              <small>All</small>
            </button>"""
    ]
    seen = set()
    for story in stories:
        key = story["handle"]
        if key in seen:
            continue
        seen.add(key)
        story_html.append(
            f"""<button class="story" data-handle="{esc(story['handle'])}" type="button">
              <div class="ring"><div class="face" style="background:{esc(story['color'])};color:{avatar_ink(story['color'])}">{esc(story['avatar'])}</div></div>
              <small>{esc(story['company'])}</small>
            </button>"""
        )

    filters = ['<button class="filter active" data-filter="All">All</button>']
    for category in categories:
        filters.append(f'<button class="filter" data-filter="{esc(category)}">{esc(category)}</button>')

    posts = []
    for story in stories:
        extra = ""
        if story.get("extra_url"):
            extra = f'<a class="source extra" href="{esc(story["extra_url"])}">{esc(story.get("extra_label") or "More")}</a>'
        score = int(story.get("impact_score") or 75)
        posts.append(
            f"""<article class="post" id="{esc(story['id'])}" data-category="{esc(story['category'])}" data-handle="{esc(story['handle'])}">
              <div class="post-head">
                <div class="avatar" style="background:{esc(story['color'])};color:{avatar_ink(story['color'])}">{esc(story['avatar'])}</div>
                <div class="who"><b>{esc(story['company'])}</b><span>@{esc(story['handle'])} · {esc(issue_date(digest['date']))}</span></div>
                <div class="pill">{esc(story['category'])}</div>
              </div>
              <div class="media" style="background:linear-gradient(155deg, {esc(story['color'])}, #09090b 78%)">
                <div class="tag">{esc(story['verified'])}</div>
                <h2>{esc(story['title'])}</h2>
              </div>
              <div class="actions">
                <button class="icon-btn" aria-label="Share">{SHARE}</button>
                <span class="spacer"></span>
                <button class="icon-btn" aria-label="Save">{SAVE}</button>
              </div>
              <div class="caption"><b>{esc(story['handle'])}</b>{esc(story['summary'])}</div>
              <div class="impact">
                <strong>Why it matters · impact {score}</strong>
                <div class="meter"><i style="width:{score}%"></i></div>
                {esc(story['impact'])}
              </div>
              <a class="source" href="{esc(story['source_url'])}">Source: {esc(story['source_label'])}</a>
              {extra}
            </article>"""
        )

    labs = sum(1 for s in stories if s["category"] in {"Research", "Models", "Safety", "Trust"})
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>AI Updates · {esc(pretty_date(issue_date(digest['date'])))}</title>
  <style>{FEED_CSS}</style>
</head>
<body>
  <div class="shell">
    <div class="phone">
      <header class="topbar">
        <div class="brand">AI <span>Updates</span></div>
        <div class="datechip"><select id="date-picker" aria-label="Choose briefing date">{date_options(days, digest['date'])}</select></div>
      </header>
      <section class="narrator">
        <button class="listen-hi" id="listen-hi" type="button">Hindi</button>
        <button class="listen" id="listen" type="button">English</button>
        <button class="stop" id="stop-listen" type="button">Stop</button>
      </section>
      <nav class="stories">{''.join(story_html)}</nav>
      <section class="hero">
        <div class="kicker-row">
          <span class="chip">Daily drop</span>
          <span class="chip">{len(stories)} stories</span>
          <span class="chip">Impact first</span>
        </div>
        <h1>{esc(digest['headline'])}</h1>
        <p>{esc((digest.get('email_teaser') or '').replace('Yesterday’s AI briefing:', 'In this briefing:', 1))}</p>
        <div class="stats">
          <div class="stat"><b>{len(stories)}</b><span>Updates</span></div>
          <div class="stat"><b>{labs}</b><span>Lab stories</span></div>
          <div class="stat"><b>{len(seen)}</b><span>Accounts</span></div>
        </div>
      </section>
      <div class="filters">{''.join(filters)}</div>
      {''.join(posts)}
      <footer class="footer">
        Daily briefing of AI enhancements from the previous day. Company-disclosed scores stay unverified until independent tests land.
        Open a source link on any card for the original report.
      </footer>
      <nav class="bottom">
        <div><b>Feed</b>Today</div>
        <div><b>Labs</b>Models</div>
        <div><b>Impact</b>Why it matters</div>
      </nav>
    </div>
  </div>
  <audio id="player" preload="none"></audio>
  <script>
    const NARRATION = {narration_json};
    const buttons = document.querySelectorAll('.filter');
    const stories = document.querySelectorAll('.story');
    const posts = document.querySelectorAll('.post');
    const hero = document.querySelector('.hero');
    const filters = document.querySelector('.filters');
    const player = document.getElementById('player');
    let category = 'All';
    let handle = 'All';
    let queue = [];
    let playing = false;
    let lang = 'en';
    let session = 0;
    let clip = 0;
    let activeFinish = null;
    let activeSpeech = null;

    function applyFilters() {{
      posts.forEach(post => {{
        const categoryOk = category === 'All' || post.dataset.category === category;
        const handleOk = handle === 'All' || post.dataset.handle === handle;
        post.style.display = (categoryOk && handleOk) ? '' : 'none';
      }});
      const companyView = handle !== 'All';
      hero?.classList.toggle('hidden', companyView);
      filters?.classList.toggle('hidden', companyView);
    }}
    buttons.forEach(btn => btn.addEventListener('click', () => {{
      buttons.forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      category = btn.dataset.filter;
      applyFilters();
    }}));
    stories.forEach(btn => btn.addEventListener('click', () => {{
      stories.forEach(s => s.classList.remove('active'));
      btn.classList.add('active');
      handle = btn.dataset.handle;
      applyFilters();
      stopListening();
      if (handle !== 'All') {{
        const first = [...posts].find(post => post.style.display !== 'none');
        first?.scrollIntoView({{ behavior: 'smooth', block: 'start' }});
      }}
    }}));
    function visibleStories() {{
      const byId = Object.fromEntries((NARRATION.stories || []).map(item => [item.id, item]));
      return [...posts]
        .filter(post => post.style.display !== 'none')
        .map(post => byId[post.id] || {{
          id: post.id,
          handle: post.dataset.handle,
          text: post.querySelector('h2')?.textContent + '. ' + (post.querySelector('.caption')?.textContent || ''),
          text_hi: '',
          audio: '',
          audio_hi: ''
        }});
    }}

    function markSpeaking(id) {{
      posts.forEach(post => post.classList.toggle('speaking', post.id === id));
    }}

    function haltPlayback() {{
      clip += 1;
      if (activeFinish) {{
        const finish = activeFinish;
        activeFinish = null;
        finish('aborted');
      }}
      if (activeSpeech) {{
        const finish = activeSpeech;
        activeSpeech = null;
        finish();
      }}
      player.pause();
      player.removeAttribute('src');
      window.speechSynthesis?.cancel();
    }}

    function stopListening() {{
      playing = false;
      session += 1;
      queue = [];
      haltPlayback();
      markSpeaking('');
    }}

    function femaleVoice(wantHi) {{
      const voices = window.speechSynthesis?.getVoices?.() || [];
      const langPrefix = wantHi ? 'hi' : 'en';
      return voices.find(voice => voice.lang.toLowerCase().startsWith(langPrefix) && /female|neerja|swara|heera|zira|samantha|lekha/i.test(voice.name))
        || voices.find(voice => voice.lang.toLowerCase().startsWith(langPrefix))
        || null;
    }}

    function speakFallback(text, wantHi, token) {{
      return new Promise(resolve => {{
        if (!window.speechSynthesis || !text || token !== session) {{
          resolve();
          return;
        }}
        const myClip = clip;
        let settled = false;
        const finish = () => {{
          if (settled) return;
          settled = true;
          if (activeSpeech === finish) activeSpeech = null;
          resolve();
        }};
        activeSpeech = finish;
        window.speechSynthesis.cancel();
        const utter = new SpeechSynthesisUtterance(text);
        utter.rate = 1;
        utter.pitch = 1.05;
        const voice = femaleVoice(wantHi);
        if (voice) utter.voice = voice;
        utter.lang = wantHi ? 'hi-IN' : 'en-IN';
        utter.onend = () => {{ if (myClip === clip) finish(); }};
        utter.onerror = () => {{ if (myClip === clip) finish(); }};
        window.speechSynthesis.speak(utter);
      }});
    }}

    function playFile(src, token) {{
      return new Promise(resolve => {{
        if (!src || token !== session) {{
          resolve(false);
          return;
        }}
        if (activeFinish) {{
          const previous = activeFinish;
          activeFinish = null;
          previous('aborted');
        }}
        clip += 1;
        const myClip = clip;
        let settled = false;
        let started = false;
        const finish = (result) => {{
          if (settled) return;
          settled = true;
          if (activeFinish === finish) activeFinish = null;
          player.removeEventListener('ended', onDone);
          player.removeEventListener('error', onError);
          resolve(result);
        }};
        const onDone = () => {{
          if (myClip === clip) finish(true);
        }};
        const onError = () => {{
          if (myClip !== clip) return;
          player.pause();
          finish(started ? true : false);
        }};
        activeFinish = finish;
        player.addEventListener('ended', onDone);
        player.addEventListener('error', onError);
        player.src = src;
        player.play().then(() => {{
          if (myClip === clip) started = true;
        }}).catch(() => {{
          if (myClip === clip) finish(false);
        }});
      }});
    }}

    async function playNext(token) {{
      if (!playing || token !== session) return;
      const item = queue.shift();
      if (!item) {{
        stopListening();
        return;
      }}
      player.pause();
      window.speechSynthesis?.cancel();
      markSpeaking(item.id || '');
      if (item.id) document.getElementById(item.id)?.scrollIntoView({{ behavior: 'smooth', block: 'start' }});
      const wantHi = lang === 'hi';
      const src = wantHi ? item.audio_hi : item.audio;
      const played = await playFile(src, token);
      if (!playing || token !== session || played === 'aborted') return;
      if (!played) {{
        player.pause();
        player.removeAttribute('src');
        await speakFallback(wantHi ? (item.text_hi || item.text) : item.text, wantHi, token);
      }}
      if (playing && token === session) playNext(token);
    }}

    function startListening(wantHi) {{
      stopListening();
      lang = wantHi ? 'hi' : 'en';
      playing = true;
      const token = session;
      queue = visibleStories();
      playNext(token);
    }}

    const picker = document.getElementById('date-picker');
    picker?.addEventListener('change', () => {{
      stopListening();
      window.location.href = picker.value;
    }});
    // Browsers can restore the old choice when coming back to this page.
    window.addEventListener('pageshow', () => {{
      const current = picker?.querySelector('option[selected]');
      if (current) picker.value = current.value;
    }});

    document.getElementById('listen')?.addEventListener('click', () => startListening(false));
    document.getElementById('listen-hi')?.addEventListener('click', () => startListening(true));
    document.getElementById('stop-listen')?.addEventListener('click', stopListening);
  </script>
</body>
</html>
"""


def render_email(digest: dict, page_url: str) -> str:
    date_label = pretty_date(issue_date(digest["date"]))
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>AI Updates · {esc(date_label)}</title>
</head>
<body style="margin:0;padding:0;background:#f4f4f5;font-family:Arial,Helvetica,sans-serif;color:#18181b;">
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#f4f4f5;padding:32px 16px;">
    <tr>
      <td align="center">
        <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:560px;background:#ffffff;border:1px solid #e4e4e7;">
          <tr>
            <td style="padding:28px 28px 6px;font-size:12px;letter-spacing:.12em;text-transform:uppercase;color:#71717a;">AI Updates</td>
          </tr>
          <tr>
            <td style="padding:0 28px 20px;font-size:22px;line-height:1.3;font-weight:700;">Daily AI briefing</td>
          </tr>
          <tr>
            <td style="padding:0 28px 8px;font-size:15px;line-height:1.6;color:#52525b;">{esc(date_label)}</td>
          </tr>
          <tr>
            <td style="padding:8px 28px 12px;font-size:16px;line-height:1.6;">Hi Akshat Jain,</td>
          </tr>
          <tr>
            <td style="padding:0 28px 22px;font-size:16px;line-height:1.6;">Your AI briefing is ready. Please use the hyperlink below to open the updates page.</td>
          </tr>
          <tr>
            <td style="padding:0 28px 22px;font-size:16px;line-height:1.6;">
              <a href="{esc(page_url)}" style="color:#1a73e8;font-weight:700;text-decoration:underline;">Open the briefing</a>
            </td>
          </tr>
          <tr>
            <td style="padding:0 28px 28px;font-size:16px;line-height:1.6;">Have a great day.</td>
          </tr>
        </table>
      </td>
    </tr>
  </table>
</body>
</html>
"""


def render_index(days: list[str]) -> str:
    links = "\n".join(
        f'<li><a href="{esc(issue_date(day))}.html">{esc(pretty_date(issue_date(day)))}</a></li>' for day in days
    )
    latest = issue_date(days[0]) if days else ""
    latest_link = f'<p><a href="{esc(latest)}.html">Open the latest briefing</a></p>' if latest else ""
    refresh = f'<meta http-equiv="refresh" content="0; url={esc(latest)}.html">' if latest else ""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  {refresh}
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>AI Updates</title>
  <style>
    body {{ font-family: Segoe UI, sans-serif; background:#07070a; color:#fff; max-width: 560px; margin: 40px auto; padding: 0 16px; }}
    a {{ color: #ff2d78; }}
  </style>
</head>
<body>
  <h1>AI Updates</h1>
  <p>Daily Instagram-style briefings of yesterday’s AI enhancements and their impact.</p>
  {latest_link}
  <ul>{links}</ul>
</body>
</html>
"""


def write_issue(day: str) -> tuple[Path, Path]:
    digest = load_digest(day)
    PUBLIC_DIR.mkdir(parents=True, exist_ok=True)
    feed_path = PUBLIC_DIR / f"{issue_date(day)}.html"
    email_path = PUBLIC_DIR / f"{day}-email.html"
    days = available_days(day)
    feed_path.write_text(render_feed(digest, days), encoding="utf-8")
    email_path.write_text(render_email(digest, feed_path.name), encoding="utf-8")
    for other in days:
        if other != day:
            refresh_picker(other, days)
    (PUBLIC_DIR / "index.html").write_text(render_index(days), encoding="utf-8")
    return feed_path, email_path


def main() -> None:
    day = sys.argv[1] if len(sys.argv) > 1 else yesterday().isoformat()
    feed_path, email_path = write_issue(day)
    print(feed_path)
    print(email_path)


if __name__ == "__main__":
    main()

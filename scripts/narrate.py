from __future__ import annotations

import asyncio
import json
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from common import DATA_DIR, PUBLIC_DIR, load_digest, yesterday

EN_VOICE = "en-IN-NeerjaNeural"
HI_VOICE = "hi-IN-SwaraNeural"
USER_AGENT = "AIUpdatesDigest/1.0 (personal daily briefing)"


def narration_path(day: str) -> Path:
    return DATA_DIR / f"{day}-narration.json"


def speak_text(story: dict) -> str:
    parts = [
        f"{story.get('company') or 'AI Industry'}.",
        str(story.get("title") or "").strip(),
        str(story.get("summary") or "").strip(),
        "Why it matters.",
        str(story.get("impact") or "").strip(),
    ]
    text = " ".join(part for part in parts if part)
    return re.sub(r"\s+", " ", text).strip()


def translate_hi(text: str) -> str:
    query = urllib.parse.urlencode(
        {"client": "gtx", "sl": "en", "tl": "hi", "dt": "t", "q": text[:900]}
    )
    url = f"https://translate.googleapis.com/translate_a/single?{query}"
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=20) as response:
            payload = json.loads(response.read().decode("utf-8"))
        chunks = [item[0] for item in payload[0] if item and item[0]]
        translated = "".join(chunks).strip()
        if translated:
            return translated
    except Exception:
        pass

    query = urllib.parse.urlencode({"q": text[:450], "langpair": "en|hi"})
    url = f"https://api.mymemory.translated.net/get?{query}"
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=20) as response:
            payload = json.loads(response.read().decode("utf-8"))
        translated = ((payload.get("responseData") or {}).get("translatedText") or "").strip()
        if translated and translated.lower() != text.lower():
            return translated
    except Exception:
        pass
    return ""


async def save_voice(text: str, voice: str, path: Path) -> bool:
    if not text:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        import edge_tts

        communicate = edge_tts.Communicate(text, voice)
        await communicate.save(str(path))
        return path.exists() and path.stat().st_size > 0
    except Exception as exc:
        print(f"Voice failed for {path.name}: {exc}")
        return False


async def narrate(day: str) -> Path:
    digest = load_digest(day)
    audio_dir = PUBLIC_DIR / "audio" / day
    audio_dir.mkdir(parents=True, exist_ok=True)
    stories_out = []
    previous = {}
    if narration_path(day).exists():
        old = json.loads(narration_path(day).read_text(encoding="utf-8"))
        previous = {item["id"]: item.get("text") for item in old.get("stories", [])}

    for story in digest["stories"]:
        story_id = story["id"]
        text_en = speak_text(story)
        text_hi = translate_hi(text_en)
        en_file = audio_dir / f"{story_id}.mp3"
        hi_file = audio_dir / f"{story_id}-hi.mp3"
        if story_id in previous and previous[story_id] != text_en:
            en_file.unlink(missing_ok=True)
            hi_file.unlink(missing_ok=True)
        en_ok = en_file.exists() or await save_voice(text_en, EN_VOICE, en_file)
        hi_ok = bool(text_hi) and (hi_file.exists() or await save_voice(text_hi, HI_VOICE, hi_file))
        stories_out.append(
            {
                "id": story_id,
                "handle": story.get("handle") or "",
                "category": story.get("category") or "",
                "text": text_en,
                "text_hi": text_hi,
                "audio": f"audio/{day}/{story_id}.mp3" if en_ok else "",
                "audio_hi": f"audio/{day}/{story_id}-hi.mp3" if hi_ok else "",
            }
        )
        print(f"Narrated {story_id}")

    payload = {
        "date": day,
        "name": "Neha",
        "voice": EN_VOICE,
        "voice_hi": HI_VOICE,
        "stories": stories_out,
    }
    path = narration_path(day)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(path)
    return path


def main() -> None:
    day = sys.argv[1] if len(sys.argv) > 1 else yesterday().isoformat()
    asyncio.run(narrate(day))


if __name__ == "__main__":
    main()

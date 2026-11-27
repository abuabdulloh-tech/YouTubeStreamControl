import re
import threading
import time
from datetime import datetime
from urllib.parse import parse_qs, urlparse

from chat_downloader import ChatDownloader
import emoji
import pytchat


YOUTUBE_EMOJI_MAP = {
    ":face-blue-smiling:": "😊",
    ":face-orange-frowning:": "☹️",
    ":face-red-droopy-eyes:": "🥺",
    ":face-purple-crying:": "😭",
    ":face-green-smiling:": "😄",
    ":face-yellow-smiling:": "😃",
    ":face-turquoise-covering-eyes:": "🙈",
    ":face-turquoise-drinking-coffee:": "☕",
    ":face-orange-raised-eyebrow:": "🤨",
    ":face-orange-biting-nails:": "😬",
    ":face-fuchsia-poop-shape:": "💩",
    ":face-fuchsia-wide-eyes:": "😳",
    ":face-pink-tears:": "🥲",
    ":hand-pink-waving:": "👋",
    ":hand-orange-covering-eyes:": "🫣",
    ":hand-yellow-thumbs-up:": "👍",
    ":hand-blue-clap:": "👏",
    ":eyes-purple-crying:": "🥹",
    ":heart-red:": "❤️",
    ":fire:": "🔥",
    ":100:": "💯",
    ":sparkles:": "✨",
    ":rocket:": "🚀",
}


def replace_emoji_shortcodes(text):
    result = text or ""
    for code, uni in YOUTUBE_EMOJI_MAP.items():
        if code in result:
            result = result.replace(code, uni)
    result = emoji.emojize(result, language="en")
    result = emoji.emojize(result, language="alias")
    return result


def prepare_message_for_overlay(text, emotes_map):
    raw = text or ""
    custom_emotes = {}
    for k, v in (emotes_map or {}).items():
        if k and replace_emoji_shortcodes(k) == k:
            custom_emotes[k] = v
    if not custom_emotes:
        return replace_emoji_shortcodes(raw), {}, {}
    keys = sorted(custom_emotes.keys(), key=len, reverse=True)
    pattern = re.compile("(" + "|".join(re.escape(k) for k in keys) + ")")
    parts = []
    last = 0
    for match in pattern.finditer(raw):
        if match.start() > last:
            parts.append(replace_emoji_shortcodes(raw[last:match.start()]))
        parts.append(match.group(0))
        last = match.end()
    if last < len(raw):
        parts.append(replace_emoji_shortcodes(raw[last:]))
    return "".join(parts), custom_emotes, {}


def extract_video_id(url_or_id):
    value = (url_or_id or "").strip()
    if not value:
        return None
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", value):
        return value
    parsed = urlparse(value)
    host = (parsed.netloc or "").lower()
    if "youtu.be" in host:
        part = parsed.path.strip("/").split("/")[0]
        return part if re.fullmatch(r"[A-Za-z0-9_-]{11}", part) else None
    if "youtube.com" in host or "youtube-nocookie.com" in host:
        qs = parse_qs(parsed.query)
        if "v" in qs and qs["v"]:
            vid = qs["v"][0]
            return vid if re.fullmatch(r"[A-Za-z0-9_-]{11}", vid) else None
        parts = [p for p in parsed.path.split("/") if p]
        for idx, segment in enumerate(parts):
            if segment in ("live", "shorts", "embed", "v") and idx + 1 < len(parts):
                vid = parts[idx + 1]
                return vid if re.fullmatch(r"[A-Za-z0-9_-]{11}", vid) else None
    return None


class YouTubeChatFetcher:
    def __init__(self, on_message, on_status, on_error):
        self.on_message = on_message
        self.on_status = on_status
        self.on_error = on_error
        self._stop_event = threading.Event()
        self._thread = None

    def is_running(self):
        return self._thread is not None and self._thread.is_alive()

    def start(self, stream_url):
        if self.is_running():
            self.stop()
        video_id = extract_video_id(stream_url)
        if not video_id:
            self.on_error("Noto'g'ri YouTube stream URL kiritildi.")
            return False
        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._worker, args=(stream_url.strip(), video_id), daemon=True
        )
        self._thread.start()
        return True

    def stop(self):
        self._stop_event.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=3)
        self._thread = None

    def _worker(self, stream_url, video_id):
        self.on_status("Ulanmoqda...")
        try:
            self._run_chat_downloader(stream_url, video_id)
        except Exception as primary_err:
            if self._stop_event.is_set():
                self.on_status("To'xtatildi")
                return
            try:
                self._run_pytchat(video_id)
            except Exception as fallback_err:
                if not self._stop_event.is_set():
                    self.on_error(f"Chatga ulanib bo'lmadi: {primary_err or fallback_err}")
                    self.on_status("Xatolik")
                return
        if self._stop_event.is_set():
            self.on_status("To'xtatildi")
        else:
            self.on_status("Stream yakunlandi")

    def _run_chat_downloader(self, stream_url, video_id):
        target_url = stream_url if stream_url.startswith("http") else f"https://www.youtube.com/watch?v={video_id}"
        downloader = ChatDownloader()
        chat = downloader.get_chat(target_url)
        self.on_status("Ulangan (Jonli)")
        for item in chat:
            if self._stop_event.is_set():
                break
            author_data = item.get("author") or {}
            badges_raw = author_data.get("badges") or []
            badge_titles = [
                (b.get("title") or "").lower()
                for b in badges_raw
                if isinstance(b, dict)
            ]
            is_owner = any("owner" in t for t in badge_titles)
            is_mod = any("moderator" in t for t in badge_titles)
            is_member = any("member" in t for t in badge_titles)
            money = item.get("money") or {}
            amount = money.get("text") if isinstance(money, dict) else None
            ts_text = item.get("time_text") or datetime.now().strftime("%H:%M:%S")
            emotes_map = {}
            for emote in item.get("emotes") or []:
                if not isinstance(emote, dict):
                    continue
                images = emote.get("images") or []
                url = None
                for img in reversed(images):
                    if isinstance(img, dict) and img.get("url"):
                        url = img["url"]
                        break
                if not url:
                    continue
                if emote.get("name"):
                    emotes_map[emote["name"]] = url
                for sc in emote.get("shortcuts") or []:
                    if sc:
                        emotes_map[sc] = url
                if emote.get("id"):
                    emotes_map[emote["id"]] = url
            final_msg, custom_emotes, fallbacks = prepare_message_for_overlay(item.get("message") or "", emotes_map)
            message_data = {
                "id": str(item.get("message_id") or time.time_ns()),
                "author": author_data.get("name") or "User",
                "message": final_msg,
                "timestamp": ts_text,
                "amount": amount,
                "is_owner": is_owner,
                "is_moderator": is_mod,
                "is_member": is_member,
                "emotes": custom_emotes,
                "fallbacks": fallbacks,
            }
            if message_data["message"] or message_data["amount"]:
                self.on_message(message_data)

    def _run_pytchat(self, video_id):
        chat = pytchat.create(video_id=video_id, interruptable=False)
        self.on_status("Ulangan (Jonli)")
        try:
            while chat.is_alive() and not self._stop_event.is_set():
                for c in chat.get().sync_items():
                    if self._stop_event.is_set():
                        break
                    author = c.author
                    emotes_map = {}
                    for part in getattr(c, "messageEx", None) or []:
                        if isinstance(part, dict) and part.get("url"):
                            key = part.get("txt") or part.get("id")
                            if key:
                                emotes_map[key] = part["url"]
                    final_msg, custom_emotes, fallbacks = prepare_message_for_overlay(c.message, emotes_map)
                    message_data = {
                        "id": str(c.id),
                        "author": author.name,
                        "message": final_msg,
                        "timestamp": c.datetime.split(" ")[-1] if c.datetime else datetime.now().strftime("%H:%M:%S"),
                        "amount": c.amountString or None,
                        "is_owner": bool(author.isChatOwner),
                        "is_moderator": bool(author.isChatModerator),
                        "is_member": bool(author.isChatSponsor),
                        "emotes": custom_emotes,
                        "fallbacks": fallbacks,
                    }
                    self.on_message(message_data)
                time.sleep(0.25)
        finally:
            chat.terminate()

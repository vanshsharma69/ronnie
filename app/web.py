"""Websites by voice, in Brave: open sites, search Google or YouTube, play a YouTube video.

Ronnie only builds http(s) addresses itself: known sites, a search URL with the words
encoded, or a plain domain name such as github.com. Nothing typed into pages.
"""

import re
import subprocess
import time
import urllib.parse

import httpx

from app.integrations.gmail_web import _brave_path
from app.providers.ai import Notice

SITES = {
    "youtube": "https://www.youtube.com/",
    "youtube music": "https://music.youtube.com/",
    "google": "https://www.google.com/",
    "google maps": "https://maps.google.com/",
    "maps": "https://maps.google.com/",
    "google drive": "https://drive.google.com/",
    "drive": "https://drive.google.com/",
    "google docs": "https://docs.google.com/",
    "google sheets": "https://sheets.google.com/",
    "google calendar": "https://calendar.google.com/",
    "calendar": "https://calendar.google.com/",
    "google translate": "https://translate.google.com/",
    "translate": "https://translate.google.com/",
    "chatgpt": "https://chatgpt.com/",
    "chat gpt": "https://chatgpt.com/",
    "claude": "https://claude.ai/",
    "github": "https://github.com/",
    "stack overflow": "https://stackoverflow.com/",
    "stackoverflow": "https://stackoverflow.com/",
    "wikipedia": "https://www.wikipedia.org/",
    "instagram": "https://www.instagram.com/",
    "facebook": "https://www.facebook.com/",
    "twitter": "https://x.com/",
    "x": "https://x.com/",
    "linkedin": "https://www.linkedin.com/",
    "reddit": "https://www.reddit.com/",
    "netflix": "https://www.netflix.com/",
    "prime video": "https://www.primevideo.com/",
    "hotstar": "https://www.hotstar.com/",
    "jiohotstar": "https://www.hotstar.com/",
    "spotify": "https://open.spotify.com/",
    "amazon": "https://www.amazon.in/",
    "flipkart": "https://www.flipkart.com/",
    "news": "https://news.google.com/",
    "google news": "https://news.google.com/",
    "weather": "https://www.google.com/search?q=weather",
}
TLDS = r"com|in|org|net|io|dev|ai|co|co in|gov|gov in|edu|app|me|tv|gg|info"
_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"
)


def site_url(name):
    """Address for a known site name or a spoken domain ("github com"), else None."""
    name = re.sub(r"^(?:the |my )|(?: website| site| web| in brave| on brave)$", "", name)
    name = name.strip()
    if name in SITES:
        return SITES[name]
    name = name.replace(" dot ", ".")
    m = re.fullmatch(rf"([a-z0-9][a-z0-9-]*(?: [a-z0-9][a-z0-9-]*)?) ({TLDS})", name)
    if m:
        host = m[1].replace(" ", ".") + "." + m[2].replace(" ", ".")
        return f"https://{host}/"
    m = re.fullmatch(rf"([a-z0-9][a-z0-9-]*)\.((?:[a-z0-9-]+\.)*(?:{TLDS.replace(' ', '.')}))", name)
    if m:
        return f"https://{name}/"
    return None


def google_url(query):
    return "https://www.google.com/search?q=" + urllib.parse.quote_plus(query)


def youtube_url(query):
    return "https://www.youtube.com/results?search_query=" + urllib.parse.quote_plus(query)


# "play arijit singh songs" is a wish for a list; "play kesariya" names one video.
GENERIC = re.compile(
    r"\b(?:songs|gaane|gane|hits|playlist|videos|music|jukebox|mashup|mix)\b"
    r"|^(?:some|something|any|a few|kuch)\b|\b(?:songs? (?:by|of)|gaane)\b"
)
LAST = []  # [(video id, title)] of the latest "which one?" list


def _results_page(query):
    try:
        return httpx.get(
            youtube_url(query),
            headers={"User-Agent": _UA, "Accept-Language": "en-US,en;q=0.9"},
            follow_redirects=True,
            timeout=10,
        ).text
    except httpx.HTTPError:
        return ""


def search_videos(query, limit=5):
    """[(video id, title)] of YouTube's top results, skipping shorts, ads and channels."""
    import json

    page, found, seen = _results_page(query), [], set()
    for m in re.finditer(r'"videoRenderer":\{"videoId":"([\w-]{11})"', page):
        chunk = page[m.end() : m.end() + 4000]
        t = re.search(r'"title":\{"runs":\[\{"text":"((?:[^"\\]|\\.)*)"', chunk)
        if not t or m[1] in seen:
            continue
        try:
            title = json.loads('"' + t[1] + '"')
        except ValueError:
            continue
        if title.casefold() in seen:  # the same upload posted twice
            continue
        seen.update({m[1], title.casefold()})
        found.append((m[1], title))
        if len(found) >= limit:
            break
    return found


def first_video(query):
    """Video ID of YouTube's top search result, or None."""
    found = search_videos(query, 1)
    if found:
        return found[0][0]
    m = re.search(r'"videoId":"([\w-]{11})"', _results_page(query))
    return m[1] if m else None


def play_id(gate, stop, video, title):
    from app.automation.windows import session

    short = re.split(r"\s[|•\-–]\s", title)[0].strip()[:70] or title[:70]
    url = f"https://www.youtube.com/watch?v={video}"
    gate.check("Launch app", f"Play “{short}” on YouTube in Brave?", stop)
    if stop.is_set():
        raise PermissionError
    if not session(reuse_youtube_tab, url):
        subprocess.Popen([str(_brave_path()), url])
    session(press_play, stop)
    return f"Playing {short}."


def reuse_youtube_tab(url):
    """Load `url` in an open YouTube video tab, so two videos never play at once."""
    from pywinauto import Desktop
    from pywinauto.keyboard import send_keys
    from app.automation.launchers import windows

    for handle in windows("brave.exe"):
        try:
            window = Desktop(backend="uia").window(handle=handle)
            for tab in window.descendants(control_type="TabItem"):
                if " - YouTube" not in tab.window_text():
                    continue
                tab.select()
                window.set_focus()
                time.sleep(0.3)
                send_keys("^l")
                time.sleep(0.15)
                send_keys(url + "{ENTER}", with_spaces=False)
                return True
        except Exception:
            continue
    return False


def open_url(gate, stop, url, label):
    if not url.startswith("https://"):
        raise Notice("I only open https websites.")
    gate.check("Launch app", f"Open {label} in Brave?", stop)
    if stop.is_set():
        raise PermissionError
    subprocess.Popen([str(_brave_path()), url])


def _youtube_tab():
    """(window, tab, playing) for the selected YouTube video tab in Brave, or None."""
    from pywinauto import Desktop
    from app.automation.launchers import windows

    for handle in windows("brave.exe"):
        try:
            window = Desktop(backend="uia").window(handle=handle)
            if " - YouTube" not in window.window_text():
                continue
            for tab in window.descendants(control_type="TabItem"):
                name = tab.window_text()
                if " - YouTube" in name and tab.is_selected():
                    return window, tab, "Audio playing" in name
        except Exception:
            continue
    return None


def press_play(stop, wait=14):
    """Brave may block autoplay. Its tab says "Audio playing" only while sound plays, so
    wait for that, and press YouTube's play key "k" once if the video sits silent."""
    from pywinauto.keyboard import send_keys

    pressed = False
    end = time.monotonic() + wait
    while time.monotonic() < end:
        if stop.wait(1):
            return False
        found = _youtube_tab()
        if not found:
            continue
        window, tab, playing = found
        if playing:
            return True
        try:  # the player's own button names its next action: "Pause (k)" = playing
            state = [
                b.window_text()
                for b in window.descendants(control_type="Button")
                if b.window_text().startswith(("Pause (k)", "Play (k)"))
            ]
        except Exception:
            state = []
        if any(n.startswith("Pause") for n in state):
            return True
        if not pressed and state and time.monotonic() > end - wait + 6:  # 6 s to autoplay
            window.set_focus()
            time.sleep(0.2)
            send_keys("k")
            pressed = True
    return False


def play(gate, stop, query):
    video = first_video(query)
    if not video:
        open_url(gate, stop, youtube_url(query), f"YouTube results for “{query}”")
        return f"I couldn't pick a video, so here are YouTube results for {query}."
    play_id(gate, stop, video, query)
    return f"Playing {query} on YouTube."

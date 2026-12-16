"""Websites by voice, in Brave, Chrome or Edge (the first one installed): open sites,
search Google or YouTube, play a YouTube video.

Ronnie only builds http(s) addresses itself: known sites, a search URL with the words
encoded, or a plain domain name such as github.com. Nothing typed into pages.
"""

import re
import subprocess
import time
import os
import urllib.parse
from pathlib import Path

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
# Chromium browsers expose the same accessibility tree, so any of them works. Edge ships
# with Windows, so a PC without Brave or Chrome still has a browser Ronnie can use.
BROWSERS = (
    ("Brave", "brave.exe", "BraveSoftware/Brave-Browser/Application/brave.exe"),
    ("Chrome", "chrome.exe", "Google/Chrome/Application/chrome.exe"),
    ("Edge", "msedge.exe", "Microsoft/Edge/Application/msedge.exe"),
)


def browser():
    """(name, process, path) of the first installed browser in BROWSERS."""
    for name, process, relative in BROWSERS:
        for root in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
            path = Path(os.environ.get(root, "")) / relative
            if path.is_absolute() and path.is_file():
                return name, process, path
    raise Notice("No supported browser found. Install Brave, Chrome or Edge.")


def _browser_windows():
    from app.automation.launchers import windows

    return windows(browser()[1])


TLDS = r"com|in|org|net|io|dev|ai|co|co in|gov|gov in|edu|app|me|tv|gg|info"


def site_url(name):
    """Address for a known site name or a spoken domain ("github com"), else None."""
    name = re.sub(r"^(?:the |my )|(?: website| site| web| in brave| on brave| in chrome| in edge)$", "", name)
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


_LENGTH = re.compile(r"(?:\s+\d+ (?:hours?|minutes?|seconds?),?)+$")  # screen-reader suffix
# Sponsored cards link to a video with only a button label; skip them.
_BUTTONS = {"watch", "watch now", "play", "play all", "visit site", "learn more", "shop now"}
_WATCH = re.compile(r"youtube\.com/watch\?v=([\w-]{11})(?:&pp=[^&]*)?$")


def search_videos(query, limit=5, stop=None, wait=12):
    """[(video id, title)] of the results page already open in the user's browser.

    Ronnie never downloads YouTube pages itself (YouTube's terms forbid scrapers). The user's
    own browser loads the results page normally, and Ronnie reads its links from the Windows
    accessibility tree, the same text a screen reader hears. Playlists ("Mix"), Shorts,
    channels and ads have other URLs and are skipped."""
    end = time.monotonic() + wait
    while True:
        found = _read_results(query, limit)
        if found or time.monotonic() > end or (stop is not None and stop.wait(0)):
            return found
        time.sleep(1)


def _read_results(query, limit):
    best = {}  # video id -> its longest link text (the title, not "Watch" or a thumbnail)
    for handle in _browser_windows():
        try:
            from pywinauto import Desktop

            window = Desktop(backend="uia").window(handle=handle)
            page = window.window_text()
            # Only the results page for this query, not an older YouTube tab still loading.
            if " - YouTube" not in page or not page.casefold().startswith(query.casefold()[:40]):
                continue
            for link in window.descendants(control_type="Hyperlink"):
                try:
                    match = _WATCH.search(link.iface_value.CurrentValue or "")
                except Exception:
                    continue
                title = _LENGTH.sub("", link.window_text()).strip()
                if match and len(title) > len(best.get(match[1], "")):
                    best[match[1]] = title
        except Exception:
            continue
    found, titles = [], set()
    for video, title in best.items():
        if title.casefold() in _BUTTONS:
            continue
        if title.casefold() not in titles:  # the same upload posted twice
            titles.add(title.casefold())
            found.append((video, title))
    return found[:limit]


def first_video(query, stop=None):
    """Video ID of the top result on the YouTube results page open in the browser, or None."""
    found = search_videos(query, 1, stop)
    return found[0][0] if found else None


def _show(url):
    """Load a YouTube `url` in the browser, reusing an open YouTube tab."""
    from app.automation.windows import session

    if not session(reuse_youtube_tab, url):
        subprocess.Popen([str(browser()[2]), url])


def play_id(gate, stop, video, title):
    from app.automation.windows import session

    short = re.split(r"\s[|•\-–]\s", title)[0].strip()[:70] or title[:70]
    url = f"https://www.youtube.com/watch?v={video}"
    gate.check("Launch app", f"Play “{short}” on YouTube in {browser()[0]}?", stop)
    if stop.is_set():
        raise PermissionError
    _show(url)
    session(press_play, stop)
    return f"Playing {short}."


def literal_keys(text):
    """`text` for send_keys, which reads + ^ % ~ ( ) { } [ ] as keys: "+" would type Shift."""
    return re.sub(r"([+^%~(){}\[\]])", r"{\1}", text)


def reuse_youtube_tab(url):
    """Load `url` in an open YouTube video tab, so two videos never play at once."""
    from pywinauto import Desktop
    from pywinauto.keyboard import send_keys

    for handle in _browser_windows():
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
                send_keys(literal_keys(url) + "{ENTER}", with_spaces=False)
                return True
        except Exception:
            continue
    return False


def open_url(gate, stop, url, label):
    if not url.startswith("https://"):
        raise Notice("I only open https websites.")
    gate.check("Launch app", f"Open {label} in {browser()[0]}?", stop)
    if stop.is_set():
        raise PermissionError
    subprocess.Popen([str(browser()[2]), url])


def _youtube_tab():
    """(window, tab, playing) for the selected YouTube video tab in the browser, or None."""
    from pywinauto import Desktop

    for handle in _browser_windows():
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
    """Open YouTube's results for `query` in the browser, then play the top video there."""
    from app.automation.windows import session

    gate.check("Launch app", f"Play “{query[:70]}” on YouTube in {browser()[0]}?", stop)
    if stop.is_set():
        raise PermissionError
    _show(youtube_url(query))
    video = first_video(query, stop)
    if not video:
        return f"Here are YouTube results for {query}. Pick one or tell me its name."
    _show(f"https://www.youtube.com/watch?v={video}")
    session(press_play, stop)
    return f"Playing {query} on YouTube."

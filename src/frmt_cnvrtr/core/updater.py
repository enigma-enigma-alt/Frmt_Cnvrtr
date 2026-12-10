"""Checks GitHub for a newer release.

This is the app's only network use. It sends one anonymous request to GitHub's public
"latest release" address (no file names, no personal data), never downloads or installs
anything, and quietly gives up when the PC is offline. It can be switched off.
"""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass

from frmt_cnvrtr import REPO_NAME, REPO_OWNER, __version__

API_URL = f"https://api.github.com/repos/{REPO_OWNER}/{REPO_NAME}/releases/latest"
RELEASES_URL = f"https://github.com/{REPO_OWNER}/{REPO_NAME}/releases"
TIMEOUT_S = 6
MAX_RESPONSE_BYTES = 1_000_000


@dataclass
class UpdateResult:
    status: str  # "newer", "current", "no_releases", "error"
    latest: str = ""
    url: str = RELEASES_URL
    notes: str = ""
    error: str = ""


_STAGES = {"a": 0, "alpha": 0, "b": 1, "beta": 1, "rc": 2, "c": 2}


def parse_version(text: str) -> tuple:
    """'v1.2.3' -> (1, 2, 3, 3, 0); '1.2.0rc1' -> (1, 2, 0, 2, 1). Finals sort after pre-releases."""
    text = text.strip().lower().lstrip("v")
    m = re.match(r"^(\d+(?:\.\d+)*)(?:[-_.]?(a|alpha|b|beta|rc|c)[-_.]?(\d*))?", text)
    if not m:
        return ()
    numbers = [int(n) for n in m.group(1).split(".")]
    numbers = (numbers + [0, 0, 0])[:3]
    if m.group(2):
        return (*numbers, _STAGES[m.group(2)], int(m.group(3) or 0))
    return (*numbers, 3, 0)


def is_newer(candidate: str, current: str = __version__) -> bool:
    a, b = parse_version(candidate), parse_version(current)
    return bool(a) and bool(b) and a > b


def safe_release_url(url: str) -> str:
    """Only ever open this project's own GitHub release pages."""
    prefix = RELEASES_URL + "/"
    if isinstance(url, str) and url.startswith(prefix) and re.fullmatch(r"[\w./%+-]*", url[len(prefix):]):
        return url
    return RELEASES_URL


def check(opener=None, current: str = __version__) -> UpdateResult:
    """Ask GitHub for the latest release. Never raises."""
    opener = opener or urllib.request.urlopen
    request = urllib.request.Request(API_URL, headers={
        "Accept": "application/vnd.github+json",
        "User-Agent": f"FrmtCnvrtr/{current}",  # GitHub requires one; no personal data
        "X-GitHub-Api-Version": "2022-11-28",
    })
    try:
        with opener(request, timeout=TIMEOUT_S) as response:
            data = json.loads(response.read(MAX_RESPONSE_BYTES).decode("utf-8"))
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return UpdateResult("no_releases")
        if exc.code in (403, 429):
            # The anonymous API allows 60 requests an hour per internet connection, which a
            # shared office/school connection can use up. Fall back to the release web page.
            return check_via_web(opener, current)
        return UpdateResult("error", error=f"GitHub answered with an error ({exc.code}).")
    except (urllib.error.URLError, TimeoutError, ConnectionError, OSError):
        return UpdateResult("error", error="Couldn't reach GitHub. Are you connected to the internet?")
    except (ValueError, UnicodeDecodeError):
        return UpdateResult("error", error="GitHub sent an unexpected answer.")

    if not isinstance(data, dict) or not isinstance(data.get("tag_name"), str):
        return UpdateResult("error", error="GitHub sent an unexpected answer.")
    latest = data["tag_name"].strip().lstrip("vV")
    url = safe_release_url(data.get("html_url", ""))
    notes = data.get("body") if isinstance(data.get("body"), str) else ""
    if is_newer(latest, current):
        return UpdateResult("newer", latest, url, notes[:4000])
    return UpdateResult("current", latest, url)


def check_via_web(opener=None, current: str = __version__) -> UpdateResult:
    """Fallback: github.com/<repo>/releases/latest redirects to the newest release's page."""
    opener = opener or urllib.request.urlopen
    request = urllib.request.Request(f"{RELEASES_URL}/latest", method="HEAD",
                                     headers={"User-Agent": f"FrmtCnvrtr/{current}"})
    try:
        with opener(request, timeout=TIMEOUT_S) as response:
            final_url = response.geturl()
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return UpdateResult("no_releases")
        return UpdateResult("error", error="GitHub is busy right now. Please try again later.")
    except (urllib.error.URLError, TimeoutError, ConnectionError, OSError):
        return UpdateResult("error", error="Couldn't reach GitHub. Are you connected to the internet?")
    m = re.match(re.escape(RELEASES_URL) + r"/tag/([^/?#]+)$", final_url or "")
    if not m:
        return UpdateResult("no_releases")  # no release yet: GitHub shows the empty list instead
    latest = urllib.parse.unquote(m.group(1)).strip().lstrip("vV")
    url = safe_release_url(final_url)
    if is_newer(latest, current):
        return UpdateResult("newer", latest, url)
    return UpdateResult("current", latest, url)

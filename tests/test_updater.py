import io
import json
import time
import urllib.error

import pytest

from frmt_cnvrtr.core import updater
from frmt_cnvrtr.core.updater import RELEASES_URL, UpdateResult, is_newer, parse_version, safe_release_url


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def opener_returning(payload=None, error=None):
    seen = {}

    def opener(request, timeout):
        seen["request"] = request
        seen["timeout"] = timeout
        if error is not None:
            raise error
        return FakeResponse(json.dumps(payload).encode("utf-8"))

    opener.seen = seen
    return opener


@pytest.mark.parametrize("a,b", [
    ("1.0.1", "1.0.0"), ("v1.10.0", "1.9.9"), ("2.0", "1.99.99"), ("1.0.0", "1.0.0rc2"),
    ("1.0.0rc2", "1.0.0rc1"), ("1.0.0b1", "1.0.0a5"),
])
def test_version_order(a, b):
    assert is_newer(a, b)
    assert not is_newer(b, a)


def test_same_or_garbage_is_not_newer():
    assert not is_newer("1.0.0", "1.0.0")
    assert not is_newer("v1.0", "1.0.0")
    assert not is_newer("latest", "1.0.0")
    assert parse_version("nonsense") == ()


def test_newer_release_found():
    opener = opener_returning({
        "tag_name": "v9.1.0", "html_url": f"{RELEASES_URL}/tag/v9.1.0", "body": "Bug fixes",
    })
    r = updater.check(opener, current="0.1.0")
    assert r == UpdateResult("newer", "9.1.0", f"{RELEASES_URL}/tag/v9.1.0", "Bug fixes")
    req = opener.seen["request"]
    assert req.full_url == updater.API_URL
    assert req.get_header("User-agent") == "FrmtCnvrtr/0.1.0"  # nothing personal is sent
    assert req.data is None  # a plain GET; no body
    assert opener.seen["timeout"] <= 10


def test_up_to_date():
    r = updater.check(opener_returning({"tag_name": "v0.1.0", "html_url": RELEASES_URL}), current="0.1.0")
    assert r.status == "current"


def test_no_releases_yet():
    err = urllib.error.HTTPError(updater.API_URL, 404, "Not Found", {}, None)
    assert updater.check(opener_returning(error=err)).status == "no_releases"


@pytest.mark.parametrize("error,phrase", [
    (urllib.error.URLError("no network"), "internet"),
    (TimeoutError(), "internet"),
    (urllib.error.HTTPError(updater.API_URL, 500, "oops", {}, None), "500"),
])
def test_offline_and_errors_never_raise(error, phrase):
    r = updater.check(opener_returning(error=error))
    assert r.status == "error" and phrase in r.error


@pytest.mark.parametrize("payload", [[], {"name": "no tag"}, {"tag_name": 5}])
def test_unexpected_answers(payload):
    assert updater.check(opener_returning(payload)).status == "error"


def test_only_our_release_pages_are_opened():
    assert safe_release_url(f"{RELEASES_URL}/tag/v1.2.0") == f"{RELEASES_URL}/tag/v1.2.0"
    for bad in ("https://evil.example/download", f"{RELEASES_URL}.evil.example/x",
                f"{RELEASES_URL}/tag/v1 <script>", "javascript:alert(1)", None):
        assert safe_release_url(bad) == RELEASES_URL


def test_malicious_url_in_answer_is_replaced():
    r = updater.check(opener_returning({"tag_name": "v9.0.0", "html_url": "https://evil.example/"}),
                      current="0.1.0")
    assert r.url == RELEASES_URL


# ---- window behaviour -----------------------------------------------------------

def _window(qapp, settings=None):
    from frmt_cnvrtr.settings import Settings
    from frmt_cnvrtr.ui.main_window import MainWindow

    w = MainWindow(settings or Settings())
    w.interactive = False
    return w


def _run_check(qapp, w, result, manual):
    w.update_checker._check = lambda: result
    if manual:
        w.check_for_updates()
    else:
        w.check_for_updates_automatically()
    deadline = time.monotonic() + 5
    while getattr(w, "last_update_result", None) is not result and time.monotonic() < deadline:
        qapp.processEvents()
        time.sleep(0.01)


def test_banner_shows_new_version_and_can_be_skipped(qapp):
    w = _window(qapp)
    newer = UpdateResult("newer", "9.0.0", RELEASES_URL)
    _run_check(qapp, w, newer, manual=False)
    assert w.update_banner.isVisibleTo(w) and "9.0.0" in w.update_banner.label.text()
    w.update_banner._skip()
    assert w.settings.extra["skipped_version"] == "9.0.0"
    w2 = _window(qapp, w.settings)
    _run_check(qapp, w2, UpdateResult("newer", "9.0.0", RELEASES_URL), manual=False)
    assert not w2.update_banner.isVisibleTo(w2)  # skipped versions stay quiet automatically
    _run_check(qapp, w2, UpdateResult("newer", "9.0.0", RELEASES_URL), manual=True)
    assert w2.update_banner.isVisibleTo(w2) and "9.0.0 is available" in w2.last_summary
    w.close()
    w2.close()


def test_automatic_check_is_silent_offline_and_can_be_switched_off(qapp):
    w = _window(qapp)
    w.last_summary = ""
    _run_check(qapp, w, UpdateResult("error", error="Couldn't reach GitHub."), manual=False)
    assert w.last_summary == "" and not w.update_banner.isVisibleTo(w)
    w.act_auto_updates.setChecked(False)
    assert w.settings.check_updates is False
    called = []
    w.update_checker._check = lambda: called.append(1) or UpdateResult("current")
    w.check_for_updates_automatically()
    time.sleep(0.2)
    assert not called  # switched off: no network request at all
    w.close()


@pytest.mark.parametrize("result,phrase", [
    (UpdateResult("current", "0.1.0"), "latest version"),
    (UpdateResult("no_releases"), "No versions"),
    (UpdateResult("error", error="Couldn't reach GitHub."), "Couldn't check"),
])
def test_manual_check_always_answers(qapp, result, phrase):
    w = _window(qapp)
    _run_check(qapp, w, result, manual=True)
    assert phrase in w.last_summary
    w.close()


def test_about_box_and_notices(qapp):
    from frmt_cnvrtr import __version__

    w = _window(qapp)
    w.show_about()
    about = w.last_about
    from PySide6.QtWidgets import QLabel

    texts = " ".join(lbl.text() for lbl in about.findChildren(QLabel))
    assert f"Version {__version__}" in texts and "never uploaded" in texts and "All rights reserved" in texts
    license_text = about.license_dialog().view.toPlainText()
    assert "END-USER LICENSE AGREEMENT" in license_text
    notices = about.notices_dialog().view.toPlainText()
    assert "Pillow" in notices and "LGPL" in notices
    w.close()


class FakeRedirect(FakeResponse):
    def __init__(self, url):
        super().__init__(b"")
        self._url = url

    def geturl(self):
        return self._url


def opener_rate_limited_then(final_url=None, web_error=None):
    calls = []

    def opener(request, timeout):
        calls.append(request)
        if request.full_url == updater.API_URL:
            raise urllib.error.HTTPError(updater.API_URL, 403, "rate limit", {}, None)
        assert request.get_method() == "HEAD"
        if web_error is not None:
            raise web_error
        return FakeRedirect(final_url)

    opener.calls = calls
    return opener


def test_rate_limited_api_falls_back_to_release_page():
    opener = opener_rate_limited_then(f"{RELEASES_URL}/tag/v2.3.0")
    r = updater.check(opener, current="0.1.0")
    assert r.status == "newer" and r.latest == "2.3.0" and r.url == f"{RELEASES_URL}/tag/v2.3.0"
    assert len(opener.calls) == 2


def test_fallback_without_releases_and_when_up_to_date():
    assert updater.check(opener_rate_limited_then(RELEASES_URL), current="0.1.0").status == "no_releases"
    r = updater.check(opener_rate_limited_then(f"{RELEASES_URL}/tag/v0.1.0"), current="0.1.0")
    assert r.status == "current"


def test_fallback_errors_are_friendly():
    r = updater.check(opener_rate_limited_then(web_error=urllib.error.URLError("down")))
    assert r.status == "error" and "internet" in r.error
    busy = urllib.error.HTTPError(RELEASES_URL, 429, "slow down", {}, None)
    assert "busy" in updater.check(opener_rate_limited_then(web_error=busy)).error


def test_paths_when_installed(monkeypatch, tmp_path):
    import sys

    from frmt_cnvrtr import paths

    (tmp_path / "LICENSE.txt").write_text("x")
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(tmp_path / "FrmtCnvrtr.exe"))
    assert paths.app_root() == tmp_path
    assert paths.license_file() == tmp_path / "LICENSE.txt"
    assert paths.notices_file() == tmp_path / "THIRD_PARTY_NOTICES.md"

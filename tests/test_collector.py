import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import collector  # noqa: E402
from collector import CollectError  # noqa: E402


def fake_web(pages):
    """주소 → (content_type, bytes). 없는 주소는 404."""
    calls = []

    def http_get(url, max_bytes, accept="*/*"):
        calls.append(url)
        if url not in pages:
            raise CollectError("페이지가 응답하지 않아요 (HTTP 404).")
        content_type, body = pages[url]
        return url, content_type, body if isinstance(body, bytes) else body.encode()

    http_get.calls = calls
    return http_get


def og_page(image=None, title=None, description=None, published=None, extra=""):
    meta = []
    for img in ([image] if isinstance(image, str) else image or []):
        meta.append(f'<meta property="og:image" content="{img}">')
    if title:
        meta.append(f'<meta property="og:title" content="{title}">')
    if description:
        meta.append(f'<meta property="og:description" content="{description}">')
    if published:
        meta.append(f'<meta property="article:published_time" content="{published}">')
    return f"<html><head><title>page</title>{''.join(meta)}{extra}</head><body></body></html>"


@pytest.mark.parametrize("url,platform", [
    ("https://x.com/_IUofficial/status/1", "X"),
    ("https://mobile.twitter.com/a/status/1", "X"),
    ("https://pbs.twimg.com/media/abc?format=jpg", "X"),
    ("https://www.instagram.com/p/C123/", "인스타그램"),
    ("https://scontent-ssn1-1.cdninstagram.com/v/t51/x.jpg", "인스타그램"),
    ("https://youtu.be/dQw4w9WgXcQ", "유튜브"),
    ("https://weverse.io/iu/artist/1", "위버스"),
    ("https://example.com/news/1", None),
    ("https://notx.com/a", None),
])
def test_detect_platform(url, platform):
    assert collector.detect_platform(url) == platform


def test_tweet_date_and_account_from_status_id():
    # 2023-09-01 무렵의 게시물 번호
    account, posted = collector.tweet_info("https://x.com/_IUofficial/status/1697434117512052866")
    assert account == "_IUofficial"
    assert posted == date(2023, 9, 1)


def test_upgrade_twitter_image_to_original():
    assert collector.upgrade_image_url("https://pbs.twimg.com/media/FabC?format=jpg&name=small") == \
        "https://pbs.twimg.com/media/FabC?format=jpg&name=orig"
    assert collector.upgrade_image_url("https://pbs.twimg.com/media/FabC.png") == \
        "https://pbs.twimg.com/media/FabC?format=png&name=orig"


@pytest.mark.parametrize("url", [
    "http://127.0.0.1/admin", "http://localhost:8000/", "http://10.0.0.5/", "http://169.254.169.254/latest/meta-data",
    "http://[::1]/", "file:///etc/passwd", "ftp://example.com/a", "http://user:pw@example.com/",
])
def test_internal_addresses_are_blocked(url):
    with pytest.raises(CollectError):
        collector.check_public_url(url)


def test_x_post_tags_title_date_and_official(monkeypatch):
    url = "https://x.com/_IUofficial/status/1697434117512052866"
    monkeypatch.setattr(collector, "http_get", fake_web({
        url: ("text/html", og_page(
            image=["https://pbs.twimg.com/media/AAA?format=jpg&name=small", "https://pbs.twimg.com/media/BBB?format=jpg&name=small"],
            title="아이유 on X",
            description="&quot;오늘 콘서트 와주셔서 고마워요 💜 https://t.co/x #아이유 #HEREH&quot;")),
    }))
    result = collector.collect(url)
    data = result.as_dict(["dlwlrma", "_iuofficial"])
    assert data["platform"] == "X"
    assert data["images"] == ["https://pbs.twimg.com/media/AAA?format=jpg&name=orig",
                              "https://pbs.twimg.com/media/BBB?format=jpg&name=orig"]
    assert data["title"] == "오늘 콘서트 와주셔서 고마워요 💜"
    assert data["taken_date"] == "2023-09-01"
    assert data["tags"] == ["X", "@_IUofficial", "공식", "아이유", "HEREH"]


def test_instagram_post_account_from_title(monkeypatch):
    url = "https://www.instagram.com/p/C1a2b3/"
    monkeypatch.setattr(collector, "http_get", fake_web({
        url: ("text/html; charset=utf-8", og_page(
            image="https://scontent.cdninstagram.com/v/t51/123_n.jpg?stp=1",
            title="이지금 (@dlwlrma) • Instagram photos and videos",
            description="🌙 #아이유", published="2024-05-02T10:00:00+0000")),
    }))
    data = collector.collect(url).as_dict(["dlwlrma"])
    assert data["platform"] == "인스타그램"
    assert data["tags"][:3] == ["인스타그램", "@dlwlrma", "공식"]
    assert data["taken_date"] == "2024-05-02"


def test_youtube_uses_hd_thumbnail_and_oembed_title_when_page_fails(monkeypatch):
    oembed = ("https://www.youtube.com/oembed?url=https%3A%2F%2Fwww.youtube.com%2Fwatch%3Fv%3DdQw4w9WgXcQ&format=json")
    monkeypatch.setattr(collector, "http_get", fake_web({
        oembed: ("application/json", '{"title": "[MV] 아이유 - 신곡", "author_name": "이지금 [IU Official]"}'),
    }))
    result = collector.collect("https://youtu.be/dQw4w9WgXcQ?si=abc")
    assert result.platform == "유튜브"
    assert result.images[0] == "https://i.ytimg.com/vi/dQw4w9WgXcQ/maxresdefault.jpg"
    assert result.title == "[MV] 아이유 - 신곡"
    assert result.warnings  # 페이지는 못 읽었다고 알려줌
    assert collector.image_fallbacks(result.images[0])[-1].endswith("hqdefault.jpg")


def test_direct_image_url_and_page_without_images(monkeypatch):
    result = collector.collect("https://pbs.twimg.com/media/ZZZ?format=jpg&name=360x360")
    assert result.images == ["https://pbs.twimg.com/media/ZZZ?format=jpg&name=orig"]

    monkeypatch.setattr(collector, "http_get", fake_web({"https://example.com/a": ("text/html", og_page(title="기사"))}))
    result = collector.collect("https://example.com/a")
    assert result.images == [] and "이미지 주소 복사" in result.warnings[0]


def test_page_error_is_reported(monkeypatch):
    monkeypatch.setattr(collector, "http_get", fake_web({}))
    with pytest.raises(CollectError):
        collector.collect("https://example.com/missing")

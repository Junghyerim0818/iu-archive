"""SNS·웹 게시물 주소에서 사진 후보와 정보(출처, 제목, 날짜, 태그)를 뽑는 반자동 수집기.

관리자가 게시물 주소를 붙여 넣으면
1. 페이지의 표준 미리보기 정보(Open Graph / Twitter Card 메타 태그)를 읽어 사진 후보·제목·날짜를 찾고
2. 주소로 플랫폼(X, 인스타그램, 유튜브 …)과 계정을 알아내 태그를 만든다.
API 키나 로그인 없이 공개된 정보만 읽는다. 로그인이 필요하거나 스크립트로만 그려지는 페이지는
사진을 못 찾을 수 있어서, 관리자가 이미지 주소를 직접 붙여 넣는 방법도 함께 쓴다.

서버가 남의 주소를 대신 여는 기능이라 내부망 접근(SSRF)을 막는다: http(s)만, 공인 IP만, 리디렉션마다 다시 검사.
"""

import ipaddress
import json
import re
import socket
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from html.parser import HTMLParser
from typing import Optional
from urllib.parse import parse_qs, urlencode, urljoin, urlparse, urlunparse

import requests

USER_AGENT = "Mozilla/5.0 (compatible; IUArchiveCollector/1.0; +link-preview)"
TIMEOUT = 8
MAX_REDIRECTS = 4
MAX_PAGE_BYTES = 3 * 1024 * 1024
MAX_IMAGE_BYTES = 25 * 1024 * 1024
MAX_IMAGES = 10
MAX_HASHTAGS = 5

# (주소의 도메인들, 붙일 태그)
PLATFORMS = (
    (("x.com", "twitter.com", "pbs.twimg.com", "fxtwitter.com", "vxtwitter.com"), "X"),
    (("instagram.com", "cdninstagram.com", "fbcdn.net"), "인스타그램"),
    (("youtube.com", "youtu.be", "ytimg.com"), "유튜브"),
    (("weverse.io",), "위버스"),
    (("tiktok.com", "tiktokcdn.com"), "틱톡"),
    (("threads.net", "threads.com"), "스레드"),
    (("facebook.com",), "페이스북"),
    (("blog.naver.com", "m.blog.naver.com", "post.naver.com"), "네이버"),
)
IMAGE_HOSTS = ("pbs.twimg.com", "i.ytimg.com", "cdninstagram.com", "fbcdn.net")
IMAGE_EXT = re.compile(r"\.(jpe?g|png|webp|gif|heic|heif)$", re.I)
HASHTAG = re.compile(r"#([0-9A-Za-z가-힣_]{1,30})")
YOUTUBE_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")
TWITTER_EPOCH_MS = 1288834974657


class CollectError(Exception):
    """사용자에게 그대로 보여줄 수 있는 수집 실패 이유."""


@dataclass
class Collected:
    source_url: str
    platform: Optional[str] = None
    account: Optional[str] = None
    title: Optional[str] = None
    taken_date: Optional[date] = None
    images: list = field(default_factory=list)
    hashtags: list = field(default_factory=list)
    warnings: list = field(default_factory=list)

    def tags(self, official_accounts=()) -> list:
        tags = []
        if self.platform:
            tags.append(self.platform)
        if self.account:
            tags.append("@" + self.account)
            if self.account.lower() in {a.lower().lstrip("@") for a in official_accounts if a}:
                tags.append("공식")
        tags.extend(self.hashtags)
        return list(dict.fromkeys(tags))

    def as_dict(self, official_accounts=()) -> dict:
        return {
            "source_url": self.source_url,
            "platform": self.platform,
            "account": self.account,
            "title": self.title,
            "taken_date": self.taken_date.isoformat() if self.taken_date else None,
            "images": self.images,
            "tags": self.tags(official_accounts),
            "warnings": self.warnings,
        }


# ---------------------------------------------------------------------------
# 주소 판별
# ---------------------------------------------------------------------------


def _host(url: str) -> str:
    return (urlparse(url).hostname or "").lower()


def _host_matches(host: str, domains) -> bool:
    return any(host == d or host.endswith("." + d) for d in domains)


def detect_platform(url: str) -> Optional[str]:
    host = _host(url)
    for domains, name in PLATFORMS:
        if _host_matches(host, domains):
            return name
    return None


def looks_like_image_url(url: str) -> bool:
    parsed = urlparse(url)
    return bool(IMAGE_EXT.search(parsed.path)) or _host_matches(parsed.hostname or "", IMAGE_HOSTS)


def upgrade_image_url(url: str) -> str:
    """같은 사진의 가장 큰 버전 주소로 바꿈 (X: name=orig)."""
    parsed = urlparse(url)
    if (parsed.hostname or "") == "pbs.twimg.com" and parsed.path.startswith("/media/"):
        query = parse_qs(parsed.query)
        fmt = query.get("format", [None])[0]
        path = parsed.path
        match = re.match(r"^(/media/[^.]+)\.(jpg|jpeg|png|webp)$", path)
        if match:  # 예전 형식 /media/ID.jpg
            path, fmt = match.group(1), match.group(2)
        new_query = urlencode({"format": fmt or "jpg", "name": "orig"})
        return urlunparse(parsed._replace(path=path, query=new_query))
    return url


def image_fallbacks(url: str) -> list:
    """다운로드 실패 시 시도할 대체 주소 (유튜브 maxres 썸네일이 없는 영상 등)."""
    if "i.ytimg.com" in url and "maxresdefault" in url:
        return [url.replace("maxresdefault", "sddefault"), url.replace("maxresdefault", "hqdefault")]
    return []


def youtube_id(url: str) -> Optional[str]:
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    candidate = None
    if host == "youtu.be" or host.endswith(".youtu.be"):
        candidate = parsed.path.strip("/").split("/")[0]
    elif _host_matches(host, ("youtube.com",)):
        if parsed.path == "/watch":
            candidate = parse_qs(parsed.query).get("v", [None])[0]
        else:
            match = re.match(r"^/(?:shorts|live|embed)/([^/?#]+)", parsed.path)
            candidate = match.group(1) if match else None
    return candidate if candidate and YOUTUBE_ID.match(candidate) else None


def tweet_info(url: str):
    """X 게시물 주소 → (계정, 게시 날짜). 게시물 번호(snowflake)에 작성 시각이 들어 있다."""
    if detect_platform(url) != "X":
        return None, None
    match = re.match(r"^/([A-Za-z0-9_]{1,15})/status(?:es)?/(\d{5,25})", urlparse(url).path)
    if not match:
        return None, None
    account, status_id = match.group(1), int(match.group(2))
    if account.lower() in {"i", "intent", "home"}:
        account = None
    millis = (status_id >> 22) + TWITTER_EPOCH_MS
    try:
        posted = datetime.fromtimestamp(millis / 1000, tz=timezone.utc).date()
    except (OverflowError, OSError, ValueError):
        posted = None
    if posted and not (date(2006, 1, 1) <= posted <= date.today()):
        posted = None
    return account, posted


def instagram_account(url: str, title: Optional[str]) -> Optional[str]:
    if detect_platform(url) != "인스타그램":
        return None
    parts = [p for p in urlparse(url).path.split("/") if p]
    if len(parts) >= 3 and parts[1] in ("p", "reel", "reels", "tv"):
        return parts[0]
    if len(parts) == 1 and parts[0] not in ("p", "reel", "reels", "explore", "stories"):
        return parts[0]
    match = re.search(r"\(@([A-Za-z0-9._]{1,30})\)", title or "")
    return match.group(1) if match else None


# ---------------------------------------------------------------------------
# 안전한 HTTP
# ---------------------------------------------------------------------------


def check_public_url(url: str) -> None:
    """http(s) 이고 공인 IP 로만 연결되는 주소인지 확인. 아니면 CollectError."""
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise CollectError("http:// 또는 https:// 주소만 가져올 수 있어요.")
    if parsed.username or parsed.password:
        raise CollectError("사용자 정보가 들어 있는 주소는 가져올 수 없어요.")
    try:
        infos = socket.getaddrinfo(parsed.hostname, parsed.port or (443 if parsed.scheme == "https" else 80),
                                   proto=socket.IPPROTO_TCP)
    except socket.gaierror as exc:
        raise CollectError(f"주소를 찾을 수 없어요: {parsed.hostname}") from exc
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if not ip.is_global or ip.is_multicast:
            raise CollectError("내부망 주소는 가져올 수 없어요.")


def safe_get(url: str, max_bytes: int, accept: str = "*/*"):
    """리디렉션마다 주소를 다시 검사하면서 내려받음 → (최종 주소, Content-Type, 바이트)."""
    for _ in range(MAX_REDIRECTS + 1):
        check_public_url(url)
        try:
            resp = requests.get(
                url,
                headers={"User-Agent": USER_AGENT, "Accept": accept, "Accept-Language": "ko,en;q=0.8"},
                timeout=TIMEOUT,
                allow_redirects=False,
                stream=True,
            )
        except requests.RequestException as exc:
            raise CollectError(f"연결하지 못했어요: {exc.__class__.__name__}") from exc
        with resp:
            if resp.is_redirect or resp.status_code in (301, 302, 303, 307, 308):
                location = resp.headers.get("Location")
                if not location:
                    raise CollectError("잘못된 리디렉션이에요.")
                url = urljoin(url, location)
                continue
            if resp.status_code != 200:
                raise CollectError(f"페이지가 응답하지 않아요 (HTTP {resp.status_code}).")
            declared = resp.headers.get("Content-Length")
            if declared and declared.isdigit() and int(declared) > max_bytes:
                raise CollectError("파일이 너무 커요.")
            chunks, total = [], 0
            for chunk in resp.iter_content(64 * 1024):
                total += len(chunk)
                if total > max_bytes:
                    raise CollectError("파일이 너무 커요.")
                chunks.append(chunk)
            return url, resp.headers.get("Content-Type", ""), b"".join(chunks)
    raise CollectError("리디렉션이 너무 많아요.")


# 테스트에서 바꿔 끼울 수 있도록 모듈 변수로 둔다
http_get = safe_get


# ---------------------------------------------------------------------------
# 페이지 읽기
# ---------------------------------------------------------------------------


class _MetaParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.meta = {}  # key → [values]
        self.title = ""
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "meta":
            key = (attrs.get("property") or attrs.get("name") or attrs.get("itemprop") or "").strip().lower()
            content = attrs.get("content")
            if key and content:
                self.meta.setdefault(key, []).append(content.strip())
        elif tag == "title":
            self._in_title = True

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False

    def handle_data(self, data):
        if self._in_title and len(self.title) < 300:
            self.title += data


def parse_meta(html: str) -> _MetaParser:
    parser = _MetaParser()
    try:
        parser.feed(html)
    except Exception:  # 깨진 HTML 이어도 읽은 데까지 사용
        pass
    return parser


def _first(meta: dict, *keys) -> Optional[str]:
    for key in keys:
        values = meta.get(key)
        if values:
            return values[0]
    return None


def _parse_date(value: Optional[str]) -> Optional[date]:
    if not value:
        return None
    match = re.match(r"(\d{4})-(\d{2})-(\d{2})", value.strip())
    if not match:
        return None
    try:
        return date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
    except ValueError:
        return None


def clean_title(text: Optional[str], limit: int = 60) -> Optional[str]:
    """게시물 글 → 행사명 후보: 첫 줄, 링크·해시태그 제거, 길이 제한."""
    if not text:
        return None
    text = re.sub(r"https?://\S+", " ", text)
    text = HASHTAG.sub(" ", text)
    text = text.strip().strip('"“”').strip()
    first_line = next((line.strip() for line in text.splitlines() if line.strip()), "")
    first_line = re.sub(r"\s+", " ", first_line)
    if len(first_line) > limit:
        first_line = first_line[: limit - 1].rstrip() + "…"
    return first_line or None


def collect(url: str) -> Collected:
    """게시물(또는 이미지) 주소 → 사진 후보와 정보."""
    url = (url or "").strip()
    if not url:
        raise CollectError("주소를 넣어 주세요.")
    result = Collected(source_url=url, platform=detect_platform(url))
    result.account, result.taken_date = tweet_info(url)

    if looks_like_image_url(url):
        result.images = [upgrade_image_url(url)]
        return result

    vid = youtube_id(url)
    meta = None
    try:
        final_url, content_type, body = http_get(url, MAX_PAGE_BYTES, "text/html,application/xhtml+xml")
        if content_type.lower().startswith("image/"):
            result.images = [upgrade_image_url(final_url)]
            return result
        meta = parse_meta(body.decode("utf-8", errors="replace"))
    except CollectError as exc:
        if not vid:
            raise
        result.warnings.append(f"페이지를 읽지 못해 기본 정보만 가져왔어요. ({exc})")

    if meta:
        m = meta.meta
        images = m.get("og:image:secure_url", []) + m.get("og:image", []) + m.get("og:image:url", []) \
            + m.get("twitter:image", []) + m.get("twitter:image:src", [])
        result.images = [upgrade_image_url(urljoin(url, i)) for i in images if i.startswith(("http", "/"))]
        title = _first(m, "og:title", "twitter:title") or meta.title.strip()
        description = _first(m, "og:description", "twitter:description", "description")
        # SNS 는 제목이 "OO님의 게시물" 같은 형식이라 본문 첫 줄이 더 쓸모 있음
        if result.platform in ("X", "인스타그램", "스레드", "틱톡") and description:
            result.title = clean_title(description)
        result.title = result.title or clean_title(title)
        result.hashtags = list(dict.fromkeys(HASHTAG.findall(f"{title or ''} {description or ''}")))[:MAX_HASHTAGS]
        result.taken_date = result.taken_date or _parse_date(_first(
            m, "article:published_time", "og:published_time", "datepublished", "uploaddate", "date",
            "article:modified_time"))
        if not result.account:
            result.account = instagram_account(url, title)

    if vid:
        # 유튜브: 고화질 썸네일을 맨 앞에, 제목은 공식 oEmbed 로 보완
        thumb = f"https://i.ytimg.com/vi/{vid}/maxresdefault.jpg"
        result.images = [thumb] + [i for i in result.images if vid not in i]
        if not result.title:
            try:
                _, _, body = http_get(
                    "https://www.youtube.com/oembed?" + urlencode({"url": f"https://www.youtube.com/watch?v={vid}",
                                                                    "format": "json"}),
                    256 * 1024, "application/json")
                data = json.loads(body.decode("utf-8", errors="replace"))
                result.title = clean_title(data.get("title"))
            except (CollectError, ValueError):
                pass

    result.images = list(dict.fromkeys(result.images))[:MAX_IMAGES]
    if not result.images:
        result.warnings.append(
            "이 페이지에서 사진을 찾지 못했어요. 게시물의 사진에서 마우스 오른쪽 → '이미지 주소 복사'로 "
            "아래에 직접 붙여 넣어 주세요.")
    return result


def filename_for(url: str, fmt: str, index: int) -> str:
    stem = re.sub(r"[^A-Za-z0-9_-]+", "", urlparse(url).path.rsplit("/", 1)[-1].rsplit(".", 1)[0])[:40]
    ext = {"jpeg": "jpg"}.get(fmt, fmt)
    return f"{stem or f'image{index + 1}'}.{ext}"

"""한국어/영어 전환.

- 원문(한국어) 문장 자체가 키예요: 템플릿 `{{ _('아카이브 보러가기') }}`, 파이썬 `_("...")`.
- 영어 번역은 translations/en/*.json ({"한국어 원문": "English"}) 을 모두 합쳐서 써요.
- 값 끼워 넣기: `_('{n}장', n=3)` (번역문에도 같은 {n} 을 둬요).
- 언어 고르기 순서: 주소의 ?lang=ko|en → lang 쿠키 → 브라우저 언어(Accept-Language) → 한국어.
"""
from __future__ import annotations

import json
from pathlib import Path
from urllib.parse import quote

from flask import g, has_request_context, request

LANGS = ("ko", "en")
DEFAULT_LANG = "ko"
COOKIE = "lang"
COOKIE_MAX_AGE = 60 * 60 * 24 * 365

TRANSLATIONS_DIR = Path(__file__).resolve().parent / "translations"


def load_translations() -> dict[str, dict[str, str]]:
    table: dict[str, dict[str, str]] = {}
    for lang in LANGS:
        if lang == DEFAULT_LANG:
            continue
        merged: dict[str, str] = {}
        for path in sorted((TRANSLATIONS_DIR / lang).glob("*.json")):
            merged.update(json.loads(path.read_text(encoding="utf-8")))
        table[lang] = merged
    return table


TRANSLATIONS = load_translations()


def _pick_lang() -> tuple[str, str]:
    """(언어, 어디서 정했는지) — 'query' | 'cookie' | 'header' | 'default'."""
    q = request.args.get("lang")
    if q in LANGS:
        return q, "query"
    c = request.cookies.get(COOKIE)
    if c in LANGS:
        return c, "cookie"
    if request.headers.get("Accept-Language"):
        best = request.accept_languages.best_match(LANGS)
        if best:
            return best, "header"
    return DEFAULT_LANG, "default"


def get_lang() -> str:
    if not has_request_context():
        return DEFAULT_LANG
    if "_lang" not in g:
        g._lang, g._lang_source = _pick_lang()
    return g._lang


def gettext(text: str, **values) -> str:
    lang = get_lang()
    if lang != DEFAULT_LANG:
        text = TRANSLATIONS.get(lang, {}).get(text, text)
    return text.format(**values) if values else text


_ = gettext


def format_date(d) -> str:
    """날짜 표시: 한국어 '2024년 05월 01일', 영어 'May 1, 2024'."""
    if not d:
        return ""
    if get_lang() == "en":
        return f"{d:%b} {d.day}, {d.year}"
    return d.strftime("%Y년 %m월 %d일")


def lang_url(lang: str) -> str:
    """지금 보고 있는 페이지를 다른 언어로 여는 주소 (나머지 쿼리는 그대로)."""
    args = request.args.to_dict(flat=False)
    args["lang"] = [lang]
    query = "&".join(f"{quote(k)}={quote(v)}" for k, vs in args.items() for v in vs)
    return f"{request.path}?{query}"


def init_app(app) -> None:
    app.jinja_env.globals["_"] = gettext
    app.jinja_env.globals["get_lang"] = get_lang
    app.jinja_env.globals["lang_url"] = lang_url
    app.jinja_env.globals["format_date"] = format_date

    @app.after_request
    def remember_lang(resp):
        source = g.get("_lang_source")
        if source == "query":
            resp.set_cookie(COOKIE, g._lang, max_age=COOKIE_MAX_AGE, samesite="Lax", secure=request.is_secure)
        if source == "header":
            resp.vary.add("Accept-Language")
        return resp

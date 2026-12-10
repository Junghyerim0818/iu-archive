"""영어 번역 점검: 코드에 쓴 _('...') 원문이 모두 번역 파일에 있고, {값} 자리가 맞는지."""
import re
from pathlib import Path

import i18n

ROOT = Path(__file__).resolve().parent.parent
# 관리자 화면은 한국어만 (관리자 전용)
SOURCES = [p for p in (ROOT / "templates").glob("*.html") if not p.name.startswith("admin_")] + [ROOT / "app.py"]
KEY_RE = re.compile(r"""\b_\(\s*(?:'([^'\\]*)'|"([^"\\]*)")""")
FIELD_RE = re.compile(r"\{(\w+)\}")


def used_keys():
    keys = {}
    for path in SOURCES:
        for m in KEY_RE.finditer(path.read_text(encoding="utf-8")):
            keys.setdefault(m.group(1) if m.group(1) is not None else m.group(2), path.name)
    return keys


def test_every_key_has_english():
    en = i18n.TRANSLATIONS["en"]
    missing = {k: f for k, f in used_keys().items() if k not in en}
    assert not missing, missing


def test_placeholders_match():
    en = i18n.TRANSLATIONS["en"]
    bad = {k: v for k, v in en.items() if set(FIELD_RE.findall(k)) != set(FIELD_RE.findall(v))}
    assert not bad, bad


def test_english_has_no_hangul():
    hangul = re.compile(r"[가-힣]")
    bad = {k: v for k, v in i18n.TRANSLATIONS["en"].items() if hangul.search(v)}
    assert not bad, bad

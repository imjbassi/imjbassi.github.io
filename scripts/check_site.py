#!/usr/bin/env python3
"""Offline checks for the static portfolio site (standard library only).

Checks that:
  * every local href/src in index.html resolves to a committed file;
  * every in-page anchor has a matching id;
  * no third-party font CDN (Google Fonts) is referenced;
  * the stylesheet's braces are balanced;
  * LICENSE and THIRD_PARTY_NOTICES.md exist, every logo is covered by the
    notice, and the footer points at both documents.

External links are counted but never fetched, so the check is deterministic and
does not depend on third-party sites being reachable.

Run from anywhere: python scripts/check_site.py
"""

from __future__ import annotations

import sys
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXTERNAL_PREFIXES = ("http://", "https://", "mailto:", "tel:")
FORBIDDEN_FONT_REFERENCES = (
    "fonts.googleapis.com",
    "fonts.gstatic.com",
    "DM Sans",
    "Manrope",
    "@import",
)
REQUIRED_DOCUMENTS = ("LICENSE", "THIRD_PARTY_NOTICES.md")


class TargetParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.targets: list[tuple[str, str, str]] = []
        self.ids: set[str] = set()

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if attributes.get("id"):
            self.ids.add(attributes["id"])
        for name in ("href", "src"):
            value = attributes.get(name)
            if value:
                self.targets.append((tag, name, value))


def main() -> int:
    html_path = ROOT / "index.html"
    css_path = ROOT / "stylesheet.css"
    html = html_path.read_text(encoding="utf-8")
    css = css_path.read_text(encoding="utf-8")
    errors: list[str] = []

    parser = TargetParser()
    parser.feed(html)
    parser.close()

    local_count = 0
    anchor_count = 0
    external_count = 0
    for tag, attribute, value in parser.targets:
        if value.startswith(EXTERNAL_PREFIXES):
            external_count += 1
            continue
        if value.startswith("#"):
            anchor_count += 1
            anchor = value[1:]
            if anchor and anchor not in parser.ids:
                errors.append(f"anchor #{anchor} on <{tag} {attribute}> has no matching id")
            continue
        target = value.split("#", 1)[0].split("?", 1)[0]
        if not target:
            continue
        local_count += 1
        if not (ROOT / target).exists():
            errors.append(f"missing local target: {value} (from <{tag} {attribute}>)")

    for name, text in (("index.html", html), ("stylesheet.css", css)):
        for needle in FORBIDDEN_FONT_REFERENCES:
            if needle in text:
                errors.append(f"third-party font reference {needle!r} still present in {name}")

    if css.count("{") != css.count("}"):
        errors.append("stylesheet.css has unbalanced braces")

    for document in REQUIRED_DOCUMENTS:
        if not (ROOT / document).is_file():
            errors.append(f"missing required document: {document}")

    notice_path = ROOT / "THIRD_PARTY_NOTICES.md"
    if notice_path.is_file():
        notice = notice_path.read_text(encoding="utf-8")
        for logo in sorted((ROOT / "images" / "logos").glob("*")):
            if logo.name not in notice:
                errors.append(f"logo not covered by THIRD_PARTY_NOTICES.md: images/logos/{logo.name}")

    for marker in ("blob/main/LICENSE", "blob/main/THIRD_PARTY_NOTICES.md", "CC BY 4.0"):
        if marker not in html:
            errors.append(f"footer/license marker missing from index.html: {marker}")

    print(
        f"checked {local_count} local targets, {anchor_count} in-page anchors, "
        f"{external_count} external links (not fetched)"
    )
    if errors:
        print(f"{len(errors)} problem(s):")
        for error in errors:
            print(f"  - {error}")
        return 1
    print("site checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())

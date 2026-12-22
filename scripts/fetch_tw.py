"""Convert Telecommunicatiewet Chapter 7 (wetten.overheid.nl) to Markdown.

Reuse: no copyright on statutes (Auteurswet art. 11); Basis Wetten Bestand licence CC-0 (1.0).
Usage: uv run python scripts/fetch_tw.py  (reuses data/official/OFF-TW.html when present)
"""

import hashlib
import re
import urllib.request
from pathlib import Path

import yaml
from lxml import html

ROOT = Path(__file__).resolve().parents[1]
VERSION_DATE = "2026-08-15"  # "Geldend van 15-08-2026 t/m heden"
URL = f"https://wetten.overheid.nl/BWBR0009950/{VERSION_DATE}"
HTML_FILE = ROOT / "data" / "official" / "OFF-TW.html"
MD_FILE = ROOT / "corpus" / "telecom" / "official" / "OFF-TW.md"
TITLE = "Telecommunicatiewet, hoofdstuk 7 (Gebruikersbelangen)"


def _text(el: html.HtmlElement) -> str:
    return re.sub(r"[\xa0\s]+", " ", " ".join(el.itertext())).strip()


def to_markdown(data: bytes) -> str:
    tree = html.fromstring(data)
    lines = [f"# {TITLE}\n"]
    for art in tree.xpath('//div[@class="artikel"][starts-with(@id, "Hoofdstuk7_Artikel")]'):
        heading = _text(art.xpath(".//h4")[0])
        lines.append(f"\n## {heading}\n")
        paras: list[str] = []
        blocks = art.xpath(
            './/p[not(ancestor::ul[@role="list"])] | .//li[not(ancestor::ul[@role="list"])]'
        )
        for p in blocks:
            if p.tag == "li" and p.xpath(".//p"):
                continue  # its paragraphs are visited on their own
            text = _text(p)
            if not text:
                continue
            nr = p.xpath('./span[contains(@class, "lidnr")]')
            if nr:
                num = _text(nr[0])
                paras.append(f"{num}. {text[len(num) :].strip()}")
            elif paras:
                paras[-1] += " " + text
            else:
                paras.append(text)
        lines.extend(f"{p}\n" for p in paras)
    return "\n".join(lines)


def main() -> None:
    if not HTML_FILE.exists():
        req = urllib.request.Request(URL, headers={"User-Agent": "KnowledgeOps/0.1.0"})
        with urllib.request.urlopen(req, timeout=60) as resp:
            HTML_FILE.write_bytes(resp.read())
    data = HTML_FILE.read_bytes()
    front = {
        "doc_id": "OFF-TW",
        "version": VERSION_DATE,
        "content_label": "OFFICIAL",
        "sector": "telecom",
        "language": "nl",
        "effective_from": VERSION_DATE,
        "effective_to": None,
        "allowed_roles": [],
        "title": TITLE,
        "source_url": URL,
        "bwb_id": "BWBR0009950",
        "retrieved_on": "2026-10-30",
    }
    MD_FILE.parent.mkdir(parents=True, exist_ok=True)
    MD_FILE.write_text(
        f"---\n{yaml.dump(front, sort_keys=False, allow_unicode=True)}---\n\n{to_markdown(data)}",
        encoding="utf-8",
    )
    print(f"Wrote {MD_FILE.relative_to(ROOT)} sha256={hashlib.sha256(data).hexdigest()[:12]}")


if __name__ == "__main__":
    main()

"""Fetch and convert EUR-Lex official texts to Markdown.

Usage: uv run python scripts/fetch_official.py [banking|telecom|insurance ...]
A sector's HTML already in data/official/ is reused, so a re-run converts offline.
"""

import hashlib
import re
import sys
import urllib.request
from datetime import date
from pathlib import Path

import yaml
from lxml import html

ROOT = Path(__file__).resolve().parents[1]
DATA_OFFICIAL = ROOT / "data" / "official"
RETRIEVED_ON = {
    "banking": date(2026, 10, 29),
    "telecom": date(2026, 10, 30),
    "insurance": date(2026, 10, 30),
}

SOURCES_TO_FETCH: list[dict[str, str | None]] = [
    {
        "sector": "banking",
        "doc_id": "OFF-DORA",
        "celex": "32022R2554",
        "title": "Regulation (EU) 2022/2554 on digital operational resilience for the financial sector (DORA)",
        "version": "2022",
        "effective_from": "2023-01-16",
        "effective_to": None,
        "source_url": "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32022R2554",
    },
    {
        "sector": "banking",
        "doc_id": "OFF-GDPR",
        "celex": "32016R0679",
        "title": "Regulation (EU) 2016/679 (General Data Protection Regulation)",
        "version": "2016",
        "effective_from": "2016-05-24",
        "effective_to": None,
        "source_url": "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32016R0679",
    },
    {
        "sector": "banking",
        "doc_id": "OFF-AIACT",
        "celex": "32024R1689",
        "title": "Regulation (EU) 2024/1689 laying down harmonised rules on artificial intelligence (Artificial Intelligence Act)",
        "version": "2024",
        "effective_from": "2024-08-01",
        "effective_to": None,
        "source_url": "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32024R1689",
    },
    {
        "sector": "banking",
        "doc_id": "OFF-AIOMNIBUS",
        "celex": "32026R1744",
        "title": "Regulation (EU) 2026/1744 amending Regulations (EU) 2024/1689, (EU) 2018/1139 and (EU) 2023/1230 (Digital Omnibus on AI)",
        "version": "2026",
        "effective_from": "2026-07-27",
        "effective_to": None,
        "source_url": "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32026R1744",
    },
]

# Telecom and insurance. Dates verified on the official texts (2026-10-30).
SOURCES_TO_FETCH += [
    {
        "sector": "telecom",
        "doc_id": "OFF-EECC",
        "celex": "32018L1972",
        "title": "Directive (EU) 2018/1972 establishing the European Electronic Communications Code",
        "version": "2018",
        "effective_from": "2018-12-20",  # Art. 126: third day after OJ L 321, 17.12.2018
        "applies_from": "2020-12-21",  # Art. 124
        "effective_to": None,
        "source_url": "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32018L1972",
    },
    {
        "sector": "telecom",
        "doc_id": "OFF-ROAM",
        "celex": "32022R0612",
        "title": "Regulation (EU) 2022/612 on roaming on public mobile communications networks",
        "version": "2022",
        "effective_from": "2022-07-01",  # Art. 21
        "effective_to": "2032-07-01",  # expires 30 June 2032 (Art. 21); end is exclusive
        "source_url": "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32022R0612",
    },
    {
        "sector": "insurance",
        "doc_id": "OFF-IDD",
        "celex": "32016L0097",
        "title": "Directive (EU) 2016/97 on insurance distribution (IDD)",
        "version": "2016",
        "effective_from": "2016-02-22",  # Art. 45: 20th day after OJ L 26, 2.2.2016
        "effective_to": None,
        "source_url": "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32016L0097",
    },
    {
        "sector": "insurance",
        "doc_id": "OFF-IDD-AMD",
        "celex": "32018L0411",
        "title": "Directive (EU) 2018/411 amending Directive (EU) 2016/97 as regards the date of "
        "application of Member States' transposition measures",
        "version": "2018",
        "effective_from": "2018-03-19",  # in force on publication, OJ L 76, 19.3.2018
        "applies_from": "2018-02-23",  # applies retroactively
        "effective_to": None,
        "source_url": "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32018L0411",
    },
    {
        "sector": "insurance",
        "doc_id": "OFF-SOLV2-AMD",
        "celex": "32025L0002",
        "title": "Directive (EU) 2025/2 amending Directive 2009/138/EC (Solvency II)",
        "version": "2025",
        "effective_from": "2025-01-28",  # Art. 5: 20th day after OJ L, 8.1.2025
        "applies_from": "2027-01-30",  # Art. 4
        "effective_to": None,
        "source_url": "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32025L0002",
    },
]


def clean_text(text: str) -> str:
    """Normalize whitespace and non-breaking spaces."""
    return re.sub(r"[\xa0\s]+", " ", text).strip()


def html_to_markdown(html_bytes: bytes, title: str) -> str:
    """Convert EUR-Lex HTML into structured Markdown."""
    tree = html.fromstring(html_bytes)
    lines: list[str] = [f"# {title}\n"]

    # Locate articles
    articles = tree.xpath('//div[starts-with(@id, "art_")]')
    if not articles:
        # Fallback to any article headers
        articles = tree.xpath('//div[contains(@class, "eli-subdivision")]')

    for art in articles:
        art_id = art.get("id", "")
        if not art_id.startswith("art_"):
            continue

        # Only the article's own title: an amending act quotes whole new articles, and their
        # titles must not pile up in this article's heading.
        ti = clean_text(" ".join(art.xpath('(.//p[contains(@class, "oj-ti-art")])[1]/text()')))
        sti = clean_text(" ".join(art.xpath('(.//p[contains(@class, "oj-sti-art")])[1]/text()')))

        if not ti:
            continue

        header = f"## {ti}"
        if sti:
            header += f" {sti}"
        lines.append(f"\n{header}\n")

        # Extract paragraphs inside article
        # Walk through children or paragraphs
        p_elements = art.xpath('.//p[contains(@class, "oj-normal")]')
        current_num: str | None = None
        current_text_parts: list[str] = []

        def flush_p() -> None:
            nonlocal current_num, current_text_parts
            if not current_text_parts:
                return
            full_p = clean_text(" ".join(current_text_parts))
            if full_p:
                if current_num:
                    lines.append(f"{current_num}. {full_p}\n")
                else:
                    lines.append(f"{full_p}\n")
            current_num = None
            current_text_parts = []

        for p in p_elements:
            raw_p = clean_text(" ".join(p.itertext()))
            if not raw_p:
                continue

            # Check if this paragraph starts with a number like "1. ", "2. ", "8. "
            m_num = re.match(r"^(\d+)\.\s*(.*)", raw_p)
            if m_num:
                flush_p()
                current_num = m_num.group(1)
                remainder = m_num.group(2)
                if remainder:
                    current_text_parts.append(remainder)
            else:
                # Sub-paragraph or point like (a), (b)
                current_text_parts.append(raw_p)

        flush_p()

    # Locate annexes
    annexes = tree.xpath('//div[starts-with(@id, "anx_")]')
    for anx in annexes:
        ti_parts = [
            clean_text(t)
            for t in anx.xpath('.//p[contains(@class, "oj-doc-ti")]/text()')
            if clean_text(t)
        ]
        if not ti_parts:
            continue
        header = f"## {' '.join(ti_parts)}"
        lines.append(f"\n{header}\n")

        p_elements = anx.xpath('.//p[contains(@class, "oj-normal")]')
        current_num = None
        current_text_parts = []

        def flush_anx_p() -> None:
            nonlocal current_num, current_text_parts
            if not current_text_parts:
                return
            full_p = clean_text(" ".join(current_text_parts))
            if full_p:
                if current_num:
                    lines.append(f"{current_num}. {full_p}\n")
                else:
                    lines.append(f"{full_p}\n")
            current_num = None
            current_text_parts = []

        for p in p_elements:
            raw_p = clean_text(" ".join(p.itertext()))
            if not raw_p:
                continue
            m_num = re.match(r"^(\d+)\.\s*(.*)", raw_p)
            if m_num:
                flush_anx_p()
                current_num = m_num.group(1)
                remainder = m_num.group(2)
                if remainder:
                    current_text_parts.append(remainder)
            else:
                current_text_parts.append(raw_p)

        flush_anx_p()

    return "\n".join(lines)


def fetch_html(celex: str, html_file: Path) -> bytes:
    if html_file.exists():
        return html_file.read_bytes()
    req = urllib.request.Request(
        f"http://publications.europa.eu/resource/celex/{celex}",
        headers={
            "Accept": "application/xhtml+xml,text/html",
            "Accept-Language": "en",
            "User-Agent": "KnowledgeOps/0.1.0",
        },
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        data: bytes = resp.read()
    html_file.write_bytes(data)
    return data


def main(sectors: list[str]) -> None:
    DATA_OFFICIAL.mkdir(parents=True, exist_ok=True)
    for sector in sectors:
        out_dir = ROOT / "corpus" / sector / "official"
        out_dir.mkdir(parents=True, exist_ok=True)
        retrieved_on = RETRIEVED_ON[sector]
        manifest_entries = []
        for src in (s for s in SOURCES_TO_FETCH if s["sector"] == sector):
            doc_id, celex = str(src["doc_id"]), str(src["celex"])
            html_file = DATA_OFFICIAL / f"{doc_id}.html"
            md_file = out_dir / f"{doc_id}.md"
            try:
                data = fetch_html(celex, html_file)
            except Exception as e:
                print(f"Download {celex} HTML manually to data/official/ (error: {e})")
                continue
            sha256_hash = hashlib.sha256(data).hexdigest()
            front_matter = {
                "doc_id": doc_id,
                "version": src["version"],
                "content_label": "OFFICIAL",
                "sector": sector,
                "language": "en",
                "effective_from": src["effective_from"],
                **({"applies_from": src["applies_from"]} if src.get("applies_from") else {}),
                "effective_to": src["effective_to"],
                "allowed_roles": [],
                "title": src["title"],
                "source_url": src["source_url"],
                "celex": celex,
                "retrieved_on": str(retrieved_on),
            }
            md_body = html_to_markdown(data, str(src["title"]))
            front_yaml = yaml.dump(front_matter, sort_keys=False)
            md_file.write_text(f"---\n{front_yaml}---\n\n{md_body}", encoding="utf-8")
            print(f"Wrote {md_file.relative_to(ROOT)} ({len(data)} bytes, {sha256_hash[:12]})")
            manifest_entries.append(
                {
                    "doc_id": doc_id,
                    "celex": celex,
                    "sha256": sha256_hash,
                    "retrieved_on": str(retrieved_on),
                    "html_file": str(html_file.relative_to(ROOT)),
                    "markdown_file": str(md_file.relative_to(ROOT)),
                }
            )
        if sector != "banking":  # banking's manifest also lists the hand-made AI Act v2 entry
            manifest = out_dir / "MANIFEST.yaml"
            manifest.write_text(yaml.dump({"sources": manifest_entries}, sort_keys=False))


if __name__ == "__main__":
    main(sys.argv[1:] or ["telecom", "insurance"])

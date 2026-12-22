"""Telecom signature: exact identifiers and freshness."""

from datetime import datetime

from knowledgeops.sectors.telecom.identifiers import extract_identifiers, latest_per_key


def test_extracts_product_codes_and_legal_refs() -> None:
    text = (
        "Price of pt-fib-1000 and PT-MOB-20GB changed; see EECC Art. 105(3) "
        "and Telecommunicatiewet artikel 7.2ab lid 1. Not a code: PT-2026."
    )
    assert extract_identifiers(text) == [
        "PT-FIB-1000",
        "PT-MOB-20GB",
        "art. 105(3)",
        "art. 7.2ab(1)",
    ]


def test_identifiers_deduplicated_in_first_seen_order() -> None:
    assert extract_identifiers("PT-MOB-20GB, PT-FIB-1000, pt-mob-20gb") == [
        "PT-MOB-20GB",
        "PT-FIB-1000",
    ]


BULLETINS = [
    {"id": "b1", "incident": "INC-77", "published": datetime(2026, 10, 1, 9, 0)},
    {"id": "b2", "incident": "INC-77", "published": datetime(2026, 10, 1, 14, 30)},
    {"id": "b3", "incident": "INC-80", "published": datetime(2026, 10, 2, 8, 0)},
    {"id": "b4", "incident": "INC-77", "published": datetime(2026, 10, 3, 7, 0)},
]


def test_latest_bulletin_per_incident_as_of() -> None:
    def ids(as_of: datetime) -> list[str]:
        return [b["id"] for b in latest_per_key(BULLETINS, "incident", "published", as_of)]

    assert ids(datetime(2026, 10, 1, 12, 0)) == ["b1"]
    assert ids(datetime(2026, 10, 2, 12, 0)) == ["b2", "b3"]
    assert ids(datetime(2026, 10, 1, 14, 30)) == ["b2"]  # as_of inclusive
    assert ids(datetime(2026, 10, 5)) == ["b4", "b3"]  # one per incident, sorted by incident key
    assert ids(datetime(2026, 9, 1)) == []


def test_latest_per_key_ignores_input_order() -> None:
    shuffled = [BULLETINS[2], BULLETINS[3], BULLETINS[0], BULLETINS[1]]
    out = latest_per_key(shuffled, "incident", "published", datetime(2026, 10, 5))
    assert [b["id"] for b in out] == ["b4", "b3"]

"""Coverage decided by code for insurance questions.

The topic comes from the highest-ranked retrieved chunk that carries a clause tag. The decision
uses every clause on that topic in the database, not only the retrieved ones, so a retrieval
miss cannot flip it. The postcode area comes only from the structured request context.
"""

from dataclasses import dataclass, field
from datetime import date

import psycopg

from knowledgeops.retrieval.retriever import RetrievedChunk
from knowledgeops.sectors.insurance.precedence import Clause, Decision, in_force, resolve_coverage

TOPIC_NL = {
    "flood": "overstroming",
    "fire": "brand",
    "burglary": "inbraak",
    "storm": "storm",
    "wear": "slijtage",
    "intent": "opzet",
}


# Words that name a topic in a question (EN/NL). Cover is decided only for a topic the question
# names: "what are the main exclusions?" is not a question about fire.
TOPIC_TERMS = {
    "flood": ("flood", "overstroming"),
    "fire": ("fire", "smoke", "explosion", "brand", "rook", "ontploffing"),
    "burglary": ("burglary", "theft", "inbraak", "diefstal"),
    "storm": ("storm", "wind"),
    "wear": ("wear", "deterioration", "slijtage"),
    "intent": ("intentional", "deliberate", "opzet"),
}


def topic_named(topic: str, question: str) -> bool:
    q = question.lower()
    return any(term in q for term in TOPIC_TERMS.get(topic, (topic,)))


@dataclass
class CoverageResult:
    topic: str
    decision: Decision
    needs_area: bool
    chunk_ids: dict[str, list[str]] = field(default_factory=dict)  # clause_id -> its chunks
    overridden_chunks: set[str] = field(default_factory=set)

    def as_response(self) -> dict[str, object]:
        return {
            "topic": self.topic,
            "effect": self.decision.effect,
            "decided_by": self.decision.decided_by,
            "overridden": list(self.decision.overridden),
        }


def decide_coverage(
    conn: psycopg.Connection,
    retrieved: list[RetrievedChunk],
    *,
    question: str,
    as_of: date,
    area: str | None,
    policy_id: str | None,
) -> CoverageResult | None:
    """None unless a retrieved chunk carries a clause tag on a topic the question names."""
    ids = [c.chunk_id for c in retrieved]
    if not ids:
        return None
    tagged: dict[str, str] = dict(
        conn.execute(
            "SELECT chunk_id, topic FROM clauses WHERE chunk_id = ANY(%s)", (ids,)
        ).fetchall()
    )
    topic = next(
        (tagged[cid] for cid in ids if cid in tagged and topic_named(tagged[cid], question)), None
    )
    if topic is None:
        return None

    rows = conn.execute(
        """SELECT cl.clause_id, v.kind, v.precedence, cl.effect, v.effective_from,
                  v.effective_to, v.scope, cl.chunk_id, cl.version_id
           FROM clauses cl
           JOIN document_versions v ON cl.version_id = v.version_id
           JOIN documents d ON v.doc_id = d.doc_id
           WHERE cl.topic = %s AND d.sector = 'insurance'
             AND (%s::text IS NULL OR v.policy IS NULL OR v.policy = %s)
           ORDER BY cl.clause_id, cl.chunk_id""",
        (topic, policy_id, policy_id),
    ).fetchall()
    clauses: dict[str, Clause] = {}
    chunk_ids: dict[str, list[str]] = {}
    versions: dict[str, set[int]] = {}
    for cid, kind, prec, effect, start, end, scope, chunk_id, version_id in rows:
        # A clause in EN and NL is one clause; its chunks are kept for citation.
        clauses.setdefault(
            cid,
            Clause(
                cid,
                kind or "",
                prec,
                topic,
                effect,
                start,
                end,
                frozenset(scope) if scope else None,
            ),
        )
        chunk_ids.setdefault(cid, []).append(chunk_id)
        versions.setdefault(cid, set()).add(version_id)

    live = [c for c in clauses.values() if in_force(c, as_of)]
    needs_area = area is None and any(c.scope is not None for c in live)
    decision = (
        Decision("unknown", None, [])
        if needs_area
        else resolve_coverage(clauses.values(), topic, as_of, area)
    )

    # Chunks that only speak for overridden clauses: the clause chunk itself, and every chunk of
    # a document whose clauses (any topic) are all overridden here (an endorsement like E-12).
    overridden = set(decision.overridden)
    overridden_chunks = {ch for cid in overridden for ch in chunk_ids[cid]}
    override_versions = {v for cid in overridden for v in versions[cid]}
    if override_versions:
        for _version_id, all_clauses, all_chunks in conn.execute(
            """SELECT v.version_id,
                      (SELECT array_agg(clause_id) FROM clauses WHERE version_id = v.version_id),
                      (SELECT array_agg(chunk_id) FROM chunks WHERE version_id = v.version_id)
               FROM document_versions v WHERE v.version_id = ANY(%s)""",
            (list(override_versions),),
        ).fetchall():
            if set(all_clauses or []) <= overridden:
                overridden_chunks.update(all_chunks or [])
    return CoverageResult(topic, decision, needs_area, chunk_ids, overridden_chunks)


def coverage_sentence(result: CoverageResult, lang: str, as_of: date, area: str | None) -> str:
    """One sentence stating the code's decision, in the question's language."""
    d = result.decision
    rest = ", ".join(d.overridden)
    if lang == "nl":
        topic = TOPIC_NL.get(result.topic, result.topic)
        effect = "gedekt" if d.effect == "covered" else "niet gedekt"
        where = f" voor postcodegebied {area}" if area else ""
        text = (
            f"Schade door {topic} is op {as_of.isoformat()}{where} {effect} "
            f"volgens clausule {d.decided_by}"
        )
        return text + (f"; deze gaat voor {rest}." if rest else ".")
    effect = "covered" if d.effect == "covered" else "not covered"
    where = f" for postcode area {area}" if area else ""
    text = (
        f"{result.topic.capitalize()} damage is {effect} on {as_of.isoformat()}{where} "
        f"under clause {d.decided_by}"
    )
    return text + (f", which overrides {rest}." if rest else ".")

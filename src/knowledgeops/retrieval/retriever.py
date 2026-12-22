"""Hybrid retrieval with SQL security filters, iterative HNSW scan, and RRF fusion.

Follows ADR-0002 (PostgreSQL + pgvector) and ADR-0003 (RRF hybrid search).
"""

import logging
import math
import re
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Literal

import psycopg

from knowledgeops.config import Settings, get_settings
from knowledgeops.core.language import detect_language
from knowledgeops.providers.base import EmbeddingProvider
from knowledgeops.providers.registry import get_embedder
from knowledgeops.retrieval.fusion import rrf_fuse

logger = logging.getLogger(__name__)


@dataclass
class RetrievedChunk:
    chunk_id: str
    doc_id: str
    version: str
    heading_path: tuple[str, ...]
    content: str
    score: float
    authority: str
    page: int | None
    allowed_roles: tuple[str, ...]
    effective_from: date
    effective_to: date | None
    similarity_score: float = 0.0
    applies_from: date | None = None
    incident: str | None = None  # Telecom bulletins
    published: datetime | None = None


def retrieve(
    query: str,
    as_of: date | None = None,
    user_roles: list[str] | None = None,
    sector: str = "banking",
    top_k: int = 8,
    candidate_k: int = 20,
    embedder: EmbeddingProvider | None = None,
    settings: Settings | None = None,
    mode: Literal["hybrid", "vector_only", "keyword_only"] = "hybrid",
    apply_as_of: bool = True,
    identifiers: list[str] | None = None,
) -> list[RetrievedChunk]:
    """Retrieve relevant chunks using hybrid vector + keyword search with security filters.

    Supports vector_only, keyword_only, and hybrid RRF modes. `identifiers` (exact
    codes such as PT-FIB-1000) add a third ranked list of chunks containing them.
    """
    settings = settings or get_settings()
    user_roles = user_roles if user_roles is not None else ["employee"]
    if embedder is None and mode in ("hybrid", "vector_only"):
        embedder = get_embedder(settings)

    # 1. Detect language
    lang = detect_language(query)

    # 2. Build filters
    role_filter = "(v.allowed_roles = '{}' OR v.allowed_roles && %s)"
    if apply_as_of and as_of is not None:
        date_filter = "(v.effective_from <= %s AND (v.effective_to IS NULL OR v.effective_to > %s))"
        date_params: tuple[Any, ...] = (as_of, as_of)
    else:
        date_filter = "(1 = 1)"
        date_params = ()

    chunk_dict: dict[str, dict[str, Any]] = {}
    vec_ranked: list[str] = []
    kw_ranked: list[str] = []

    with psycopg.connect(settings.database_url) as conn:
        # Enable pgvector iterative scan and set ef_search
        conn.execute("SET LOCAL hnsw.iterative_scan = 'relaxed_order';")
        conn.execute("SET LOCAL hnsw.ef_search = 100;")

        # Vector search query
        if mode in ("hybrid", "vector_only"):
            assert embedder is not None
            query_vec = embedder.embed([query])[0]
            vec_str = f"[{','.join(str(x) for x in query_vec)}]"

            vec_sql = f"""
                SELECT c.chunk_id,
                       (1 - (c.embedding <=> %s::vector)) as score,
                       d.doc_id, v.version_label, c.heading_path, c.content,
                       d.authority::text, c.page, v.allowed_roles, v.effective_from, v.effective_to,
                       v.applies_from, v.incident, v.published
                FROM chunks c
                JOIN document_versions v ON c.version_id = v.version_id
                JOIN documents d ON v.doc_id = d.doc_id
                WHERE d.sector = %s
                  AND {role_filter}
                  AND {date_filter}
                  AND c.embedding IS NOT NULL
                ORDER BY c.embedding <=> %s::vector
                LIMIT %s
            """  # noqa: S608
            vec_params = (vec_str, sector, user_roles, *date_params, vec_str, candidate_k)
            vec_cur = conn.execute(vec_sql, vec_params)
            for r in vec_cur.fetchall():
                cid = r[0]
                vec_ranked.append(cid)
                chunk_dict[cid] = {
                    "chunk_id": cid,
                    "vec_score": float(r[1]),
                    "doc_id": r[2],
                    "version": r[3],
                    "heading_path": tuple(r[4]) if r[4] else (),
                    "content": r[5],
                    "authority": r[6],
                    "page": r[7],
                    "allowed_roles": tuple(r[8]) if r[8] else (),
                    "effective_from": r[9],
                    "effective_to": r[10],
                    "applies_from": r[11],
                    "incident": r[12],
                    "published": r[13],
                }

        # Keyword search.
        # ts_rank_cd has no notion of rare words, so two common words side by side ("Polder Bank",
        # in almost every internal document) outranked the one word that identifies the passage.
        # Each matched term now scores ln((N + 1) / (df + 0.5)), where df counts the sector's
        # documents containing it; ts_rank_cd only breaks ties.
        if mode in ("hybrid", "keyword_only"):
            dict_name = "dutch" if lang == "nl" else "english"
            tsv_col = "tsv_nl" if lang == "nl" else "tsv_en"
            try:
                kw_ranked = _keyword_ranked(
                    conn,
                    query,
                    dict_name,
                    tsv_col,
                    sector,
                    role_filter,
                    date_filter,
                    (user_roles, *date_params),
                    candidate_k,
                    chunk_dict,
                )
            except psycopg.Error:
                logger.warning("keyword search failed; hybrid falls back to vector only")
                kw_ranked = []

        # Identifier boost: chunks containing an exact code, same filters,
        # matched as a bound parameter (never spliced into SQL).
        id_ranked: list[str] = []
        if identifiers and mode == "hybrid":
            id_ranked = _identifier_ranked(
                conn,
                identifiers,
                sector,
                role_filter,
                date_filter,
                (user_roles, *date_params),
                candidate_k,
                chunk_dict,
            )

        # 3. Fuse rankings based on mode
        if mode == "vector_only":
            fused = [(cid, 1.0 / (60 + idx + 1)) for idx, cid in enumerate(vec_ranked)]
        elif mode == "keyword_only":
            fused = [(cid, 1.0 / (60 + idx + 1)) for idx, cid in enumerate(kw_ranked)]
        else:
            rankings = []
            if vec_ranked:
                rankings.append(vec_ranked)
            if kw_ranked:
                rankings.append(kw_ranked)
            if id_ranked:
                rankings.append(id_ranked)
            fused = rrf_fuse(rankings, k=60)

        # 4. Construct final list
        results: list[RetrievedChunk] = []
        for cid, score in fused[:top_k]:
            data = chunk_dict[cid]
            results.append(
                RetrievedChunk(
                    chunk_id=cid,
                    doc_id=data["doc_id"],
                    version=data["version"],
                    heading_path=data["heading_path"],
                    content=data["content"],
                    score=score,
                    authority=data["authority"],
                    page=data["page"],
                    allowed_roles=data["allowed_roles"],
                    effective_from=data["effective_from"],
                    effective_to=data["effective_to"],
                    similarity_score=data["vec_score"],
                    applies_from=data.get("applies_from"),
                    incident=data.get("incident"),
                    published=data.get("published"),
                )
            )

        return results


def _keyword_ranked(
    conn: psycopg.Connection[Any],
    query: str,
    dict_name: str,
    tsv_col: str,
    sector: str,
    role_filter: str,
    date_filter: str,
    filter_params: tuple[Any, ...],
    candidate_k: int,
    chunk_dict: dict[str, dict[str, Any]],
) -> list[str]:
    """Keyword candidates ranked by the summed document-level IDF of the matched query terms."""
    lexemes = [
        r[0]
        for r in conn.execute(
            "SELECT DISTINCT unnest(tsvector_to_array(to_tsvector(%s::regconfig, %s)))",
            (dict_name, query),
        ).fetchall()
    ]
    if not lexemes:
        return []
    row = conn.execute("SELECT count(*) FROM documents WHERE sector = %s", (sector,)).fetchone()
    n_docs = int(row[0]) if row else 0
    terms: list[tuple[str, float]] = []
    for lexeme in sorted(lexemes):
        quoted = "'" + lexeme.replace("'", "''") + "'"  # a quoted lexeme is taken literally
        df_row = conn.execute(
            f"""SELECT count(DISTINCT v.doc_id) FROM chunks c
                JOIN document_versions v ON c.version_id = v.version_id
                JOIN documents d ON v.doc_id = d.doc_id
                WHERE d.sector = %s AND c.{tsv_col} @@ %s::tsquery""",  # noqa: S608
            (sector, quoted),
        ).fetchone()
        df = int(df_row[0]) if df_row else 0
        if df:
            terms.append((quoted, math.log((n_docs + 1) / (df + 0.5))))
    if not terms:
        return []

    score_sql = " + ".join(f"(c.{tsv_col} @@ %s::tsquery)::int * %s" for _ in terms)
    any_query = " | ".join(q for q, _ in terms)
    sql = f"""
        SELECT c.chunk_id, ({score_sql}) AS score,
               d.doc_id, v.version_label, c.heading_path, c.content,
               d.authority::text, c.page, v.allowed_roles, v.effective_from, v.effective_to,
               v.applies_from, v.incident, v.published
        FROM chunks c
        JOIN document_versions v ON c.version_id = v.version_id
        JOIN documents d ON v.doc_id = d.doc_id
        WHERE d.sector = %s
          AND {role_filter}
          AND {date_filter}
          AND c.{tsv_col} @@ %s::tsquery
        ORDER BY score DESC, ts_rank_cd(c.{tsv_col}, %s::tsquery, 1|32) DESC, c.chunk_id
        LIMIT %s
    """  # noqa: S608
    params = (
        *(x for q, w in terms for x in (q, w)),
        sector,
        *filter_params,
        any_query,
        any_query,
        candidate_k,
    )
    ranked: list[str] = []
    for r in conn.execute(sql, params).fetchall():
        cid = r[0]
        ranked.append(cid)
        if cid not in chunk_dict:
            chunk_dict[cid] = {
                "chunk_id": cid,
                "vec_score": 0.0,
                "doc_id": r[2],
                "version": r[3],
                "heading_path": tuple(r[4]) if r[4] else (),
                "content": r[5],
                "authority": r[6],
                "page": r[7],
                "allowed_roles": tuple(r[8]) if r[8] else (),
                "effective_from": r[9],
                "effective_to": r[10],
                "applies_from": r[11],
                "incident": r[12],
                "published": r[13],
            }
    return ranked


_COLUMNS = """c.chunk_id, d.doc_id, v.version_label, c.heading_path, c.content,
       d.authority::text, c.page, v.allowed_roles, v.effective_from, v.effective_to,
       v.applies_from, v.incident, v.published"""


def _to_chunk(r: Any, score: float = 0.0) -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=r[0],
        doc_id=r[1],
        version=r[2],
        heading_path=tuple(r[3]) if r[3] else (),
        content=r[4],
        score=score,
        authority=r[5],
        page=r[6],
        allowed_roles=tuple(r[7]) if r[7] else (),
        effective_from=r[8],
        effective_to=r[9],
        applies_from=r[10],
        incident=r[11],
        published=r[12],
    )


def _identifier_ranked(
    conn: psycopg.Connection[Any],
    identifiers: list[str],
    sector: str,
    role_filter: str,
    date_filter: str,
    filter_params: tuple[Any, ...],
    candidate_k: int,
    chunk_dict: dict[str, dict[str, Any]],
) -> list[str]:
    """Chunks containing any identifier, most identifiers first, then shortest chunk."""
    # Wildcards are stripped, so an identifier can only ever match itself.
    patterns = ["%" + re.sub(r"[%_\\]", "", i) + "%" for i in identifiers]
    sql = f"""
        SELECT {_COLUMNS},
               (SELECT count(*) FROM unnest(%s::text[]) p WHERE c.content ILIKE p) AS hits
        FROM chunks c
        JOIN document_versions v ON c.version_id = v.version_id
        JOIN documents d ON v.doc_id = d.doc_id
        WHERE d.sector = %s
          AND {role_filter}
          AND {date_filter}
          AND c.content ILIKE ANY(%s::text[])
        ORDER BY hits DESC, length(c.content), c.chunk_id
        LIMIT %s
    """  # noqa: S608
    ranked: list[str] = []
    for r in conn.execute(sql, (patterns, sector, *filter_params, patterns, candidate_k)):
        ch = _to_chunk(r)
        ranked.append(ch.chunk_id)
        chunk_dict.setdefault(
            ch.chunk_id,
            {
                "chunk_id": ch.chunk_id,
                "vec_score": 0.0,
                "doc_id": ch.doc_id,
                "version": ch.version,
                "heading_path": ch.heading_path,
                "content": ch.content,
                "authority": ch.authority,
                "page": ch.page,
                "allowed_roles": ch.allowed_roles,
                "effective_from": ch.effective_from,
                "effective_to": ch.effective_to,
                "applies_from": ch.applies_from,
                "incident": ch.incident,
                "published": ch.published,
            },
        )
    return ranked


def fetch_chunks(
    chunk_ids: list[str],
    *,
    sector: str,
    user_roles: list[str],
    as_of: date,
    settings: Settings | None = None,
) -> list[RetrievedChunk]:
    """Named chunks under the same sector, role and date filters as retrieval."""
    if not chunk_ids:
        return []
    settings = settings or get_settings()
    sql = f"""
        SELECT {_COLUMNS}
        FROM chunks c
        JOIN document_versions v ON c.version_id = v.version_id
        JOIN documents d ON v.doc_id = d.doc_id
        WHERE c.chunk_id = ANY(%s)
          AND d.sector = %s
          AND (v.allowed_roles = '{{}}' OR v.allowed_roles && %s)
          AND v.effective_from <= %s AND (v.effective_to IS NULL OR v.effective_to > %s)
        ORDER BY c.chunk_id
    """  # noqa: S608
    with psycopg.connect(settings.database_url) as conn:
        rows = conn.execute(sql, (chunk_ids, sector, user_roles, as_of, as_of)).fetchall()
    return [_to_chunk(r) for r in rows]


def latest_bulletin_chunks(
    *, sector: str, user_roles: list[str], as_of: date, settings: Settings | None = None
) -> list[RetrievedChunk]:
    """All visible, in-force chunks of documents that carry an `incident`."""
    settings = settings or get_settings()
    sql = f"""
        SELECT {_COLUMNS}
        FROM chunks c
        JOIN document_versions v ON c.version_id = v.version_id
        JOIN documents d ON v.doc_id = d.doc_id
        WHERE v.incident IS NOT NULL
          AND d.sector = %s
          AND (v.allowed_roles = '{{}}' OR v.allowed_roles && %s)
          AND v.effective_from <= %s AND (v.effective_to IS NULL OR v.effective_to > %s)
        ORDER BY c.chunk_id
    """  # noqa: S608
    with psycopg.connect(settings.database_url) as conn:
        rows = conn.execute(sql, (sector, user_roles, as_of, as_of)).fetchall()
    return [_to_chunk(r) for r in rows]

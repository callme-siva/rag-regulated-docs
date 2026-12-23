"""FastAPI entry point. Run: uv run uvicorn knowledgeops.api.app:app"""

import json
import secrets
import uuid
from collections.abc import Awaitable, Callable
from datetime import date, datetime, time
from pathlib import Path
from typing import Any, Literal
from urllib.parse import urlsplit

import psycopg
import yaml
from fastapi import (
    Depends,
    FastAPI,
    File,
    Form,
    HTTPException,
    Request,
    Response,
    UploadFile,
)
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from knowledgeops import __version__
from knowledgeops.config import AuthMode, Settings, get_settings
from knowledgeops.core.as_of import resolve_as_of
from knowledgeops.core.language import detect_language
from knowledgeops.db.health import database_ok
from knowledgeops.generation.generator import generate_answer
from knowledgeops.guards.abstain import decide_abstention
from knowledgeops.guards.citations import CitedChunk, Claim, validate_citations
from knowledgeops.guards.conflicts import detect_conflicts
from knowledgeops.guards.injection import screen
from knowledgeops.guards.output_policy import apply_output_policy
from knowledgeops.guards.pii import redact
from knowledgeops.ingestion.metadata import SECTORS, DocumentMetadata
from knowledgeops.logging_setup import configure_logging
from knowledgeops.parsing.parser import MAX_FILE_SIZE
from knowledgeops.providers import build_providers
from knowledgeops.providers.base import EmbeddingProvider, LLMProvider, ProviderError
from knowledgeops.retrieval.retriever import (
    RetrievedChunk,
    fetch_chunks,
    latest_bulletin_chunks,
    retrieve,
)
from knowledgeops.sectors.insurance.coverage import coverage_sentence, decide_coverage
from knowledgeops.sectors.telecom.identifiers import extract_identifiers, latest_per_key

CONFIG_DIR = Path(__file__).resolve().parents[3] / "config"
USERS_FILE = CONFIG_DIR / "users.yaml"


LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1", "testserver"}  # testserver: FastAPI TestClient


DOCUMENT_MANAGER = "document_manager"


def is_from_gateway(request: Request, settings: Settings) -> bool:
    """True when the request carries the secret that only the login gateway knows."""
    expected = settings.gateway_secret.get_secret_value() if settings.gateway_secret else ""
    sent = request.headers.get("x-gateway-secret", "")
    return bool(expected) and secrets.compare_digest(sent.encode(), expected.encode())


def request_user(request: Request, settings: Settings) -> str | None:
    """The user name. In gateway mode only the gateway can set it; a name in the body is ignored."""
    header = "x-forwarded-user" if settings.auth_mode is AuthMode.GATEWAY else "x-demo-user"
    return request.headers.get(header) or None


def is_local_request(request: Request) -> bool:
    """False for requests a web page could send: the demo API has no real login (see docs)."""
    origin = request.headers.get("origin")
    try:
        host_ok = urlsplit(f"//{request.headers.get('host', '')}").hostname in LOCAL_HOSTS
        return host_ok and (origin is None or urlsplit(origin).hostname in LOCAL_HOSTS)
    except ValueError:
        return False


def load_user_roles(user_id: str, settings: Settings | None = None) -> list[str] | None:
    """Load roles for a given demo user. Returns None if unknown user."""
    users_path = (settings.users_file if settings and settings.users_file else None) or USERS_FILE
    if users_path.exists():
        try:
            data = yaml.safe_load(users_path.read_text(encoding="utf-8")) or {}
            users = data.get("users", {})
            if user_id in users:
                return list(users[user_id].get("roles", ["employee"]))
            return None
        except (yaml.YAMLError, OSError):
            return None
    return None


class AskContext(BaseModel):
    """Structured facts about the case. Never parsed from the question text."""

    model_config = ConfigDict(extra="forbid")
    postcode_area: str | None = Field(default=None, pattern=r"^[0-9]{4}$")
    policy_id: str | None = Field(default=None, max_length=40, pattern=r"^[A-Za-z0-9-]+$")


class AskRequest(BaseModel):
    question: str = Field(..., max_length=2000)
    as_of: date | None = None
    sector: Literal["banking", "telecom", "insurance"] = "banking"
    context: AskContext | None = None
    user: str | None = None  # no implicit user: a request without one is rejected (A1/A7)
    # the evaluator reads retrieval and proposed citations from the shipped pipeline
    include_trace: bool = False


def create_app(
    settings: Settings | None = None,
    *,
    llm: LLMProvider | None = None,
    embedder: EmbeddingProvider | None = None,
    today: date | None = None,
) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level)
    default_llm, default_embedder = build_providers(settings)
    active_llm = llm or default_llm
    active_embedder = embedder or default_embedder
    app_today = today
    app = FastAPI(title="RAG for Regulated Docs", version=__version__)

    @app.middleware("http")
    async def trusted_requests_only(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        if settings.auth_mode is AuthMode.GATEWAY:
            if request.url.path != "/health/live" and not is_from_gateway(request, settings):
                return JSONResponse({"detail": "gateway_required"}, status_code=401)
        elif not is_local_request(request):
            return JSONResponse({"detail": "forbidden_foreign_origin"}, status_code=403)
        return await call_next(request)

    def document_manager(request: Request) -> str:
        """Only a document manager may add, follow or delete documents."""
        user = request_user(request, settings)
        roles = load_user_roles(user, settings) if user else None
        if user is None or roles is None:
            raise HTTPException(status_code=403, detail="forbidden_unknown_user")
        if DOCUMENT_MANAGER not in roles:
            raise HTTPException(status_code=403, detail="forbidden_not_document_manager")
        return user

    @app.get("/health/live")
    def live() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/health/ready")
    def ready() -> JSONResponse:
        checks = {
            "database": database_ok(settings.database_url),
            "llm": active_llm.health(),
            "embedding": active_embedder.health(),
        }
        body: dict[str, Any] = {
            "status": "ready" if all(checks.values()) else "degraded",
            "run_mode": settings.run_mode.value,
            "llm_model": active_llm.model,
            "embedding_model": active_embedder.model,
            "checks": checks,
        }
        return JSONResponse(body, status_code=200 if all(checks.values()) else 503)

    @app.post("/documents", status_code=202)
    async def upload_document(
        file: UploadFile = File(...),
        metadata: str = Form(...),
        user: str = Depends(document_manager),
    ) -> dict[str, Any]:
        """Upload a document and enqueue an ingestion job."""
        content = await file.read(MAX_FILE_SIZE + 1)
        if len(content) > MAX_FILE_SIZE:
            raise HTTPException(status_code=413, detail="file_too_large: file exceeds 25 MB")

        try:
            meta_dict = json.loads(metadata)
            meta = DocumentMetadata(**meta_dict)
        except Exception as e:
            raise HTTPException(status_code=422, detail=f"invalid_metadata: {e}") from e

        filename = file.filename or "document.txt"
        payload = {
            "metadata": meta.model_dump(mode="json"),
            "raw_content": content.hex(),
            "filename": filename,
        }

        with psycopg.connect(settings.database_url) as conn:
            cur = conn.execute(
                """INSERT INTO jobs (kind, payload, status)
                   VALUES ('ingest', %s, 'queued')
                   RETURNING job_id""",
                (json.dumps(payload),),
            )
            row = cur.fetchone()
            assert row is not None
            job_id = row[0]
            conn.execute(
                """INSERT INTO audit_log (event_type, doc_id, details)
                   VALUES ('document_uploaded', %s, %s)""",
                (meta.doc_id, json.dumps({"job_id": job_id, "user": user})),
            )

        return {"job_id": job_id, "status": "queued"}

    @app.get("/jobs/{job_id}", dependencies=[Depends(document_manager)])
    def get_job(job_id: int) -> dict[str, Any]:
        """Get the status of an ingestion job."""
        with psycopg.connect(settings.database_url) as conn:
            cur = conn.execute(
                """SELECT job_id, status, attempts, last_error, created_at, updated_at
                   FROM jobs WHERE job_id = %s""",
                (job_id,),
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="job_not_found")

            return {
                "job_id": row[0],
                "status": row[1],
                "attempts": row[2],
                "last_error": row[3],
                "created_at": row[4].isoformat() if row[4] else None,
                "updated_at": row[5].isoformat() if row[5] else None,
            }

    @app.get("/users")
    def list_users(request: Request) -> dict[str, Any]:
        """Users the app may act as: all demo users, or only the person who logged in."""
        me = request_user(request, settings) if settings.auth_mode is AuthMode.GATEWAY else None
        users_path = settings.users_file or USERS_FILE
        data = yaml.safe_load(users_path.read_text(encoding="utf-8")) or {}
        return {
            "users": [
                {"id": uid, "display_name": str(u.get("display_name", uid))}
                for uid, u in (data.get("users") or {}).items()
                if settings.auth_mode is AuthMode.DEMO or uid == me
            ]
        }

    @app.get("/sectors")
    def list_sectors() -> dict[str, list[str]]:
        """Sectors the API answers for."""
        return {"sectors": sorted(SECTORS)}

    @app.delete("/documents/{doc_id}")
    def delete_document(doc_id: str, user: str = Depends(document_manager)) -> dict[str, Any]:
        """Remove a document, its versions, chunks and vectors."""
        with psycopg.connect(settings.database_url) as conn:
            with conn.transaction():
                conn.execute(
                    """DELETE FROM chunks WHERE version_id IN (
                         SELECT version_id FROM document_versions WHERE doc_id = %s
                       )""",
                    (doc_id,),
                )
                conn.execute("DELETE FROM document_versions WHERE doc_id = %s", (doc_id,))
                cur = conn.execute("DELETE FROM documents WHERE doc_id = %s", (doc_id,))
                deleted_count = cur.rowcount

                # Delete jobs associated with this document
                conn.execute(
                    """DELETE FROM jobs WHERE payload->'metadata'->>'doc_id' = %s""",
                    (doc_id,),
                )

                conn.execute(
                    """INSERT INTO audit_log (event_type, doc_id, details)
                       VALUES ('document_deleted', %s, %s)""",
                    (doc_id, json.dumps({"deleted_count": deleted_count, "user": user})),
                )

        if deleted_count == 0:
            raise HTTPException(status_code=404, detail="document_not_found")

        return {"deleted": doc_id, "status": "ok"}

    @app.post("/ask")
    def ask_question(
        req: AskRequest,
        request: Request,
    ) -> dict[str, Any]:
        """Query endpoint implementing the RAG query pipeline."""
        trace_id = str(uuid.uuid4())
        effective_user = request_user(request, settings)
        if settings.auth_mode is AuthMode.DEMO:
            effective_user = effective_user or req.user
        user_roles = load_user_roles(effective_user, settings) if effective_user else None
        if user_roles is None:
            raise HTTPException(status_code=403, detail="forbidden_unknown_user")

        # 1. Resolve date
        today_date = app_today or date.today()
        resolved_as_of, as_of_source = resolve_as_of(req.as_of, req.question, today_date)

        # 2. PII Redaction
        redacted_req = redact(req.question)

        # Screen for injection in question
        flags: list[str] = []
        if screen(redacted_req.text) or screen(req.question):
            flags.append("injection_in_question")

        # 3. Retrieve chunks inside SQL security filters (sector, roles, date: one query)
        product_codes = (
            [i for i in extract_identifiers(redacted_req.text) if not i.startswith("art.")]
            if req.sector == "telecom"
            else []
        )
        chunks = retrieve(
            query=redacted_req.text,
            as_of=resolved_as_of,
            user_roles=user_roles,
            sector=req.sector,
            top_k=10,
            candidate_k=20,
            embedder=active_embedder,
            settings=settings,
            identifiers=product_codes or None,
        )

        # Freshness: a superseded bulletin never reaches the model (latest_per_key).
        if any(c.incident for c in chunks):
            chunks = _latest_bulletins_only(chunks, req.sector, user_roles, resolved_as_of)

        # Insurance: coverage is decided by code over all clauses on the topic.
        ctx = req.context or AskContext()
        coverage = None
        note = None
        if req.sector == "insurance" and chunks:
            with psycopg.connect(settings.database_url) as conn:
                coverage = decide_coverage(
                    conn,
                    chunks,
                    question=req.question,
                    as_of=resolved_as_of,
                    area=ctx.postcode_area,
                    policy_id=ctx.policy_id,
                )
            if coverage and coverage.decision.decided_by:
                cited_ids = [
                    ch
                    for cid in [coverage.decision.decided_by, *coverage.decision.overridden]
                    for ch in coverage.chunk_ids[cid]
                ]
                extra = fetch_chunks(
                    cited_ids,
                    sector=req.sector,
                    user_roles=user_roles,
                    as_of=resolved_as_of,
                    settings=settings,
                )
                have = {c.chunk_id for c in extra}
                chunks = extra + [c for c in chunks if c.chunk_id not in have]
                note = "Coverage decided by code: " + coverage_sentence(
                    coverage, "en", resolved_as_of, ctx.postcode_area
                )

        # Screen for injection in retrieved passages
        if any(screen(c.content) for c in chunks):
            flags.append("injection_in_passage")

        # Max vector similarity among retrieved chunks avoids false abstains on keyword hits
        top_score = max((c.similarity_score for c in chunks), default=None) if chunks else None

        trace: dict[str, Any] = {
            "retrieved_chunk_ids": [c.chunk_id for c in chunks],
            "top_similarity": top_score,
            "proposed_claims": [],
            "rejected": [],
        }

        # 4. If no chunks found, abstain immediately
        if not chunks:
            decision = decide_abstention(None, 0, threshold=0.45)
            return {
                **({"trace": trace} if req.include_trace else {}),
                "coverage": None,
                "answer_claims": [],
                "citations": [],
                "abstained": decision.abstain,
                "abstain_reason": decision.reason,
                "missing": "No relevant documents found in the corpus for this question.",
                "conflicts": [],
                "unverified": [],
                "as_of": resolved_as_of.isoformat(),
                "as_of_source": as_of_source,
                "trace_id": trace_id,
                "flags": flags,
            }

        # 5. Generate claims via LLM
        try:
            raw_claims, missing = generate_answer(
                redacted_req.text, chunks, llm=active_llm, sector=req.sector, note=note
            )
        except ProviderError as exc:
            # the model is down or (replay) has no recording: no model claims, code still decides
            raw_claims, missing = [], f"No model answer: {exc}"
        if coverage and coverage.needs_area:
            missing = (
                "The postcode area is needed to decide cover: an endorsement on this topic "
                "applies only to some areas. Add context.postcode_area."
            )

        # 6. Citations validation
        claims_objs = [
            Claim(text=c.get("text", ""), chunk_ids=c.get("chunk_ids", [])) for c in raw_claims
        ]
        retrieved_map = {
            c.chunk_id: CitedChunk(
                chunk_id=c.chunk_id,
                allowed_roles=c.allowed_roles,
                effective_from=c.effective_from,
                effective_to=c.effective_to,
            )
            for c in chunks
        }
        # Include all cited chunk IDs that actually exist in the DB
        cited_cids = {cid for c in claims_objs for cid in c.chunk_ids}
        known_ids = set(retrieved_map.keys())
        if cited_cids:
            with psycopg.connect(settings.database_url) as conn:
                cur = conn.execute(
                    "SELECT chunk_id FROM chunks WHERE chunk_id = ANY(%s)",
                    (list(cited_cids),),
                )
                known_ids.update(row[0] for row in cur.fetchall())

        validation = validate_citations(
            claims=claims_objs,
            retrieved=retrieved_map,
            known_ids=known_ids,
            user_roles=set(user_roles),
            as_of=resolved_as_of,
        )

        unverified = [claims_objs[idx].text for idx, _ in validation.rejected]
        trace["proposed_claims"] = [
            {"text": c.text, "chunk_ids": list(c.chunk_ids)} for c in claims_objs
        ]
        trace["rejected"] = [
            {"text": claims_objs[idx].text, "reason": reason} for idx, reason in validation.rejected
        ]

        # 7. Abstention decision (code decides, never the model flag)
        decision = decide_abstention(top_score, len(validation.valid), threshold=0.45)

        # 8. Output policy check (G9: advice or compliance verdicts are blocked)
        final_claims: list[dict[str, Any]] = []
        authority_of = {c.chunk_id: c.authority for c in chunks}
        for valid_c in validation.valid:
            # The mapping disclaimer belongs to claims that cite a MAPPING passage, not to any
            # claim that happens to share the retrieval set with one.
            cited_labels = {authority_of[cid] for cid in valid_c.chunk_ids if cid in authority_of}
            pol_res = apply_output_policy(valid_c.text, cited_labels)
            if (
                coverage
                and valid_c.chunk_ids
                and set(valid_c.chunk_ids) <= coverage.overridden_chunks
            ):
                # An overridden clause can't be presented as current.
                unverified.append(valid_c.text)
                trace["rejected"].append({"text": valid_c.text, "reason": "overridden_clause"})
            elif not pol_res.violations:
                final_claims.append({"text": pol_res.text, "chunk_ids": valid_c.chunk_ids})
            else:
                unverified.append(valid_c.text)
                trace["rejected"].append({"text": valid_c.text, "reason": "output_policy"})

        # The code's coverage decision leads the answer, citing the deciding clause and the
        # clauses it overrides, so the hierarchy is always explained.
        if coverage and coverage.decision.decided_by:
            chunk_ids_in = {c.chunk_id for c in chunks}
            decision_ids = [
                ch
                for cid in [coverage.decision.decided_by, *coverage.decision.overridden]
                for ch in coverage.chunk_ids[cid]
                if ch in chunk_ids_in
            ]
            if decision_ids:
                lang = detect_language(req.question)
                text = coverage_sentence(coverage, lang, resolved_as_of, ctx.postcode_area)
                final_claims.insert(0, {"text": text, "chunk_ids": decision_ids})
                decision = decide_abstention(top_score, len(final_claims), threshold=0.45)

        if not final_claims and not decision.abstain:
            decision = decide_abstention(top_score, 0, threshold=0.45)

        # 9. Conflict detection
        conflicts = detect_conflicts(chunks)

        # 10. Format citations list
        chunk_lookup = {c.chunk_id: c for c in chunks}
        valid_cited_cids: set[str] = set()
        for c in final_claims:
            valid_cited_cids.update(c.get("chunk_ids", []))

        citations: list[dict[str, Any]] = []
        for cid in sorted(valid_cited_cids):
            if cid in chunk_lookup:
                rc = chunk_lookup[cid]
                sec_name = " > ".join(rc.heading_path) if rc.heading_path else "General"
                citations.append(
                    {
                        "chunk_id": rc.chunk_id,
                        "doc_id": rc.doc_id,
                        "version": rc.version,
                        "section": sec_name,
                        "page": rc.page,
                        "label": rc.authority,
                        "quote": rc.content[:200],
                        "applies_from": rc.applies_from.isoformat() if rc.applies_from else None,
                    }
                )

        if decision.abstain:
            final_claims = []
            citations = []

        return {
            **({"trace": trace} if req.include_trace else {}),
            "coverage": coverage.as_response() if coverage else None,
            "answered_by": active_llm.model,
            "answer_claims": final_claims,
            "citations": citations,
            "abstained": decision.abstain,
            "abstain_reason": decision.reason,
            "missing": missing,
            "conflicts": conflicts,
            "unverified": unverified,
            "as_of": resolved_as_of.isoformat(),
            "as_of_source": as_of_source,
            "trace_id": trace_id,
            "flags": flags,
        }

    def _latest_bulletins_only(
        chunks: list[RetrievedChunk], sector: str, roles: list[str], as_of: date
    ) -> list[RetrievedChunk]:
        """Keep only the latest bulletin per incident published by the end of `as_of`.

        A superseded bulletin is replaced by the latest one, so the model sees the current state.
        """
        pool = latest_bulletin_chunks(
            sector=sector, user_roles=roles, as_of=as_of, settings=settings
        )
        items = [
            {"incident": c.incident, "published": c.published, "doc_id": c.doc_id}
            for c in pool
            if c.published is not None
        ]
        latest = latest_per_key(items, "incident", "published", datetime.combine(as_of, time.max))
        keep = {b["doc_id"] for b in latest}
        out: list[RetrievedChunk] = []
        for c in chunks:
            if c.incident is None or c.doc_id in keep:
                out.append(c)
                continue
            for repl in pool:  # swap in the latest bulletin for this incident
                if repl.doc_id in keep and repl.incident == c.incident:
                    out.append(repl)
        unique: dict[str, RetrievedChunk] = {}
        for c in out:
            unique.setdefault(c.chunk_id, c)
        return list(unique.values())

    return app


app = create_app()

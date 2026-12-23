"""Streamlit console for RAG for Regulated Docs. Calls the API only."""

import html
import json
from datetime import date
from pathlib import Path
from typing import Any

import httpx
import streamlit as st

from knowledgeops.config import AuthMode, get_settings
from knowledgeops.ui.palette import get_theme_colors

API_BASE_URL = get_settings().api_url.rstrip("/")
GATEWAY = get_settings().auth_mode is AuthMode.GATEWAY
REPORTS_DIR = Path(__file__).resolve().parents[3] / "evals" / "reports"

# Sample questions: the same inputs scripts/record_demo.py records, so they also work in replay
# mode. "why" is what the answer demonstrates; the answer itself always comes from the API.
SAMPLES: list[dict[str, Any]] = [
    {
        "title": "Who approves outsourcing?",
        "sector": "banking",
        "user": "analyst_risk",
        "question": "Who must approve a new outsourcing arrangement?",
        "as_of": "2026-10-30",
        "why": "Every claim carries a citation to the exact policy article.",
    },
    {
        "title": "Price on a past date",
        "sector": "telecom",
        "user": "noc_engineer",
        "question": "What does PT-FIB-1000 cost per month?",
        "as_of": "2026-03-01",
        "why": "Answers from the tariff sheet that was in force on that date.",
    },
    {
        "title": "Policy vs Dutch law",
        "sector": "telecom",
        "user": "noc_engineer",
        "question": (
            "Welke opzegtermijn hanteert Polder Telecom na stilzwijgende verlenging, "
            "en is dat toegestaan?"
        ),
        "as_of": "2026-10-30",
        "why": "Asked and answered in Dutch; flags the conflict with the Telecommunicatiewet.",
    },
    {
        "title": "Latest incident status",
        "sector": "telecom",
        "user": "noc_engineer",
        "question": "What is the status of incident INC-77?",
        "as_of": "2026-10-30",
        "why": "Older bulletins are replaced by the latest one; stale status is never shown.",
    },
    {
        "title": "Flood cover in May",
        "sector": "insurance",
        "user": "claims_handler",
        "question": "Is flood damage covered under policy HC-2026?",
        "as_of": "2026-05-10",
        "context": {"policy_id": "HC-2026", "postcode_area": "1011"},
        "why": "Code decides cover: endorsement E-12 overrides base clause 7.3.",
    },
    {
        "title": "Flood cover in October",
        "sector": "insurance",
        "user": "claims_handler",
        "question": "Is flood damage covered under policy HC-2026?",
        "as_of": "2026-10-01",
        "context": {"policy_id": "HC-2026", "postcode_area": "1012"},
        "why": "Same question, later date: E-15 (dike works) now excludes flood.",
    },
]
SECTOR_ICON = {"banking": "🏦", "telecom": "📡", "insurance": "🛡️"}

st.set_page_config(page_title="RAG for Regulated Docs", page_icon="⚖️", layout="wide")

theme_type = "light"
try:
    if hasattr(st, "context") and hasattr(st.context, "theme"):
        theme_type = st.context.theme.type or "light"
except Exception:
    theme_type = "light"
colors = get_theme_colors(theme_type)

st.markdown(
    f"""
    <style>
    .block-container {{ padding-top: 2rem; max-width: 1180px; }}
    .hero {{
        background: linear-gradient(120deg, {colors["accent"]}22, {colors["ok"]}18);
        border: 1px solid {colors["accent"]}44; border-radius: 14px;
        padding: 22px 26px; margin-bottom: 18px;
    }}
    .hero h1 {{ font-size: 2rem; margin: 0 0 4px; padding: 0; color: {colors["text"]}; }}
    .hero p {{ margin: 0; color: {colors["muted"]}; font-size: 1.02rem; }}
    .pill {{
        display: inline-block; padding: 3px 10px; margin: 10px 6px 0 0; border-radius: 99px;
        font-size: 0.8rem; font-weight: 600; color: {colors["accent"]};
        border: 1px solid {colors["accent"]}66; background: {colors["surface"]};
    }}
    .why {{ font-size: 0.82rem; color: {colors["muted"]}; margin: -4px 0 10px; }}
    .card {{
        background: {colors["surface"]}; border: 1px solid {colors["muted"]}33;
        border-left: 4px solid {colors["accent"]}; border-radius: 8px;
        padding: 12px 16px; margin-bottom: 10px; color: {colors["text"]};
    }}
    .card.warn {{ border-left-color: {colors["warn"]}; }}
    .card.danger {{ border-left-color: {colors["danger"]}; }}
    .verdict {{
        border-radius: 10px; padding: 14px 18px; margin: 6px 0 14px;
        font-size: 1.05rem; color: {colors["text"]}; background: {colors["surface"]};
    }}
    .verdict.ok {{ border: 2px solid {colors["ok"]}; }}
    .verdict.no {{ border: 2px solid {colors["danger"]}; }}
    .verdict.unk {{ border: 2px solid {colors["warn"]}; }}
    .verdict small {{ display: block; color: {colors["muted"]}; margin-top: 4px; }}
    .conflict {{
        border: 2px solid {colors["warn"]}; border-radius: 10px; padding: 12px 16px;
        margin-bottom: 10px; background: {colors["surface"]}; color: {colors["text"]};
    }}
    .vs {{ display: flex; gap: 12px; flex-wrap: wrap; margin-top: 8px; }}
    .vs div {{
        flex: 1 1 160px; border-radius: 8px; padding: 8px 12px;
        border: 1px solid {colors["muted"]}44;
    }}
    .vs b {{ font-size: 1.3rem; display: block; }}
    .chip {{
        display: inline-block; padding: 2px 8px; border-radius: 12px; font-size: 0.78em;
        font-weight: 600; margin: 6px 6px 0 0; background: {colors["surface"]};
    }}
    .chip-official {{ color: {colors["accent"]}; border: 1px solid {colors["accent"]}; }}
    .chip-synthetic {{ color: {colors["muted"]}; border: 1px solid {colors["muted"]}; }}
    .chip-mapping {{ color: {colors["warn"]}; border: 1px solid {colors["warn"]}; }}
    .quote {{
        border-left: 3px solid {colors["muted"]}55; padding: 4px 12px; margin: 6px 0 14px;
        font-size: 0.9em; color: {colors["muted"]};
    }}
    .console-footer {{
        margin-top: 40px; padding-top: 16px; border-top: 1px solid {colors["muted"]}44;
        font-size: 0.85em; color: {colors["muted"]}; text-align: center;
    }}
    </style>
    """,
    unsafe_allow_html=True,
)

# Behind a login gateway the app passes on what the gateway sent. The API checks it, so opening
# this app without the gateway gives no access.
login_headers: dict[str, str] = {}
if GATEWAY:
    for name in ("X-Forwarded-User", "X-Gateway-Secret"):
        value = st.context.headers.get(name)
        if value:
            login_headers[name] = value

api_ready_data: dict[str, Any] = {}
try:
    ready_response = httpx.get(f"{API_BASE_URL}/health/ready", headers=login_headers, timeout=2.0)
    if ready_response.status_code == 401:
        st.error("Please open this app through the login page.")
        st.stop()
    api_ready_data = ready_response.json()
except Exception:
    st.error("The API is not running. Start it with `uv run uvicorn knowledgeops.api.app:app`.")
    st.stop()

checks = api_ready_data.get("checks", {})
if not checks.get("llm", True) or not checks.get("embedding", True):
    st.error(
        "The local model is not running. Start it with "
        "`OLLAMA_HOST=127.0.0.1:11434 ~/.local/ollama/ollama serve`."
    )
    st.stop()

st.markdown(
    """
    <div class="hero">
      <h1>⚖️ RAG for Regulated Docs</h1>
      <p>Cited, date-aware answers for banking, telecom and insurance documents.</p>
      <span class="pill">Cites or abstains</span><span class="pill">Answers as of any date</span>
      <span class="pill">English and Dutch</span><span class="pill">Runs locally</span>
    </div>
    """,
    unsafe_allow_html=True,
)
if api_ready_data.get("run_mode") == "hosted":
    st.warning(
        f"Hosted mode: questions and passages are sent to the provider "
        f"({api_ready_data.get('llm_model')}). Use synthetic or public documents only."
    )
elif api_ready_data.get("run_mode") == "replay":
    st.info("Replay mode: sample questions use recorded model answers; other questions abstain.")

# sectors and users come from the API, never hard-coded
sectors: list[str] = httpx.get(
    f"{API_BASE_URL}/sectors", headers=login_headers, timeout=2.0
).json()["sectors"]
demo_users = httpx.get(f"{API_BASE_URL}/users", headers=login_headers, timeout=2.0).json()["users"]
if not demo_users:
    st.error("You are logged in, but you have no access yet. Ask the administrator to add you.")
    st.stop()
user_ids = [u["id"] for u in demo_users]
user_labels = {u["id"]: f"{u['display_name']} ({u['id']})" for u in demo_users}

ss = st.session_state
ss.setdefault("sector", "banking" if "banking" in sectors else sectors[0])
ss.setdefault("user", "analyst_risk" if "analyst_risk" in user_ids else user_ids[0])
ss.setdefault("use_date", False)
ss.setdefault("as_of", date.today())
ss.setdefault("policy", "HC-2026")
ss.setdefault("area", "")
ss.setdefault("question", "")


def load_sample(sample: dict[str, Any]) -> None:
    """Fill every control from a sample and ask it (runs before the widgets are drawn)."""
    ss["sector"] = sample["sector"]
    if sample["user"] in user_ids:
        ss["user"] = sample["user"]
    ss["question"] = sample["question"]
    ss["use_date"] = bool(sample.get("as_of"))
    if sample.get("as_of"):
        ss["as_of"] = date.fromisoformat(sample["as_of"])
    ctx = sample.get("context") or {}
    ss["policy"] = ctx.get("policy_id", "HC-2026")
    ss["area"] = ctx.get("postcode_area", "")
    ss["run"] = True
    ss["sample_why"] = sample["why"]


def render_answer(data: dict[str, Any]) -> None:
    if str(data.get("answered_by", "")).startswith("Recorded answer"):
        st.caption(f"🎞️ {data['answered_by']}: replayed, not generated now.")
    if ss.get("sample_why"):
        st.caption(f"What this shows: {ss['sample_why']}")

    claims = data.get("answer_claims", [])
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Answer claims", len(claims))
    m2.metric("Citations", len(data.get("citations", [])))
    m3.metric("Conflicts flagged", len(data.get("conflicts", [])))
    m4.metric("Effective as of", str(data.get("as_of")), help=f"source: {data.get('as_of_source')}")

    # Coverage decided by code (insurance): shown before anything the model wrote
    cov = data.get("coverage")
    if cov:
        topic = html.escape(str(cov["topic"]).capitalize())
        if cov["effect"] == "unknown":
            st.markdown(
                f"<div class='verdict unk'>❔ <b>{topic}: cover unknown</b>"
                f"<small>{html.escape(str(data.get('missing') or ''))}</small></div>",
                unsafe_allow_html=True,
            )
        else:
            ok = cov["effect"] == "covered"
            verdict = "covered" if ok else "not covered"
            over = html.escape(", ".join(cov["overridden"]) or "none")
            st.markdown(
                f"<div class='verdict {'ok' if ok else 'no'}'>"
                f"{'✅' if ok else '⛔'} <b>{topic} damage: {verdict}</b>"
                f"<small>Decided by code from clause <code>{html.escape(cov['decided_by'])}</code>"
                f", which overrides: {over}.</small></div>",
                unsafe_allow_html=True,
            )

    if data.get("abstained"):
        st.markdown(
            "<div class='card warn'><b>⚠️ Not enough evidence to answer.</b><br/>"
            f"{html.escape(str(data.get('missing') or 'No relevant passages found.'))}</div>",
            unsafe_allow_html=True,
        )
    else:
        st.markdown("#### Answer")
        # chips read "SYNTHETIC · v2.1 · Article 4 > 2", not raw chunk ids.
        # Model and corpus text is escaped: it is data, never markup.
        cited = {c["chunk_id"]: c for c in data.get("citations", [])}
        chip_class = {"OFFICIAL": "chip-official", "MAPPING": "chip-mapping"}
        for claim in claims:
            chips = []
            for cid in claim.get("chunk_ids", []):
                c = cited.get(cid)
                if c is None:
                    continue
                name = f"{c['label']} · {c['doc_id']} v{c['version']} · {c['section']}"
                css = chip_class.get(c["label"], "chip-synthetic")
                chips.append(f"<span class='chip {css}'>{html.escape(name)}</span>")
            st.markdown(
                f"<div class='card'>{html.escape(claim.get('text', ''))}<br/>{''.join(chips)}"
                "</div>",
                unsafe_allow_html=True,
            )

    unverified = data.get("unverified", [])
    if unverified:
        items = "".join(f"<li>{html.escape(u)}</li>" for u in unverified)
        st.markdown(
            f"<div class='card danger'><b>❌ Removed: no valid citation</b><ul>{items}</ul></div>",
            unsafe_allow_html=True,
        )

    conflicts = data.get("conflicts", [])
    if conflicts:
        st.markdown(f"#### ⚠️ Law and internal policy disagree ({len(conflicts)})")
        for conf in conflicts:
            unit = html.escape(str(conf.get("unit") or ""))
            official = html.escape(str(conf.get("official_value")))
            internal = html.escape(str(conf.get("synthetic_value")))
            st.markdown(
                f"""<div class="conflict">{html.escape(str(conf.get("detail", "")))}
                <div class="vs">
                  <div>🏛️ Official text<b>{official} {unit}</b>
                    <small>{html.escape(str(conf.get("official_chunk_id")))}</small></div>
                  <div>🏢 Internal policy<b>{internal} {unit}</b>
                    <small>{html.escape(str(conf.get("synthetic_chunk_id")))}</small></div>
                </div></div>""",
                unsafe_allow_html=True,
            )

    citations = data.get("citations", [])
    if citations:
        with st.expander(f"📚 Evidence ({len(citations)} passages)", expanded=True):
            for cit in citations:
                label = cit.get("label", "SYNTHETIC")
                badge = {
                    "OFFICIAL": "<span class='chip chip-official'>🏛️ OFFICIAL</span>",
                    "MAPPING": "<span class='chip chip-mapping'>🗺️ MAPPING</span>",
                }.get(label, "<span class='chip chip-synthetic'>🏢 SYNTHETIC</span>")
                title = html.escape(f"{cit.get('doc_id')} (v{cit.get('version')})")
                section = html.escape(str(cit.get("section") or ""))
                applies = (
                    f" · applies from {cit['applies_from']}" if cit.get("applies_from") else ""
                )
                st.markdown(
                    f"{badge} <b>{title}</b>{applies} · {section}"
                    f"<div class='quote'>“{html.escape(str(cit.get('quote') or ''))}”</div>",
                    unsafe_allow_html=True,
                )
    st.caption(f"Trace ID: `{data.get('trace_id')}`")


tab_query, tab_eval = st.tabs(["🔎 Ask", "📊 Evaluation"])

with tab_query:
    st.markdown("##### Try a sample question")
    for row_start in range(0, len(SAMPLES), 3):
        cols = st.columns(3)
        for col, sample in zip(cols, SAMPLES[row_start : row_start + 3], strict=False):
            with col:
                st.button(
                    f"{SECTOR_ICON.get(sample['sector'], '')} {sample['title']}",
                    key=f"sample-{sample['title']}",
                    on_click=load_sample,
                    args=(sample,),
                    use_container_width=True,
                )
                st.markdown(
                    f"<div class='why'>{html.escape(sample['why'])}</div>", unsafe_allow_html=True
                )

    st.markdown("##### Or ask your own")
    col_sector, col_user, col_date = st.columns([1, 1, 1])
    with col_sector:
        sector = st.selectbox(
            "Sector",
            sectors,
            key="sector",
            format_func=lambda s: f"{SECTOR_ICON.get(s, '')} {s.capitalize()}",
        )
    with col_user:
        user_choice = st.selectbox(
            "Logged in as" if GATEWAY else "Demo user (role switcher)",
            user_ids,
            key="user",
            format_func=lambda uid: user_labels[uid],
            disabled=GATEWAY,
            help=None if GATEWAY else "Demo login: a name without a password.",
        )
    with col_date:
        use_custom_date = st.checkbox("Answer as of a specific date", key="use_date")
        as_of_val = None
        if use_custom_date:
            as_of_val = st.date_input(
                "As of date",
                key="as_of",
                min_value=date(2000, 1, 1),
                max_value=date(2040, 12, 31),
                format="YYYY-MM-DD",
            )

    context: dict[str, str] = {}
    if sector == "insurance":
        # Structured case facts: the API never reads the postcode area from the question text
        col_pol, col_area = st.columns([1, 1])
        with col_pol:
            policy = st.text_input("Policy", key="policy")
        with col_area:
            area = st.text_input(
                "Postcode area (4 digits)", key="area", max_chars=4, placeholder="1011"
            )
        if policy:
            context["policy_id"] = policy
        if area:
            context["postcode_area"] = area

    placeholders = {
        "banking": "e.g. Who must approve a new outsourcing arrangement?",
        "telecom": "e.g. What does PT-FIB-1000 cost per month?",
        "insurance": "e.g. Is flood damage covered under policy HC-2026?",
    }
    question = st.text_input("Question", key="question", placeholder=placeholders.get(sector, ""))
    st.caption("Ask in English or Dutch: the answer follows the language of the question.")

    clicked = st.button("Ask", type="primary")
    if clicked:
        ss.pop("sample_why", None)
    if (clicked or ss.pop("run", False)) and question:
        payload: dict[str, object] = {"question": question, "sector": sector}
        if context:
            payload["context"] = context
        if as_of_val:
            payload["as_of"] = as_of_val.isoformat()
        data = None
        with st.spinner("Retrieving evidence and verifying citations..."):
            try:
                resp = httpx.post(
                    f"{API_BASE_URL}/ask",
                    json=payload,
                    headers=login_headers if GATEWAY else {"X-Demo-User": user_choice},
                    timeout=180.0,
                )
                if resp.status_code == 200:
                    data = resp.json()
                else:
                    st.error(f"API returned status {resp.status_code}: {resp.text}")
            except Exception as e:
                st.error(f"Failed to communicate with API: {e}")
        if data:
            st.divider()
            render_answer(data)

with tab_eval:
    reports = sorted(
        (p for p in REPORTS_DIR.glob("**/report.md") if "archive" not in p.parts),
        key=lambda p: (p.parent.name, str(p)),
        reverse=True,
    )
    if not reports:
        st.info("No evaluation run yet.")
    else:
        # open on the newest baseline, not whichever folder sorts first
        baselines = [i for i, p in enumerate(reports) if p.parent.name.endswith("-baseline")]
        selected = st.selectbox(
            "Evaluation report",
            reports,
            index=baselines[0] if baselines else 0,
            format_func=lambda p: str(p.parent.relative_to(REPORTS_DIR)),
        )
        results = selected.parent / "results.json"
        summary = (
            json.loads(results.read_text(encoding="utf-8")).get("summary", {})
            if (results.exists())
            else {}
        )
        if "pass_rate" in summary:
            retrieval = summary.get("retrieval", {})
            strict = summary.get("answer_points_strict", {})
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("Cases passing", f"{summary['passed_cases']}/{summary['total_cases']}")
            c2.metric("Recall@5", f"{retrieval.get('mean_recall_at_5', 0):.3f}")
            c3.metric("MRR", f"{retrieval.get('mean_mrr', 0):.3f}")
            if strict:
                c4.metric(
                    "All answer points",
                    f"{strict['cases_all_points']}/{strict['cases_scored']}",
                )
            st.caption("Numbers read from results.json; the full report follows.")
        st.markdown(selected.read_text(encoding="utf-8"))

st.markdown(
    "<div class='console-footer'>synthetic internal documents · not legal advice · runs locally"
    "</div>",
    unsafe_allow_html=True,
)

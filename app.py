import json
import os

import pandas as pd
import streamlit as st

from src.classifier import Classifier
from src.config import MAX_MESSAGE_LENGTH
from src.embeddings import Embedder
from src.llm_service import LLMService, available_ollama_models
from src.pipeline import SupportPipeline
from src.retriever import Retriever, fingerprint, policy_paths
from src.uploads import PolicyWorkspace

st.set_page_config(
    page_title="SmartDesk — AI Customer Support Assistant", page_icon="✳", layout="wide"
)
st.markdown(
    """<style>
.block-container {max-width:1280px;padding-top:2rem;padding-bottom:3rem}
h1 {letter-spacing:-1.6px;font-weight:750!important}
h2,h3 {letter-spacing:-.5px}
[data-testid="stSidebar"] {border-right:1px solid #dce5ed}
[data-testid="stMetric"] {background:white;border:1px solid #dce5ed;border-radius:12px;padding:15px}
[data-testid="stMetricValue"] {font-size:1.65rem}
[data-testid="stText"] {white-space:pre-wrap;overflow-wrap:anywhere;font-family:inherit;line-height:1.6}
div.stButton>button[kind="primary"] {border-radius:8px;font-weight:650}
.eyebrow {font-size:12px;letter-spacing:2px;color:#147d74;font-weight:700}
.hero-note {color:#5d6c80;font-size:15px;max-width:750px;margin-bottom:26px}
@media (max-width:1100px) {
  .st-key-workspace_layout [data-testid="stHorizontalBlock"] {flex-wrap:wrap}
  .st-key-workspace_layout [data-testid="stColumn"] {flex:1 1 100%!important;width:100%!important;min-width:0!important}
  .st-key-session_metrics [data-testid="stHorizontalBlock"] {flex-wrap:wrap}
  .st-key-session_metrics [data-testid="stColumn"] {flex:1 1 calc(50% - 1rem)!important;min-width:0!important}
}
</style>""",
    unsafe_allow_html=True,
)


@st.cache_resource
def core_resources():
    return Classifier(), Embedder(offline=os.getenv("SMARTDESK_OFFLINE") == "1")


@st.cache_resource
def base_retriever(content_fingerprint: str):
    _, embedder = core_resources()
    return Retriever(embedder)


@st.cache_data(ttl=30)
def ollama_models():
    return available_ollama_models()


EXAMPLES = {
    "Choose an example…": "",
    "Refund after cancellation": "I cancelled my order five days ago. When will I receive my refund?",
    "Failed payment": "Money was deducted but my payment failed.",
    "Late delivery": "My delivery is late. What should I do?",
    "Cancel a shipped order": "Can I cancel an order after it has been shipped?",
    "Reset a password": "How can I reset my account password?",
    "Stop renewal": "How do I stop my subscription renewal?",
    "Private refund status": "Tell me the current status of my personal refund.",
}


def use_example():
    if EXAMPLES[st.session_state.example]:
        st.session_state.message = EXAMPLES[st.session_state.example]


st.session_state.setdefault("history", [])
st.session_state.setdefault("result", None)
st.session_state.setdefault("message", "")
st.session_state.setdefault("processed_count", 0)
st.session_state.setdefault("review_count", 0)
st.session_state.setdefault("category_counts", {})
st.session_state.setdefault("upload_version", 0)
if "policy_workspace" not in st.session_state:
    st.session_state.policy_workspace = PolicyWorkspace()

with st.sidebar:
    st.markdown("### ✳ SmartDesk")
    st.caption("AGENT WORKSPACE / NORTHSTAR SHOP")
    st.divider()
    st.markdown("**Response engine**")
    default_mode = os.getenv("SMARTDESK_MODE", "extractive")
    modes = ["extractive", "local", "ollama", "cloud"]
    mode = st.selectbox(
        "Generation mode",
        modes,
        key="generation_mode",
        index=modes.index(default_mode) if default_mode in modes else 0,
        format_func=lambda m: {
            "extractive": "Policy extraction · no LLM",
            "local": "Local CPU LLM · llama.cpp",
            "ollama": "Local LLM · Ollama",
            "cloud": "Cloud LLM · optional",
        }[m],
    )
    model = None
    cloud_consent = True
    if mode == "extractive":
        st.caption("Uses exact policy passages. No message is sent to a generation provider.")
    elif mode == "local":
        st.caption(
            "Uses your loopback llama.cpp server and cached NLI verifier. "
            "No model is downloaded by the app. Unavailable or rejected generation falls back to extraction."
        )
    elif mode == "ollama":
        options = ollama_models()
        if options:
            model = st.selectbox("Installed local model", options)
        else:
            st.info("No Ollama model detected. SmartDesk will use policy extraction.")
    else:
        st.caption("Configure LLM_BASE_URL, LLM_API_KEY and LLM_MODEL in .env.")
        cloud_consent = st.checkbox(
            "Send this message and retrieved policies to my configured provider"
        )
    st.divider()
    st.markdown("**Knowledge base**")
    uploads = st.file_uploader(
        "Add policy documents",
        type=["md", "txt", "pdf"],
        accept_multiple_files=True,
        key=f"uploads_{st.session_state.upload_version}",
        help="Text PDFs only. Up to 5 MB each; session-local uploads.",
    )
    rebuild = st.button("Rebuild knowledge index", width="stretch")
    st.caption(
        "Uploaded policies are isolated to this browser session. Remove them from the uploader to exclude them."
    )
    all_paths = policy_paths()
    upload_error = False
    try:
        all_paths = st.session_state.policy_workspace.collection(
            all_paths, [(upload.name, upload.getvalue()) for upload in uploads]
        )
    except Exception as exc:
        upload_error = True
        st.error(f"Cannot use these uploads: {exc}")
    with st.expander(f"Built-in policies · {len(policy_paths())}"):
        for path in policy_paths():
            st.text(path.name)
    with st.expander(f"Uploaded policies · {len(all_paths) - len(policy_paths())}"):
        for path in all_paths:
            if path not in policy_paths():
                st.text(path.name)
        st.caption(
            "Maximum 20 documents / 20 MB total; 200,000 text characters; 100 pages per PDF. "
            "PDF parsing has an 8-second deadline. Identical files are indexed once."
        )
    if st.button("Reset uploaded policies"):
        st.session_state.policy_workspace.close()
        st.session_state.policy_workspace = PolicyWorkspace()
        st.session_state.upload_version += 1
        st.session_state.result = None
        st.session_state.pop("index_fingerprint", None)
        st.rerun()
    st.divider()
    st.caption(
        "Classifies customer messages, routes requests, and drafts replies from policy evidence. "
        "A support agent makes the final decision. Northstar Shop is fictional."
    )

st.markdown(
    '<div class="eyebrow">SUPPORT OPERATIONS / POLICY-GROUNDED ASSISTANCE</div>',
    unsafe_allow_html=True,
)
st.title("SmartDesk")
st.markdown("### AI Customer Support Assistant")
st.markdown(
    '<div class="hero-note">Turn a customer message into a clear next step. '
    "Review the route, inspect the evidence, and prepare a reply with the policy in view.</div>",
    unsafe_allow_html=True,
)

history = st.session_state.history
stats = st.container(key="session_metrics").columns(4)
stats[0].metric("Requests this session", st.session_state.processed_count)
stats[1].metric("Flagged for review", st.session_state.review_count)
stats[2].metric("Policy documents", len(all_paths))
stats[3].metric(
    "Selected engine",
    {"extractive": "Extractive", "local": "Local CPU", "ollama": "Ollama", "cloud": "Cloud"}[mode],
)
st.caption(
    "Session analytics reset when this browser session ends. Scores are not guarantees of correctness."
)

workspace, analytics = st.tabs(["Support workspace", "Session analytics"])
with workspace:
    left, right = st.container(key="workspace_layout").columns([0.92, 1.15], gap="large")
    with left:
        st.subheader("01 / Customer message")
        st.selectbox("Try a support scenario", list(EXAMPLES), key="example", on_change=use_example)
        with st.form("analyze_form"):
            st.text_area(
                "Complaint or question",
                key="message",
                height=205,
                placeholder="Paste a customer message here…",
                max_chars=MAX_MESSAGE_LENGTH,
            )
            submitted = st.form_submit_button("Analyze request", type="primary", width="stretch")
        st.caption(
            "Use demonstration messages. Do not enter passwords, card details, or private account data."
        )
        if st.button("Clear current result"):
            st.session_state.result = None
            st.rerun()
        if submitted or rebuild:
            if upload_error:
                st.error("Remove unreadable policy files before continuing.")
            elif not cloud_consent:
                st.info("Enable the cloud-provider checkbox or choose policy extraction.")
            else:
                try:
                    with st.spinner("Loading models and checking the policy evidence…"):
                        classifier, embedder = core_resources()
                        current_fingerprint = fingerprint(all_paths)
                        if uploads or rebuild:
                            if (
                                rebuild
                                or st.session_state.get("index_fingerprint") != current_fingerprint
                            ):
                                session_index = st.session_state.policy_workspace.path / "index"
                                st.session_state.retriever = Retriever(
                                    embedder, all_paths, session_index, rebuild=rebuild
                                )
                                st.session_state.index_fingerprint = current_fingerprint
                            retriever = st.session_state.retriever
                        else:
                            retriever = base_retriever(current_fingerprint)
                        if submitted:
                            result = SupportPipeline(
                                classifier, retriever, LLMService(mode, model)
                            ).analyze(st.session_state.message)
                            st.session_state.result = result
                            st.session_state.history.append(result)
                            st.session_state.history = st.session_state.history[-50:]
                            st.session_state.processed_count += 1
                            st.session_state.review_count += int(result.needs_human_review)
                            counts = st.session_state.category_counts
                            counts[result.category] = counts.get(result.category, 0) + 1
                            st.rerun()
                        st.success("Knowledge index is ready.")
                except (ValueError, FileNotFoundError, RuntimeError) as exc:
                    st.error(str(exc))
                except Exception:
                    st.error(
                        "The request could not be completed. Check the policy files and local model setup."
                    )
    with right:
        st.subheader("02 / Agent brief")
        result = st.session_state.result
        if result is None:
            with st.container(border=True):
                st.markdown("#### Your next reply starts here")
                st.write(
                    "Analyze a message to see its category, department, suggested response, and supporting policies."
                )
                st.caption("01 Classify  →  02 Retrieve  →  03 Ground  →  04 Review")
        else:
            if result.needs_human_review:
                st.warning("Human review recommended")
            else:
                st.success("Policy draft ready for agent review")
            route = st.columns(2)
            route[0].markdown("**Category**")
            route[0].write(result.category)
            route[1].markdown("**Department**")
            route[1].write(result.department)
            st.caption(f"Active response mode: {result.mode}")
            if any("fallback" in reason for reason in result.review_reasons):
                st.info(
                    "Generation was unavailable or failed validation. This reply uses the policy-extraction fallback."
                )
            if result.secondary_categories:
                st.caption("Additional topics: " + ", ".join(result.secondary_categories))
            with st.container(border=True):
                st.markdown("**Suggested response**")
                st.text(result.answer)
            if result.review_reasons:
                with st.expander("Why this request needs review"):
                    for reason in result.review_reasons:
                        st.write(reason)
            st.markdown("**Supporting sources**")
            if not result.sources:
                st.caption(
                    "No policy answer cited: the request was escalated or evidence was insufficient."
                )
            for i, source in enumerate(result.sources, 1):
                page = f" · page {source.page}" if source.page else ""
                with st.expander(f"[{i}] {source.document} · {source.section}{page}"):
                    st.text(source.quote)
                    st.caption(
                        f"Retrieval cosine similarity: {source.retrieval_similarity:.3f}. "
                        "This is not an answer confidence score."
                    )
            with st.expander("Inspect retrieved evidence"):
                for hit in result.retrieved_evidence:
                    st.caption(
                        f"{hit['document']} / {hit['section']} · cosine {hit['similarity']:.3f}"
                    )
                    st.text(hit["text"])
            with st.expander("Routing and evidence checks"):
                st.caption(
                    f"Classifier probability: {result.classifier_confidence:.1%}, uncalibrated. "
                    "Review uses both score and the gap between the two leading categories."
                )
                st.caption(result.grounding)
                st.caption(
                    f"Processing time: {result.timings.get('total_ms', 0) / 1000:.2f} seconds. "
                    "Retrieval cosine similarity measures text similarity, not answer reliability."
                )
            st.download_button(
                "Download this analysis",
                data=json.dumps(result.to_dict(), indent=2),
                file_name="smartdesk-analysis.json",
                mime="application/json",
            )

with analytics:
    st.subheader("Current session activity")
    if history:
        counts = pd.Series(st.session_state.category_counts).rename_axis("Category")
        st.bar_chart(counts.rename("Requests"), color="#147D74", horizontal=True)
        st.caption(
            "Recent history retains up to 50 analyses; session counters include all requests."
        )
        st.dataframe(
            pd.DataFrame(
                [
                    {
                        "Request": i + 1,
                        "Message": r.question[:100],
                        "Category": r.category,
                        "Department": r.department,
                        "Human review": r.needs_human_review,
                        "Mode": r.mode,
                    }
                    for i, r in enumerate(history)
                ]
            ),
            hide_index=True,
            width="stretch",
        )
        chosen = st.selectbox(
            "Open a recent analysis",
            range(len(history)),
            format_func=lambda i: f"{i + 1}. {history[i].question[:65]}",
        )
        if st.button("Restore selected analysis"):
            st.session_state.result = history[chosen]
            st.rerun()
    else:
        st.info("Analyze a request to start the current session's category chart.")
    if st.button("Clear session results"):
        st.session_state.history = []
        st.session_state.result = None
        st.session_state.processed_count = 0
        st.session_state.review_count = 0
        st.session_state.category_counts = {}
        st.rerun()

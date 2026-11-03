import hashlib
import json
import os
import tempfile
from pathlib import Path

import pandas as pd
import streamlit as st

from src.classifier import Classifier
from src.config import MAX_MESSAGE_LENGTH
from src.document_loader import MAX_FILE_BYTES, extract_document
from src.embeddings import Embedder
from src.llm_service import LLMService, available_ollama_models
from src.pipeline import SupportPipeline
from src.retriever import Retriever, fingerprint, policy_paths

st.set_page_config(page_title="SmartDesk · Support Copilot", page_icon="✳", layout="wide")
st.markdown("""<style>
.block-container {max-width:1280px;padding-top:2rem;padding-bottom:3rem}
h1 {letter-spacing:-1.6px;font-weight:750!important}
h2,h3 {letter-spacing:-.5px}
[data-testid="stSidebar"] {border-right:1px solid #dce5ed}
[data-testid="stMetric"] {background:white;border:1px solid #dce5ed;border-radius:12px;padding:15px}
[data-testid="stMetricValue"] {font-size:1.65rem}
div.stButton>button[kind="primary"] {border-radius:8px;font-weight:650}
.eyebrow {font-size:12px;letter-spacing:2px;color:#147d74;font-weight:700}
.hero-note {color:#5d6c80;font-size:15px;max-width:750px;margin-bottom:26px}
</style>""", unsafe_allow_html=True)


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
if "upload_directory" not in st.session_state:
    st.session_state.upload_directory = tempfile.TemporaryDirectory(prefix="smartdesk-")

with st.sidebar:
    st.markdown("### ✳ SmartDesk")
    st.caption("AGENT WORKSPACE / NORTHSTAR SHOP")
    st.divider()
    st.markdown("**Response engine**")
    default_mode = os.getenv("SMARTDESK_MODE", "extractive")
    modes = ["extractive", "ollama", "cloud"]
    mode = st.selectbox("Generation mode", modes,
                        index=modes.index(default_mode) if default_mode in modes else 0,
                        format_func=lambda m: {"extractive": "Policy extraction · no LLM",
                                               "ollama": "Local LLM · Ollama",
                                               "cloud": "Cloud LLM · optional"}[m])
    model = None
    cloud_consent = True
    if mode == "extractive":
        st.caption("Uses exact policy passages. No message is sent to a generation provider.")
    elif mode == "ollama":
        options = ollama_models()
        if options:
            model = st.selectbox("Installed local model", options)
        else:
            st.info("No Ollama model detected. SmartDesk will use policy extraction.")
    else:
        st.caption("Configure LLM_BASE_URL, LLM_API_KEY and LLM_MODEL in .env.")
        cloud_consent = st.checkbox("Send this message and retrieved policies to my configured provider")
    st.divider()
    st.markdown("**Knowledge base**")
    uploads = st.file_uploader("Add policy documents", type=["md", "txt", "pdf"],
                              accept_multiple_files=True,
                              help="Text PDFs only. Up to 5 MB each; session-local uploads.")
    rebuild = st.button("Rebuild knowledge index", width="stretch")
    st.caption("Uploaded policies are isolated to this browser session. Remove them from the uploader to exclude them.")
    all_paths = policy_paths()
    upload_error = False
    for upload in uploads:
        try:
            if upload.size > MAX_FILE_BYTES:
                raise ValueError("Policy files must be 5 MB or smaller.")
            content = upload.getvalue()
            name = Path(upload.name).name
            path = Path(st.session_state.upload_directory.name) / (
                hashlib.sha256(content).hexdigest()[:8] + "_" + name)
            if not path.exists():
                path.write_bytes(content)
            extract_document(path)
            all_paths.append(path)
        except Exception as exc:
            upload_error = True
            st.error(f"Cannot read {upload.name}: {exc}")
    with st.expander(f"Available policies · {len(all_paths)}"):
        for path in all_paths:
            st.text(path.name)
    st.divider()
    st.caption("Classifies customer messages, routes requests, and drafts replies from policy evidence. "
               "A support agent makes the final decision. Northstar Shop is fictional.")

st.markdown('<div class="eyebrow">SUPPORT OPERATIONS / POLICY-GROUNDED ASSISTANCE</div>', unsafe_allow_html=True)
st.title("SmartDesk")
st.markdown("### AI-Powered Customer Support Copilot")
st.markdown('<div class="hero-note">Turn a customer message into a clear next step. '
            'Review the route, inspect the evidence, and prepare a reply with the policy in view.</div>',
            unsafe_allow_html=True)

history = st.session_state.history
stats = st.columns(4)
stats[0].metric("Requests this session", len(history))
stats[1].metric("Flagged for review", sum(r.needs_human_review for r in history))
stats[2].metric("Policy documents", len(all_paths))
stats[3].metric("Selected engine", {"extractive": "Extractive", "ollama": "Ollama", "cloud": "Cloud"}[mode])
st.caption("Session analytics reset when this browser session ends. Scores are not guarantees of correctness.")

workspace, analytics = st.tabs(["Support workspace", "Session analytics"])
with workspace:
    left, right = st.columns([0.92, 1.15], gap="large")
    with left:
        st.subheader("01 / Customer message")
        st.selectbox("Try a support scenario", list(EXAMPLES), key="example", on_change=use_example)
        with st.form("analyze_form"):
            st.text_area("Complaint or question", key="message", height=205,
                         placeholder="Paste a customer message here…", max_chars=MAX_MESSAGE_LENGTH)
            submitted = st.form_submit_button("Analyze request", type="primary", width="stretch")
        st.caption("Use demonstration messages. Do not enter passwords, card details, or private account data.")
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
                            if rebuild or st.session_state.get("index_fingerprint") != current_fingerprint:
                                session_index = Path(st.session_state.upload_directory.name) / "index"
                                st.session_state.retriever = Retriever(embedder, all_paths,
                                                                       session_index, rebuild=rebuild)
                                st.session_state.index_fingerprint = current_fingerprint
                            retriever = st.session_state.retriever
                        else:
                            retriever = base_retriever(current_fingerprint)
                        if submitted:
                            result = SupportPipeline(classifier, retriever, LLMService(mode, model)).analyze(
                                st.session_state.message)
                            st.session_state.result = result
                            st.session_state.history.append(result)
                            st.rerun()
                        st.success("Knowledge index is ready.")
                except (ValueError, FileNotFoundError, RuntimeError) as exc:
                    st.error(str(exc))
                except Exception:
                    st.error("The request could not be completed. Check the policy files and local model setup.")
    with right:
        st.subheader("02 / Agent brief")
        result = st.session_state.result
        if result is None:
            with st.container(border=True):
                st.markdown("#### Your next reply starts here")
                st.write("Analyze a message to see its category, department, suggested response, and supporting policies.")
                st.caption("01 Classify  →  02 Retrieve  →  03 Ground  →  04 Review")
        else:
            if result.needs_human_review:
                st.warning("Human review recommended")
            else:
                st.success("Policy draft ready for agent review")
            route = st.columns(2)
            route[0].metric("Predicted category", result.category)
            route[1].metric("Assigned department", result.department)
            st.caption(f"Classifier probability: {result.classifier_confidence:.1%} · uncalibrated, "
                       f"validation-thresholded · Active response mode: {result.mode}")
            with st.container(border=True):
                st.markdown("**Suggested response**")
                st.text(result.answer)
            for reason in result.review_reasons:
                st.caption(f"Review reason: {reason}")
            st.markdown("**Supporting sources**")
            if not result.sources:
                st.caption("No policy answer cited: the request was escalated or evidence was insufficient.")
            for i, source in enumerate(result.sources, 1):
                page = f" · page {source.page}" if source.page else ""
                with st.expander(f"[{i}] {source.document} · {source.section}{page}"):
                    st.text(source.quote)
                    st.caption(f"Retrieval cosine similarity: {source.retrieval_similarity:.3f}. "
                               "This is not an answer confidence score.")
            with st.expander("Inspect retrieved evidence"):
                for hit in result.retrieved_evidence:
                    st.caption(f"{hit['document']} / {hit['section']} · cosine {hit['similarity']:.3f}")
                    st.text(hit["text"])
            st.download_button("Download this analysis", data=json.dumps(
                result.to_dict(), indent=2), file_name="smartdesk-analysis.json", mime="application/json")

with analytics:
    st.subheader("Current session activity")
    if history:
        counts = pd.Series([r.category for r in history]).value_counts().rename_axis("Category")
        st.bar_chart(counts.rename("Requests"), color="#147D74", horizontal=True)
        st.dataframe(pd.DataFrame([{"Request": i + 1, "Category": r.category,
                                    "Department": r.department, "Human review": r.needs_human_review,
                                    "Mode": r.mode} for i, r in enumerate(history)]), hide_index=True,
                     width="stretch")
    else:
        st.info("Analyze a request to start the current session's category chart.")
    if st.button("Clear session results"):
        st.session_state.history = []
        st.session_state.result = None
        st.rerun()

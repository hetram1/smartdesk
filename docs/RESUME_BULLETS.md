# SmartDesk resume wording

## One-line description

A local AI customer support assistant combining seven-category complaint routing, policy retrieval, cited replies and human-review controls.

## Three resume bullets

- Built a Python/Streamlit support assistant using TF-IDF/Logistic Regression, MiniLM embeddings and persisted FAISS policy retrieval, with actual category-to-department routing.
- Improved an original 74-case regression suite from 49 to 70 end-to-end proxy passes; preserved failures and evaluated a new frozen 200-case set with documented internal and external origins.
- Integrated CPU Qwen generation, source-linked claim validation and extraction fallback; verified 130 automated tests, fresh-environment training and isolated policy ingestion.

## Technology stack

Python, Pandas, NumPy, scikit-learn, TF-IDF, Logistic Regression, Sentence Transformers, MiniLM, FAISS, CPU PyTorch, Qwen2.5-1.5B, llama.cpp, Pydantic, Streamlit, pypdf, Pytest, Ruff, GitHub Actions.

## Thirty-second pitch

SmartDesk helps support agents classify a complaint, find the relevant policy and prepare a cited reply. It combines an explainable classifier with semantic search and optional real local LLM inference. Generated claims are validated and fall back to extraction when they fail. I tested the full pipeline and preserved an untouched evaluation after freezing the implementation, so I can explain both the improvements and the remaining failures.

## Measured context

Synthetic test: 98.77% accuracy on 893 grouped rows. New final set: 95/112 single-intent classifications correct (84.82%, macro F1 0.8488), and 146/200 end-to-end automated proxy passes. The 168 internal cases and policy annotations were agent-authored; 32 external crowdsourced questions test OOD behavior. These are not independent human-reviewed response-quality scores. Current real Qwen smoke test: two of six drafts accepted, four safe extraction fallbacks. Do not claim universal factual correctness, production scale, external seven-category validation or live account access.

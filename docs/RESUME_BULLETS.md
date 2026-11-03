# SmartDesk resume wording

## One-line description

A local customer-support copilot combining supervised complaint classification, policy retrieval, and source-cited replies with review and fallback controls.

## Three resume bullets

- Built a modular Python/Streamlit copilot with seven-category TF-IDF/Logistic Regression routing, pretrained MiniLM embeddings, and persisted FAISS policy retrieval.
- Evaluated grouped synthetic-data splits and a frozen 74-case internal challenge; achieved 90.91% classification accuracy on 44 challenge complaints and documented answer-selection and abstention failures.
- Integrated CPU Qwen inference with source-linked claims, NLI screening, and extractive fallback; verified 101 automated tests, fresh-environment setup, and real browser upload workflows.

## Technology stack

Python, Pandas, NumPy, scikit-learn, TF-IDF, Logistic Regression, Sentence Transformers, MiniLM, FAISS, PyTorch CPU, Qwen2.5-1.5B, llama.cpp, Pydantic, Streamlit, pypdf, Pytest, GitHub Actions.

Ollama/cloud adapters exist, but live calls through those adapters were not verified. They should not be described as the tested inference provider.

## Thirty-second pitch

SmartDesk helps support agents classify a complaint, find policy evidence, and prepare a cited reply. It combines a simple trained classifier with pretrained semantic search and optional real local LLM inference. Generated claims are checked and fall back to extraction when necessary. The project includes reproducible setup and automated/browser tests. Its frozen challenge deliberately preserves failures, so I can explain the difference between finding a relevant document and giving a reliable final answer.

## Evaluation context

The current synthetic test accuracy is 98.77% on 893 grouped test rows, not the earlier 99.55%. The internal challenge was authored within the same development process after freezing production code/settings/model hashes. Its 90.91% classification score is not end-to-end correctness: only 49/74 cases passed the automated end-to-end proxy checks. Human semantic validation and production-scale claims are not established.

# Explaining SmartDesk in an interview

## A 60-second explanation

SmartDesk is a support-agent assistant for a fictional online shop. It takes a customer message and predicts one of seven issue categories using TF-IDF and Logistic Regression. A business rule then assigns the department. Separately, it embeds the message using a pretrained MiniLM model and retrieves policy passages from FAISS. Lexical reranking helps it select specific policy conditions. The default reply quotes the retrieved evidence and shows the source; it works without a paid API or an installed LLM. Optional LLM output is constrained and validated, with extraction as the fallback. It cannot check a customer's account or promise a refund. I evaluated the classifier using grouped splits of 4,464 synthetic examples and checked the complete pipeline against 42 development questions plus 13 required scenarios. The classifier scored 99.55% accuracy on its synthetic test split, but that is not a claim about real customer traffic. The project also has 57 passing tests and a verified local Streamlit interface.

## Five technical questions

1. **Why TF-IDF and Logistic Regression?** They form a fast, understandable CPU baseline for intent classification. Word and character n-grams handle local wording variation. The project compares this with a majority-class baseline rather than assuming complexity helps.
2. **How did you prevent leakage?** Normalized exact duplicates are removed. A character-cosine graph groups near duplicates, and every synthetic template family is joined explicitly. Stratified group folds keep groups in one split. This reduces leakage without claiming to detect every semantic paraphrase.
3. **Why use FAISS inner product?** Both stored and query embeddings have unit length, so their dot product equals cosine similarity. A flat index is sufficient for this small knowledge base and gives deterministic exact dense search.
4. **How do you reduce unsupported answers?** The generator can only return complete retrieved quotations with validated IDs. Known unsafe/private-state requests abstain. If an LLM returns malformed or unsupported content, the app uses extraction and flags review. Quotation alone does not guarantee relevance or policy truth.
5. **What does the 100% RAG score mean?** The final development set passed its annotated retrieval, source, fact-substring, and abstention checks. It was used while fixing problems, so it is a regression benchmark. A separate blind test and human relevance review would be needed before making broader claims.

## Three truthful resume bullets

- Built a modular Python/Streamlit support copilot combining seven-category TF-IDF/Logistic Regression routing with pretrained 384-dimensional embeddings and persisted FAISS retrieval.
- Evaluated a classifier on leakage-aware grouped splits of 4,464 synthetic support examples, achieving 99.55% held-out accuracy and 0.9944 macro F1 against a 21.50% majority-class baseline.
- Implemented source-validated extractive replies, optional LLM adapters, and review/abstention controls; verified 57 automated tests, 42 RAG development cases, and 13 end-to-end support scenarios.

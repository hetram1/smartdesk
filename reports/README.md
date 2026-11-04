# Reading the reports

Files beginning `reliability_v2_` describe the latest reliability upgrade. `reliability_v2_regression` reuses the original challenge after development; `reliability_v2_final` preserves the new final set's first execution; `_replay` files are subsequent regression runs. Human review is pending, so answer support and end-to-end results are automated proxies.

Other previously committed reports are **immutable historical evidence from the earlier versions**. Their old project wording, screenshots, first-run metrics, outputs, and environment statements are retained intentionally. The original challenge's 49/74 proxy passes and 12 false abstentions must not be replaced by later regression results. Git history records the historical source alongside those reports.

The current project name is **SmartDesk — AI Customer Support Assistant**. Historical wording is not the current UI or policy wording. Current documentation points to versioned reports, leaving the historical records available for audit.

See [evaluation protocol and real-review rubric](../docs/EVALUATION_PROTOCOL.md). Raw local JUnit files, logs, virtual environments, model weights, and runtime binaries are ignored.

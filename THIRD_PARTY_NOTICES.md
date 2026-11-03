# Third-party notices

- **Bitext Innovations intent data**: CDLA-Sharing-1.0. The normalized sample and augmented dataset remain under that license. See [data provenance](data/README.md) and the [full license](licenses/CDLA-Sharing-1.0.txt). No Bitext generated responses are used as Northstar Shop policy.
- **sentence-transformers/all-MiniLM-L6-v2**: pretrained embedding weights under Apache-2.0, downloaded on demand into the ignored local cache. [Model card and license](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/tree/c9745ed1d9f207416be6d2e6f8de32d1f16199bf). No embedding model fine-tuning is performed. Weights are not committed.
- **Optional generation models/providers**: not bundled or downloaded automatically. Users select an already installed Ollama model or configure their own cloud endpoint and must follow that model/provider's terms.
- Python dependencies retain their respective licenses. `requirements.lock` records tested package versions; PyTorch is installed separately from its official CPU wheel index.

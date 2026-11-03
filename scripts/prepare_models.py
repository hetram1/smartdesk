import argparse
import os

from src.config import NLI_MODEL, NLI_REVISION
from src.embeddings import Embedder

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Explicitly cache pretrained models; never called by a UI upload."
    )
    parser.add_argument(
        "--nli", action="store_true", help="Also download the optional claim-verification model"
    )
    args = parser.parse_args()
    if os.getenv("SMARTDESK_OFFLINE") == "1":
        raise SystemExit("Disable SMARTDESK_OFFLINE before downloading models.")
    Embedder()
    if args.nli:
        from sentence_transformers import CrossEncoder

        CrossEncoder(NLI_MODEL, revision=NLI_REVISION, device="cpu", local_files_only=False)
    print("Requested models are cached.")

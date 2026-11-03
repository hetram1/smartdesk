import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
os.environ.setdefault("HF_HOME", str(ROOT / ".cache" / "huggingface"))
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
if os.getenv("SMARTDESK_OFFLINE") == "1":
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
POLICIES = ROOT / "data" / "policies"
MODELS = ROOT / "models"
REPORTS = ROOT / "reports"
EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
EMBEDDING_REVISION = "c9745ed1d9f207416be6d2e6f8de32d1f16199bf"
MAX_MESSAGE_LENGTH = 4000
RETRIEVAL_MIN_SCORE = 0.34
MAX_DOCUMENTS = 20
MAX_TOTAL_FILE_BYTES = 20 * 1024 * 1024
MAX_EXTRACTED_CHARS = 200_000
MAX_PASSAGES = 600
PDF_TIMEOUT_SECONDS = 8
NLI_MODEL = "cross-encoder/nli-MiniLM2-L6-H768"
NLI_REVISION = "b95119ce93d3e065de6214e38cd4a97b0f2f2c6d"
SEED = 42
DEPARTMENTS = {
    "Refund": "Billing and Refunds",
    "Payment": "Payments",
    "Delivery": "Shipping and Logistics",
    "Order": "Order Management",
    "Account": "Account Security",
    "Subscription": "Subscription Services",
    "General Support": "Customer Support",
}

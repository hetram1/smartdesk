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

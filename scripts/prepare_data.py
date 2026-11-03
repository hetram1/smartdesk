"""Create a reproducible, licensed intent sample and a synthetic subscription supplement."""

import hashlib
import json

import pandas as pd
import requests

from src.config import ROOT, SEED
from src.preprocessing import normalize_text

DATASET = "bitext/Bitext-customer-support-llm-chatbot-training-dataset"
REVISION = "430d1a8"
FILE = "Bitext_Sample_Customer_Support_Training_Dataset_27K_responses-v11.csv"
RAW_SHA256 = "6f81102b0100b97b8468eb04368033a23206bf1fde9d53500d5806ec1001a434"
CATEGORY_MAP = {
    "ACCOUNT": "Account",
    "CANCEL": "Order",
    "CANCELLATION_FEE": "Order",
    "DELIVERY": "Delivery",
    "FEEDBACK": "General Support",
    "INVOICE": "Payment",
    "ORDER": "Order",
    "PAYMENT": "Payment",
    "REFUND": "Refund",
    "SHIPPING": "Order",
    "SHIPPING_ADDRESS": "Order",
    "CONTACT": "General Support",
    "CONTACT_CUSTOMER_SERVICE": "General Support",
}
PAYMENT_FAMILIES = [
    "Two charges appeared for a single checkout",
    "My bank statement lists the same card payment twice",
    "The merchant debited me a second time for one basket",
    "I can see duplicate transactions for a purchase",
    "I paid for one purchase and was charged two times",
    "Charged twice by your store",
    "There are two settled debits from one payment",
    "Payment failed after the money was taken",
    "The card was charged although the order payment was rejected",
    "My transfer failed but the balance went down",
    "How do I resolve a duplicate payment",
    "Please investigate the duplicated card charge",
    "My money was debited multiple times",
    "A second charge came through for the same order",
    "One purchase resulted in two successful payments",
    "Both card transactions show as completed for one basket",
]
SUBSCRIPTION_FAMILIES = [
    "I want to turn off automatic renewal for my membership",
    "Where is the option to cancel my monthly plan",
    "Please stop charging me for Plus next month",
    "My subscription renewed after I thought I had cancelled",
    "Can I keep my benefits after cancelling the recurring plan",
    "I need to end my paid membership before the next bill",
    "What happens to the current subscription period when I cancel",
    "How much does the monthly Plus membership cost",
    "Is there a yearly subscription option",
    "Does your membership come with a free trial",
    "My automatic membership payment was declined",
    "Can I change the card used for subscription billing",
    "I need to update the payment method for my recurring plan",
    "Where can I see my next membership renewal date",
    "Will removing my account end the paid plan too",
    "I was billed for the membership twice this month",
    "How do I pause the automatic Plus charges",
    "Please help me unsubscribe from the paid service",
    "I am still paying for a plan I no longer use",
    "Can support check an unwanted subscription charge",
    "Why are my Plus benefits paused after renewal failed",
    "Is a refund automatic when I stop the membership",
    "When do my paid member benefits end",
    "The cancel renewal button is missing from my settings",
    "I cannot find subscription settings in my profile",
    "How do I prevent the next recurring debit",
    "Is my plan going to renew automatically every month",
    "Will changing my membership card move the billing date",
    "Can I get money back for the unused membership time",
    "I need help managing the Plus billing cycle",
    "Can I restart a cancelled monthly membership",
    "Do I lose Plus immediately after switching renewal off",
    "Is there a deadline for cancelling the next plan renewal",
    "I do not want to be charged another monthly fee",
    "Where can I find confirmation that renewal is disabled",
    "The membership cancellation did not go through",
    "I need to remove the old card from my monthly plan",
    "How do I pay an overdue recurring membership bill",
    "What is included in the paid subscription period",
    "My plan is renewing but I want to leave the service",
    "Please explain how the monthly membership is billed",
    "I accidentally signed up for the recurring paid plan",
    "Can I downgrade my paid membership",
    "My Plus membership keeps renewing without my intention",
    "How can I disable the subscription auto debit",
    "Why was another membership fee taken this morning",
    "I need assistance cancelling an ongoing paid plan",
    "Do I have to cancel Plus separately from deleting the account",
    "I cancelled renewal but my current benefits still work",
    "What happens if my membership card expires",
    "How can I avoid another Plus renewal charge",
    "Where is the unsubscribe control for the paid membership",
    "I want to change my monthly subscription",
    "My subscription payment failed and access has stopped",
    "Can I switch the recurring membership to a different card",
    "Can I ask support to review the latest renewal fee",
    "I want to know the policy for ending my paid plan",
    "Does cancelling the membership reverse this month's payment",
    "I no longer need Plus and want renewal disabled",
    "Is it possible to pay for a full year of Plus",
]


def main():
    raw_dir = ROOT / "data" / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    raw_path = raw_dir / FILE
    if not raw_path.exists():
        url = f"https://huggingface.co/datasets/{DATASET}/resolve/{REVISION}/{FILE}"
        response = requests.get(url, timeout=120)
        response.raise_for_status()
        raw_path.write_bytes(response.content)
    if hashlib.sha256(raw_path.read_bytes()).hexdigest() != RAW_SHA256:
        raise ValueError("Dataset checksum mismatch. Inspect the raw download before using it.")
    raw = pd.read_csv(raw_path)
    raw["category"] = raw["category"].str.upper().map(CATEGORY_MAP)
    raw.loc[raw.intent.eq("track_order"), "category"] = "Delivery"
    # Newsletter subscriptions are marketing opt-ins, not paid subscriptions.
    selected = raw.dropna(subset=["instruction", "category", "intent"]).copy()
    selected["text"] = selected["instruction"].map(normalize_text)
    before = len(selected)
    selected = selected[selected.text.str.len().between(8, 1000)].drop_duplicates("text")
    removed = before - len(selected)
    selected = selected.groupby("intent", group_keys=False).sample(n=160, random_state=SEED)
    selected["origin"] = "bitext_synthetic"
    selected["family"] = ""
    rows = selected[["text", "category", "intent", "origin", "family"]].to_dict("records")
    for i, text in enumerate(SUBSCRIPTION_FAMILIES):
        for prefix, suffix in [
            ("", ""),
            ("Hello, ", ". Can you help?"),
            ("Please help: ", " today"),
            ("I have a question: ", ", thanks"),
        ]:
            rows.append(
                {
                    "text": normalize_text(prefix + text + suffix),
                    "category": "Subscription",
                    "intent": "manage_paid_subscription",
                    "origin": "project_synthetic",
                    "family": f"subscription_{i:02d}",
                }
            )
    for i, text in enumerate(PAYMENT_FAMILIES):
        for prefix, suffix in [
            ("", ""),
            ("Hello, ", ". Can you help?"),
            ("Please help: ", " today"),
            ("I have a question: ", ", thanks"),
        ]:
            rows.append(
                {
                    "text": normalize_text(prefix + text + suffix),
                    "category": "Payment",
                    "intent": "duplicate_or_failed_payment",
                    "origin": "project_synthetic",
                    "family": f"payment_{i:02d}",
                }
            )
    data = pd.DataFrame(rows).drop_duplicates("text").sample(frac=1, random_state=SEED)
    data.to_csv(ROOT / "data" / "sample_tickets.csv", index=False)
    metadata = {
        "dataset": DATASET,
        "revision": REVISION,
        "license": "CDLA-Sharing-1.0",
        "upstream_is_synthetic": True,
        "raw_sha256": hashlib.sha256(raw_path.read_bytes()).hexdigest(),
        "raw_rows": len(raw),
        "invalid_or_duplicate_removed": removed,
        "sample_per_intent": 160,
        "seed": SEED,
        "rows": len(data),
        "category_mapping": CATEGORY_MAP,
        "intent_overrides": {"track_order": "Delivery"},
        "counts": data.category.value_counts().to_dict(),
        "origins": data.origin.value_counts().to_dict(),
        "excluded": "SUBSCRIPTION/newsletter_subscription: marketing opt-in is not a paid plan",
        "modifications": "Selected instruction/intent fields; normalized text; mapped labels; "
        "sampled intents; added 240 subscription and 64 payment examples. "
        "Corrected CANCEL/SHIPPING mappings and added duplicate-payment "
        "phrasing after the mandatory development examples exposed coverage gaps.",
    }
    (ROOT / "data" / "provenance.json").write_text(json.dumps(metadata, indent=2), "utf-8")
    print(json.dumps({"rows": len(data), "counts": metadata["counts"]}, indent=2))


if __name__ == "__main__":
    main()

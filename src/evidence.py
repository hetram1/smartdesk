"""Request facets and deterministic sentence-level evidence selection."""

import re
from dataclasses import dataclass

from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS

from src.retriever import SearchHit


def sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", text.strip()) if s.strip()]


def content_words(text: str) -> set[str]:
    return {
        w.rstrip("s") for w in re.findall(r"[a-z]{3,}", text.lower()) if w not in ENGLISH_STOP_WORDS
    }


def normalize_query(text: str) -> str:
    aliases = {
        r"\b(money cut|money deducted|money taken)\b": "payment deducted",
        r"\b(double charged|two charges|charged two times)\b": "duplicate payment twice",
        r"\b(never arrived|hasn't arrived|has not arrived|not turned up)\b": "late delivery",
        r"\b(customized|customised|custom made)\b": "personalized",
        r"\b(working days|work days)\b": "business days",
        r"\b(truck has left|truck left|already sent out)\b": "after dispatch",
        r"\b(broken|smashed|cracked)\b": "damaged",
        r"\b(money back|reimbursed|reimbursement)\b": "refund",
    }
    text = text.lower()
    if re.search(r"\btwice\b", text) and re.search(r"charg|payment|debit|money|purchase", text):
        text += " duplicate payment"
    for pattern, replacement in aliases.items():
        text = re.sub(pattern, replacement, text)
    return text


@dataclass(frozen=True)
class RequestFacet:
    name: str
    query: str
    category: str


def request_facets(message: str) -> list[RequestFacet]:
    text = normalize_query(message)
    facets = []

    def add(name: str, query: str, category: str):
        facets.append(RequestFacet(name, query, category))

    if re.search(r"\b(duplicate|two completed|two settled|two successful)\b", text):
        add(
            "duplicate_payment",
            "duplicate payments completed charges transaction references",
            "Payment",
        )
    elif re.search(
        r"\b(payment|pay|debit|deducted|checkout|bank|cards?|charge|charged|hold|authorization)\b",
        text,
    ) and not re.search(
        r"\b(subscription|membership|renew|renewal|plus|every month|recurring)\b", text
    ):
        failed = re.search(
            r"fail|error|didn.t go through|deduct|money taken|pending|hold|settled", text
        )
        methods = re.search(
            r"which.*cards?|payment methods|pay cash|pay using|accept|use to pay|can i pay", text
        )
        prefix = (
            "failed payments pending debit "
            if failed
            else "accepted payment methods "
            if methods
            else ""
        )
        add("payment", prefix + text, "Payment")
    if re.search(r"\bcancelled|\bcanceled", text) and re.search(
        r"no money|still.*money|money.*back", text
    ):
        text += " refund"
    if re.search(r"\b(refund|return|returns|personalized)\b", text):
        eligibility = bool(
            re.search(
                r"\b(return|returns|eligible|eligibility|personalized|unused|opened|hygiene)\b",
                text,
            )
        )
        add(
            "refund_eligibility" if eligibility else "refund_timing",
            text if eligibility else "refund processing approval timeline business days " + text,
            "Refund",
        )
        if re.search(
            r"\b(full refund|shipping fees|shipping fee|shipping cost|postage|reimburse)\b", text
        ):
            add(
                "refund_amount",
                "refund amount original shipping fees incorrect damaged item",
                "Refund",
            )
    if (
        re.search(r"\b(cancel|cancellation)\b", text)
        and re.search(r"\b(order|shipped|dispatch|parcel|shipping)\b", text)
        and not re.search(r"\b(cancelled|canceled)\b", text)
    ):
        add("order_cancellation", "order cancellation after shipped dispatch " + text, "Order")
        if re.search(r"\b(refund|money back)\b", text) and not any(
            f.name == "refund_eligibility" for f in facets
        ):
            add(
                "refund_eligibility",
                "return refund eligibility unused packaging personalized item",
                "Refund",
            )
    if re.search(r"\b(address|modify|modification)\b", text) and not re.search(
        r"\b(ceo|home address|executive|email address)\b", text
    ):
        add("order_change", "delivery address order changes before after dispatch " + text, "Order")
    if re.search(r"\b(parcel|package|delivery|shipment|shipping)\b", text) and not any(
        f.name in {"order_cancellation", "order_change", "refund_amount"} for f in facets
    ):
        if re.search(r"\b(damaged|damage)\b", text):
            add("damaged_delivery", "report damaged parcel packaging photos " + text, "Delivery")
        elif re.search(r"marked delivered|says delivered|delivered but|delivery scan", text):
            add(
                "missing_delivery",
                "missing parcel marked delivered not received reporting window",
                "Delivery",
            )
        else:
            add("delivery", text, "Delivery")
    if re.search(
        r"password|reset link|log.?in|sign.?in|registered email|unauthori.ed|account|profile", text
    ):
        clauses = re.split(r"\band\b|\balso\b|;", text)
        account_query = " ".join(
            c
            for c in clauses
            if re.search(r"password|reset|log.?in|sign.?in|email|account|profile", c)
        )
        add("account", account_query or text, "Account")
    if re.search(
        r"\b(subscription|membership|renew|renewal|plus|every month|recurring|monthly plan)\b", text
    ):
        clauses = re.split(r"\band\b|\balso\b|;", text)
        subscription_query = " ".join(
            c
            for c in clauses
            if re.search(r"subscription|membership|renew|plus|every month|recurring", c)
        )
        if re.search(
            r"\b(stop|cancel|cancelling|unsubscribe|end|disable)\b|turn off", subscription_query
        ) and not re.search(
            r"payment.*fail|fail.*payment|access.*stopp|stopp.*access", subscription_query
        ):
            subscription_query = "cancel subscription renewal benefits " + subscription_query
        add("subscription", subscription_query or text, "Subscription")
    if re.search(
        r"support.*(hours|available|respond|response)|supervisor|unresolved|complaint|feedback",
        text,
    ):
        add("support", text, "General Support")
    if any(f.name == "order_cancellation" for f in facets) and not re.search(
        r"how long|when|days|timeline", text
    ):
        facets = [f for f in facets if f.name != "refund_timing"]
    if any(f.name == "subscription" for f in facets) and not re.search(
        r"how long|when.*refund|refund.*days", text
    ):
        facets = [f for f in facets if f.name != "refund_timing"]
    if re.search(r"delet\w*.*account|account.*delet", text) and not re.search(
        r"\band\s+(i|please|want|need|cancel|stop)\b", text
    ):
        facets = [f for f in facets if f.name != "subscription"]
    return facets


def needs_clarification(message: str) -> bool:
    words = content_words(message) - {"please", "plz", "help", "issue", "problem"}
    if len(words) <= 1:
        return True
    return bool(re.fullmatch(r".*\b(issues?|problems?) with both [\w ]+[.!?]?", message.lower()))


def relevant_sentences(hit: SearchHit, question: str) -> list[str]:
    parts = sentences(hit.passage.text)
    if len(parts) <= 2:
        return parts
    query = content_words(normalize_query(question))
    capability = re.compile(
        r"copilot|knowledge base|only an authenticated|cannot (see|read|confirm|check)",
        re.IGNORECASE,
    )
    candidates = [i for i, s in enumerate(parts) if not capability.search(s)]
    if not candidates:
        return []
    overlap = {i: len(query & content_words(parts[i])) for i in candidates}
    best = max(candidates, key=lambda i: (overlap[i], -i))
    selected = {best}
    # Keep the section's main rule and nearby conditions. Never cut a sentence mid-rule.
    selected.add(candidates[0])
    condition = re.compile(
        r"\b(if|after|before|within|only|unless|except|excluded|not|no|until|expires|subject|must|never|avoid|depend|availability|confirmation)\b",
        re.IGNORECASE,
    )
    restriction = re.compile(
        r"\b(only|unless|except|excluded|must|never|avoid|requires?|subject to)\b", re.IGNORECASE
    )
    for i in candidates:
        if (
            restriction.search(parts[i])
            or condition.search(parts[i])
            and (overlap[i] > 0 or i <= best + 1)
        ):
            selected.add(i)
    if "refund" in hit.passage.section.lower() or "processing" in hit.passage.section.lower():
        selected.update(
            i
            for i in candidates
            if re.search(r"\bapproval\b|business days", parts[i], re.IGNORECASE)
        )
    # A short extract is preferred; conditions take precedence over the word budget.
    if best + 1 in candidates:
        selected.add(best + 1)
    return [parts[i] for i in sorted(selected)]


@dataclass(frozen=True)
class EvidenceUnit:
    id: str
    hit: SearchHit
    text: str


def evidence_units(hits: list[SearchHit], question: str) -> list[EvidenceUnit]:
    return [
        EvidenceUnit(f"{hit.passage.id}:{i}", hit, text)
        for hit in hits
        for i, text in enumerate(relevant_sentences(hit, question))
    ]


def sufficient(hit: SearchHit, query: str) -> bool:
    overlap = len(
        content_words(normalize_query(query))
        & content_words(hit.passage.text + " " + hit.passage.section)
    )
    return (
        (hit.score >= 0.40 and overlap >= 1)
        or (hit.lexical_score >= 0.18 and overlap >= 2)
        or (hit.lexical_score >= 0.20 and hit.score >= 0.30 and overlap >= 1)
    )


def policy_conflicts(passages: list) -> list[tuple[str, str, str]]:
    facts: dict[str, list[tuple[str, str]]] = {}
    for p in passages:
        for sentence in sentences(p.text):
            lower = sentence.lower()
            if (
                "order" in lower
                and "cancel" in lower
                and re.search(r"after.*(?:dispatch|shipp)", lower)
            ):
                value = "not allowed" if re.search(r"cannot|not|never", lower) else "allowed"
                facts.setdefault("order cancellation after dispatch", []).append((p.id, value))
            values = re.findall(r"\b\d+(?:\s*[–-]\s*\d+)?\s+(?:business|calendar) days\b", lower)
            if not values:
                continue
            if "refund" in lower and ("approv" in lower or "processing" in p.section.lower()):
                key = "refund processing business days"
            elif "shipping" in lower and "dispatch" in lower:
                key = "standard shipping after dispatch"
            elif "return" in lower and "delivery" in lower and "calendar days" in lower:
                key = "return window after delivery"
            else:
                continue
            facts.setdefault(key, []).append((p.id, values[0]))
    conflicts = []
    for key, rows in facts.items():
        for i, (left, value) in enumerate(rows):
            for right, other in rows[i + 1 :]:
                if left != right and value != other:
                    conflicts.append((left, right, key))
    return conflicts

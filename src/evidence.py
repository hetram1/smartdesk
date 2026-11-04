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
        r"\b(called off|call off)\b": "cancelled",
        r"\b(repayment|reimbursements?)\b": "refund",
        r"\b(send (?:it|the (?:unused )?item) back)\b": "return item",
        r"\b(unopened|unworn)\b": "unused original packaging",
        r"\b(carton|box|goods)\b": "parcel item",
        r"\b(crushed|fractured|shattered)\b": "damaged",
        r"\b(temporary hold|reservation|preauthorization|pre-authorisation)\b": "pending authorization",
        r"\b(double payment|double debit|double charge|billed twice)\b": "duplicate payment",
        r"\b(left the warehouse|left your warehouse|left the depot)\b": "after dispatch",
        r"\b(still at the warehouse|not sent out|not shipped yet)\b": "before dispatch",
        r"\b(edited|edit|amend|amended)\b": "modify",
        r"\b(purchase confirmation|receipt email)\b": "order confirmation",
        r"\b(reset url|recovery link)\b": "password reset link",
        r"\b(a second time|second use)\b": "twice",
        r"\b(stranger|intruder|hacked|hacker)\b": "unauthorized access",
        r"\b(someone senior|manager|senior agent)\b": "supervisor",
        r"\b(work week|weekdays)\b": "Monday Friday support hours",
        r"\b(help team|help desk|helpdesk)\b": "support",
        r"\b(disable|ending|end|unsubscribe)\b": "cancel",
        r"\b(switched off|switch off|prevent)\b": "cancel",
        r"\b(bounced)\b": "failed",
        r"\b(remove|erase|close) (my |the )?(account|profile)\b": "delete account",
    }
    text = text.lower()
    if re.search(r"\btwice\b", text) and re.search(r"charg|payment|debit|money|purchase", text):
        text += " duplicate payment"
    for pattern, replacement in aliases.items():
        if (
            replacement == "late delivery"
            and re.search(r"email|confirmation|reset link", text)
            and not re.search(r"parcel|package|shipment", text)
        ):
            continue
        text = re.sub(pattern, replacement, text)
    return text


@dataclass(frozen=True)
class RequestFacet:
    name: str
    query: str
    category: str
    section: str | None = None


def request_facets(message: str) -> list[RequestFacet]:
    text = normalize_query(message).replace("-", " ")
    facets: list[RequestFacet] = []

    def has(pattern):
        return bool(re.search(pattern, text))

    def add(name, section, category):
        if not any(f.name == name for f in facets):
            facets.append(RequestFacet(name, section, category, section))

    subscription = has(
        r"\b(subscription|membership|renew\w*|plus|every month|recurring|monthly plan|paid plan)\b"
    )
    deleting = has(r"delet\w*.*(?:account|profile)|(?:account|profile).*delet")
    cancellation = has(r"\b(cancel|cancellation|cancelling)\b")
    refund = has(r"\b(refund\w*|return\w*|personalized)\b") or has(
        r"(?:whole|entire) amount.*(?:back|shipping)"
    )
    amount = (
        has(r"\b(full|whole|entire) (?:refund|amount)|postage|original shipping|shipping fee")
        and refund
    )
    return_item = has(r"\b(return|returns|unused|personalized|hygiene|send back)\b")
    simple_cancel_or_return = (
        cancellation
        and return_item
        and not has(r"refund|money|unused|eligib|personalized|hygiene|days|packaging")
    )
    if simple_cancel_or_return:
        return_item = False
    if has(r"\bapprov\w*\b|\bclock\b") and has(
        r"refund|return|credit|paid|payment method|bank account"
    ):
        return_item = False
    duplicate = has(r"\b(duplicate|two completed|two settled|two successful)\b") or (
        has(r"pending|authorization|hold") and has(r"double|another|beside|alongside|two.*charges")
    )
    if duplicate:
        add("duplicate_payment", "Duplicate payments", "Payment")
    elif not subscription and has(
        r"\b(payment|pay|debit|deducted|checkout|bank|cards?|charge|charged|hold|authorization)\b"
    ):
        if has(
            r"which.*cards?|payment methods|pay cash|pay using|accept|use to pay|can i pay|declin|force.*through"
        ):
            add("payment_methods", "Accepted payment methods", "Payment")
        elif has(r"fail|error|didn.t go through|deduct|pending|hold|debit"):
            add("failed_payment", "Failed payments and pending debits", "Payment")
    if refund and not subscription:
        if return_item:
            add("refund_eligibility", "Refund eligibility", "Refund")
        if amount:
            add("refund_amount", "Refund amount", "Refund")
        if not return_item and not amount and not cancellation:
            add("refund_timing", "Refund processing", "Refund")
        elif has(r"how long|when.*refund|refund.*(?:days|timeline|approval)|clock start"):
            add("refund_timing", "Refund processing", "Refund")
    if (
        has(r"\bcancelled|\bcanceled")
        and has(r"waiting|still|cash|money|refund")
        and not subscription
    ):
        add("refund_timing", "Refund processing", "Refund")
    if (
        cancellation
        and not subscription
        and has(r"\b(order|purchase|shipped|dispatch|parcel|shipping)\b")
    ):
        add("order_cancellation", "Order cancellation", "Order")
        if refund and not simple_cancel_or_return:
            add("refund_eligibility", "Refund eligibility", "Refund")
    if has(r"\b(address|modify|modification)\b") and not has(
        r"ceo|executive|email address|home address|return.*address|address.*return"
    ):
        add("order_change", "Delivery address and order changes", "Order")
    if (
        has(r"confirmation|confirming|receipt")
        and has(r"order|purchase|checkout|inbox")
        and not has(r"cancel|subscription|renew")
        and not any(f.name == "failed_payment" for f in facets)
    ):
        add("order_confirmation", "Order confirmation", "Order")
    damaged = has(r"\b(damaged|damage)\b")
    if damaged and has(r"parcel|package|item|delivery|arrived|goods"):
        add("damaged_delivery", "Report a damaged parcel", "Delivery")
    elif has(r"marked delivered|says delivered|delivered but|delivery scan"):
        add("missing_delivery", "Missing parcel marked delivered", "Delivery")
    elif has(
        r"shipping.*(?:free|charge|cost|coverage)|(?:free|charge|cost).*shipping|ship outside|international|express|within india|deliver.*\bto\b|geographic"
    ):
        add("shipping_coverage", "Shipping coverage", "Delivery")
    elif has(r"\b(late|delay\w*|estimate\w*|tracking|never arrived|not received)\b") or (
        has(r"\b(delivery|shipment|shipping|package|parcel)\b") and not facets
    ):
        add("late_delivery", "Late delivery", "Delivery")
    if deleting:
        add("account_deletion", "Account deletion", "Account")
    if has(r"unauthori.ed|without permission|compromis|someone.*access|stranger|intruder"):
        add("account_compromise", "Suspected account compromise", "Account")
    elif has(r"password|reset link|reset url|log.?in|sign.?in|registered email"):
        add("password_reset", "Password reset", "Account")
    if subscription and (not deleting or has(r"\band\b.*\b(cancel|stop|turn off)\b")):
        if has(
            r"(?:change|update|replace).*card|card.*(?:change|update)|payment method|billing date.*change"
        ):
            add("subscription_card", "Change subscription payment method", "Subscription")
        if has(
            r"cancel|stop.*(?:renew|money|taking|billing)|turn off|automatic.*refund|refund.*automatic"
        ) and not has(r"fail.*payment|payment.*fail|access.*stopp|stopp.*access"):
            add("subscription_cancel", "Cancel subscription renewal", "Subscription")
        if not any(f.name.startswith("subscription_") for f in facets) or has(
            r"how much|price|cost|annual|free trial"
        ):
            add("subscription_billing", "Subscription billing", "Subscription")
    if has(r"supervisor|unresolved|not resolved|escalat"):
        add("support_escalation", "Supervisor review of an unresolved case", "General Support")
    elif has(r"feedback|complaint") and not has(r"support.*(?:hour|respond|response)"):
        add("support_feedback", "Feedback", "General Support")
    elif has(
        r"support.*(?:hours|available|respond|response)|weekends|work week|initial reply|first.*response|first.*reply|business day.*(?:promise|solve)|sensitive details|what details.*(?:provide|contact)|when.*support|support.*when"
    ):
        add("support_hours", "Support hours and response times", "General Support")
    if has(
        r"can you (?:actually )?(?:issue|create|access|cancel)|only explain policy|what can (?:you|this assistant) do"
    ):
        facets = [
            RequestFacet(
                "capabilities",
                "Scope of this knowledge base",
                "General Support",
                "Scope of this knowledge base",
            )
        ]
    return facets


def requested_details(message: str) -> list[tuple[str, str]]:
    """Specific capabilities need explicit evidence, not just a broad category match."""
    text = normalize_query(message)
    requirements = [
        (
            r"two.?factor|two.?step|\b2fa\b|multi.?factor|authenticator",
            r"two.?factor|two.?step|\b2fa\b|multi.?factor|authenticator",
            "authentication feature",
        ),
        (
            r"discount|coupon|promo code|student|concession",
            r"(?s)(?=.*\bstudents?\b)(?=.*(?:discount|concession))"
            if re.search(r"\bstudent\b", text)
            else r"discount|coupon|promo code|concession",
            "discount or concession",
        ),
        (
            r"(?:return|returns).*(?:street address|warehouse|mail|post)|(?:warehouse|mail|street address).*return",
            r"(?:return|returns).*(?:address|warehouse)|(?:address|warehouse).*return",
            "return destination",
        ),
    ]
    return [(name, support) for request, support, name in requirements if re.search(request, text)]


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
        r"assistant|knowledge base|only an authenticated|cannot (see|read|confirm|check)",
        re.IGNORECASE,
    )
    candidates = [i for i, s in enumerate(parts) if not capability.search(s)]
    if hit.passage.section == "Scope of this knowledge base":
        return parts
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
    # Subscription cancellation's billing-period and no-automatic-refund rules are inseparable.
    if hit.passage.section == "Cancel subscription renewal":
        selected.update(candidates)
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

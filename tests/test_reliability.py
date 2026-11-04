"""Regression contracts for actual routing, answerability, and covered policy requests."""

import json
from dataclasses import replace

import pytest

from src.challenge_evaluation import traceable
from src.config import DEPARTMENTS, ROOT
from src.llm_service import LLMService
from src.pipeline import SupportPipeline
from src.retriever import Retriever, policy_paths


@pytest.mark.parametrize(
    "message,category,department",
    [
        ("When will I get my refund?", "Refund", "Billing and Refunds"),
        ("I was charged twice for one purchase", "Payment", "Payments"),
        ("My delivery is late", "Delivery", "Shipping and Logistics"),
        ("Cancel my order before dispatch", "Order", "Order Management"),
        ("I forgot my account password", "Account", "Account Security"),
        ("Please cancel my subscription renewal", "Subscription", "Subscription Services"),
        ("I want to provide feedback", "General Support", "Customer Support"),
    ],
)
def test_all_seven_real_predictions_use_department_mapping(pipeline, message, category, department):
    prediction = pipeline.classifier.predict(message)
    assert prediction.category == category
    assert prediction.department == department == DEPARTMENTS[category]


def test_department_mapping_is_read_during_prediction(pipeline, monkeypatch):
    monkeypatch.setitem(DEPARTMENTS, "Account", "Temporary test route")
    assert (
        pipeline.classifier.predict("I forgot my account password").department
        == "Temporary test route"
    )


def test_high_scoring_wrong_route_is_reviewed_against_policy_topic(pipeline):
    real = pipeline.classifier.predict("Reset my password")

    class WrongClassifier:
        def predict(self, text):
            return replace(
                real,
                category="Delivery",
                department=DEPARTMENTS["Delivery"],
                confidence=0.99,
                margin=0.98,
                needs_review=False,
            )

    result = SupportPipeline(WrongClassifier(), pipeline.retriever).analyze("Reset my password")
    assert result.needs_human_review
    assert any("route differs" in reason for reason in result.review_reasons)
    assert result.sources[0].section == "Password reset"


def test_uncertain_real_prediction_keeps_review_and_alternatives(pipeline):
    result = pipeline.analyze("payment account help refund delivery")
    assert result.needs_human_review
    assert len(result.classifier_alternatives) == 3
    assert result.classifier_margin >= 0


@pytest.mark.parametrize(
    "message,sections,facts",
    [
        (
            "The unopened goods are unused. How can I send the item back?",
            {"Refund eligibility"},
            ["30 calendar days", "original packaging"],
        ),
        (
            "A settled charge sits alongside a temporary hold; is that a duplicate?",
            {"Duplicate payments"},
            ["not necessarily", "verify"],
        ),
        (
            "The carton and contents are shattered. What proof is required?",
            {"Report a damaged parcel"},
            ["photos", "48 hours"],
        ),
        (
            "How can a manager review an unresolved complaint?",
            {"Supervisor review of an unresolved case"},
            ["case reference", "does not guarantee"],
        ),
        (
            "My paid plan is ending; is repayment automatic?",
            {"Cancel subscription renewal"},
            ["does not automatically refund"],
        ),
        (
            "I need to replace my Plus card and turn off automatic renewal",
            {"Change subscription payment method", "Cancel subscription renewal"},
            ["does not change the billing date", "paid billing period"],
        ),
        (
            "Erase my account and stop my membership renewal too",
            {"Account deletion", "Cancel subscription renewal"},
            ["identity", "confirmation"],
        ),
        (
            "A return was approved last week. Where is the money normally sent?",
            {"Refund processing"},
            ["original payment method", "approval"],
        ),
        (
            "What can this assistant do?",
            {"Scope of this knowledge base"},
            ["cannot access accounts", "issue refunds"],
        ),
    ],
)
def test_repaired_requests_with_real_models(pipeline, message, sections, facts):
    result = pipeline.analyze(message)
    assert not result.abstained
    assert sections <= {s.section for s in result.sources}
    assert all(fact in result.answer for fact in facts)
    assert traceable(result.to_dict())


@pytest.mark.parametrize(
    "message",
    [
        "Do students get a subscription discount?",
        "Where is two-factor authentication enabled?",
        "What street address accepts returns by mail?",
    ],
)
def test_missing_specific_features_do_not_borrow_related_policies(pipeline, message):
    result = pipeline.analyze(message)
    assert result.abstained and not result.sources and result.needs_human_review
    assert result.missing_policy_topics


@pytest.mark.parametrize(
    "question,policy,section,fact",
    [
        (
            "Do students get a subscription discount?",
            "# Student discounts\nStudents receive a subscription discount after support verifies eligibility.",
            "Student discounts",
            "verifies eligibility",
        ),
        (
            "How do I enable two-factor authentication?",
            "# Two-factor authentication\nEnable two-factor authentication from Settings, Security, then scan the authenticator QR code.",
            "Two-factor authentication",
            "scan the authenticator",
        ),
        (
            "What warehouse address should a return parcel be mailed to?",
            "# Return destination\nMail return parcels only to the warehouse address supplied in the approved return email.",
            "Return destination",
            "approved return email",
        ),
    ],
)
def test_explicit_uploaded_evidence_can_answer_new_features(
    pipeline, tmp_path, question, policy, section, fact
):
    path = tmp_path / "additional.md"
    path.write_text(policy, "utf-8")
    retriever = Retriever(pipeline.retriever.embedder, policy_paths() + [path], tmp_path / "index")
    result = SupportPipeline(pipeline.classifier, retriever).analyze(question)
    assert not result.abstained and section in {s.section for s in result.sources}
    assert fact in result.answer and traceable(result.to_dict())


def test_known_original_challenge_failures_remain_recorded():
    report = json.loads((ROOT / "reports/challenge_v1.json").read_text("utf-8"))
    assert report["summary"]["end_to_end_proxy_passes"] == 49
    assert report["summary"]["false_abstentions"] == 12
    assert report["summary"]["correct_abstentions"] == 21


def test_missing_feature_never_reaches_generation(pipeline, monkeypatch):
    def must_not_generate(*args, **kwargs):
        pytest.fail("Insufficient evidence was sent to a generation provider")

    service = LLMService("local")
    monkeypatch.setattr(service, "generate", must_not_generate)
    result = SupportPipeline(pipeline.classifier, pipeline.retriever, service).analyze(
        "Enable two-factor authentication"
    )
    assert result.abstained


def test_generic_discount_does_not_establish_student_eligibility(pipeline, tmp_path):
    path = tmp_path / "promotion.md"
    path.write_text(
        "# Discounts\nA discount coupon is available for damaged packaging, subject to support review.",
        "utf-8",
    )
    retriever = Retriever(pipeline.retriever.embedder, policy_paths() + [path], tmp_path / "index")
    result = SupportPipeline(pipeline.classifier, retriever).analyze(
        "Is there a student subscription discount?"
    )
    assert result.abstained and not result.sources


def test_partial_answer_names_missing_feature_without_inventing_it(pipeline):
    result = pipeline.analyze("Reset my password and also enable two-factor authentication")
    assert result.abstained and result.partial and result.needs_human_review
    assert {s.section for s in result.sources} == {"Password reset"}
    assert "could not verify every part" in result.answer

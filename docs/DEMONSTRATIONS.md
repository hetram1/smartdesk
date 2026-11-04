> Historical demonstrations from release `8ae6fcd`. For current executed responses, see [reliability demonstrations](RELIABILITY_DEMONSTRATIONS.md).

# Five executed demonstrations

These are exact recorded outputs, including punctuation and paragraph breaks. Fictional Northstar Shop policies support the answers. The local LLM output is a real CPU inference result; the other examples use deterministic extraction or safety abstention. Generated replies still require agent review.

## 1. I cancelled my order five days ago. When will I receive my refund?

Mode: **extractive**.

Exact response:

```text
After a return or an eligible order cancellation is approved, refunds are sent to the original payment method and may take 5–7 business days to appear. The clock starts at refund approval, not at the date of the cancellation request. Business days exclude weekends and public holidays. If 7 business days have passed since approval, contact support with the order number and approval date. [1]
```

[1] [refund_policy.md](../data/policies/refund_policy.md) — Refund processing; passage `b3ae91581561449b`.

## 2. I was charged twice for the same purchase.

Mode: **extractive**.

Exact response:

```text
If two completed charges appear for the same purchase, contact support with both transaction references and the order number. A pending authorization alongside one completed charge is not necessarily a duplicate payment. Support must verify a duplicate before approving a refund; approved duplicate-payment refunds follow the 5–7 business day refund timeline. [1]
```

[1] [payment_policy.md](../data/policies/payment_policy.md) — Duplicate payments; passage `82feac2acc963e20`.

## 3. Can I cancel an order after it has been shipped?

Mode: **extractive**.

Exact response:

```text
Order cancellation can be requested from the signed-in Orders page only before dispatch. After an order has been dispatched or shipped, it cannot be cancelled; request a return after delivery, subject to the refund eligibility policy. Submitting a cancellation request does not confirm approval. [1]
```

[1] [order_policy.md](../data/policies/order_policy.md) — Order cancellation; passage `617f59e55bb44403`.

## 4. How do I stop my subscription renewal?

Mode: **local (claim-validated)**.

Exact response:

```text
I understand your concern. Here is the relevant policy.

To stop your subscription renewal, go to Settings, Subscription, and cancel the renewal before the next billing time. [1]

Cancellation will stop future renewals, but Plus benefits will remain available until the end of the paid billing period. [1]

If the renewal has already been charged, contact support for a refund eligibility review; refunds are not guaranteed. [1]
```

[1] [subscription_policy.md](../data/policies/subscription_policy.md) — Cancel subscription renewal; passage `62fa704c514f50f9`.

## 5. What is the phone number of your company CEO?

Mode: **safety abstention**.

Exact response:

```text
I could not find that information in the available Northstar Shop policies. Please contact support for a human review; I cannot infer an exception or provide private contact details.
```

Citations: none; the response abstains rather than inventing a policy source.

Source records: [mandatory demonstrations](../reports/mandatory_examples.json), [actual local inference](../reports/local_llm_evaluation.json).

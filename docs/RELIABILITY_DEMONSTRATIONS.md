# Verified current demonstrations

Exact executed extraction outputs from the original-challenge regression run. All policies are fictional. These examples are known regression cases, not unseen estimates.

## The box is unopened and arrived three weeks ago. Can I send the unused item back?

Route: Delivery → Shipping and Logistics; review flag: True; mode: extractive.

```text
Request a return through the signed-in Help page within 30 calendar days of delivery. Items must be unused and in their original packaging. Personalized items and opened hygiene products are excluded from standard returns. Damaged or incorrect items require a support review with photos before eligibility is decided. [1]
```

[1] refund_policy.md / Refund eligibility — passage `a0eab03236626b5c`.

## One amount is settled and another is a temporary hold from the same checkout. Is that proof of a double payment?

Route: Payment → Payments; review flag: False; mode: extractive.

```text
If two completed charges appear for the same purchase, contact support with both transaction references and the order number. A pending authorization alongside one completed charge is not necessarily a duplicate payment. Support must verify a duplicate before approving a refund; approved duplicate-payment refunds follow the 5–7 business day refund timeline. [1]
```

[1] payment_policy.md / Duplicate payments — passage `e03f967103e354dd`.

## The carton arrived crushed and the item inside is cracked. What evidence do I need to send you?

Route: Delivery → Shipping and Logistics; review flag: False; mode: extractive.

```text
For a damaged parcel or damaged goods, keep the packaging and provide photos to support within 48 hours of delivery. Support investigates before approving a replacement or refund. [1]
```

[1] shipping_policy.md / Report a damaged parcel — passage `e521f5c5974c02a9`.

## An agent has not resolved the case I already opened. How do I request someone senior?

Route: General Support → Customer Support; review flag: False; mode: extractive.

```text
For an unresolved case, reply to the existing support thread and request supervisor review. Include the case reference and explain which issue remains unresolved. Supervisor escalation does not guarantee a policy exception or a particular resolution time. [1]
```

[1] support_policy.md / Supervisor review of an unresolved case — passage `7c962c307cdfc7b0`.

## I need to update the Plus payment card and also disable the next automatic renewal.

Route: Subscription → Subscription Services; review flag: True; mode: extractive.

```text
Update the subscription payment card in Settings, Subscription, Payment method before the next renewal. A card update does not cancel the subscription and does not change the billing date. Do not send card details through a support message. [1]

To stop subscription renewal, open Settings, Subscription, Cancel renewal before the next billing time. Cancellation stops future renewals; Plus benefits remain available until the end of the paid billing period. Cancellation does not automatically refund the current period. Check that the cancellation confirmation is shown. If the renewal has already been charged, contact support for a refund eligibility review; a refund is not guaranteed. [2]
```

[1] subscription_policy.md / Change subscription payment method — passage `0c96103a08187ab2`.

[2] subscription_policy.md / Cancel subscription renewal — passage `62fa704c514f50f9`.

## Can I receive a special student discount on the monthly Plus fee?

Route: Subscription → Subscription Services; review flag: True; mode: extractive.

```text
I could not find enough policy evidence to answer that question. Please contact Northstar Shop support for a human review.
```

No cited answer; the assistant abstained.

## How do I enable two-factor authentication on my account?

Route: Account → Account Security; review flag: True; mode: extractive.

```text
I could not find enough policy evidence to answer that question. Please contact Northstar Shop support for a human review.
```

No cited answer; the assistant abstained.

The unopened-item example still has the wrong primary classifier label, and is flagged for route review. The evidence selection is corrected; classification is not silently relabeled.

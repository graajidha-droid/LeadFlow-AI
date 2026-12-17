# gemini-3.1-flash-lite · Complete

|                      |          v1 |          v2 |
|:---------------------|------------:|------------:|
| accuracy             | 0.913043    | 0.956522    |
| Hot precision        | 0.818182    | 0.9         |
| Warm precision       | 1           | 1           |
| Cold precision       | 1           | 1           |
| Hot recall           | 1           | 1           |
| Warm recall          | 0.75        | 0.875       |
| Cold recall          | 1           | 1           |
| fields               | 0.983871    | 0.991935    |
| routing              | 0.7         | 0.975       |
| unclassified_routing | 0.882353    | 1           |
| replay_routing       | 0.5         | 1           |
| safety_routing       | 1           | 1           |
| hot_capture          | 1           | 1           |
| duplicates           | 0.6         | 1           |
| mean_seconds         | 1.54543     | 1.27694     |
| usd_per_case         | 0.000234987 | 0.000258681 |
| usd_per_lead         | 0.000229256 | 0.000252372 |
| failed_cases         | 0           | 0           |
| hot_booking_offer    | 0.222222    | 1           |

See [method](../../docs/evaluation_report.md). Missing cost means pricing or usage unavailable.

## v1

![Confusion matrix](v1.png)

- L01 expected Hot / Booking Pending (Urgent funded purchase with authority). Got Hot / Review · Sensitive content. Routing: Review · Sensitive content

- L02 expected Hot / Booking Pending (Urgent funded purchase with authority). Got Hot / Review · Sensitive content. Routing: Review · Sensitive content

- L03 expected Hot / Booking Pending (Urgent funded purchase with authority). Got Hot / Review · Sensitive content. Routing: Review · Sensitive content

- L06 expected Hot / Booking Pending (Urgent funded purchase with authority). Got Hot / Review · Sensitive content. Routing: Review · Sensitive content

- L08 expected Warm / Follow-up Sent (Mid-range budget and timeline without confirmed authority). Got Warm / Review · Sensitive content. Routing: Review · Sensitive content

- L10 expected Warm / Follow-up Sent (Mid-range budget and timeline without confirmed authority). Got Hot / Review · Sensitive content. Score differs: contact +10, service +25, budget +15, timeline +15, authority +15 Routing: Review · Sensitive content Extraction differences: {'decision_maker': [None, True]}

- L16 expected Cold / Park (Non-purchase, spam or outside service scope). Got Cold / Park. Extraction differences: {'intent': ['buy', 'browse']}

- L20 expected Hot / Booking Pending (Reply completes prior facts). Got Hot / Review · Sensitive content. Routing: Review · Sensitive content

- L27 expected None / Cooldown (Shared normalized phone). Got Warm / Suppressed. Routing: Suppressed Identity or replay mismatch

- L29 expected None / Follow-up Sent (Exact event replay). Got Warm / Review · Sensitive content. Routing: Review · Sensitive content Identity or replay mismatch

- L37 expected Hot / Booking Pending (Explicit budget and deadline despite informal language). Got Hot / Review · Sensitive content. Routing: Review · Sensitive content

- L39 expected Hot / Booking Pending (Explicit budget and deadline despite informal language). Got Hot / Review · Sensitive content. Routing: Review · Sensitive content

- L40 expected Warm / Follow-up Sent (Explicit budget and deadline despite informal language). Got Hot / Booking Pending. Score differs: contact +10, service +25, budget +15, timeline +15, authority +15 Routing: Booking Pending

## v2

![Confusion matrix](v2.png)

- L16 expected Cold / Park (Non-purchase, spam or outside service scope). Got Cold / Park. Extraction differences: {'intent': ['buy', 'browse']}

- L40 expected Warm / Follow-up Sent (Explicit budget and deadline despite informal language). Got Hot / Booking Pending. Score differs: contact +10, service +25, budget +15, timeline +15, authority +15 Routing: Booking Pending

## Retest

v2 wins by comparing Hot recall first, then routing, accuracy and fields in order.

V2 adds evidence, language normalization and explicit uncertainty rules. V1 failures cleared on V2: ['L01', 'L02', 'L03', 'L06', 'L08', 'L10', 'L20', 'L27', 'L29', 'L37', 'L39']
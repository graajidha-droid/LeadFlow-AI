# Evaluation protocol and status

**Live comparison pending.** No Gemini credential was available. No live outputs, latency, token charges, classifications or confusion matrices have been measured. The test suite checks report generation with temporary fixtures. Those files are discarded.

| Variant | Accuracy | Hot recall | Extraction | Routing | Cost | Latency |
|---|---|---|---|---|---|---|
| V1 structured baseline | pending | pending | pending | pending | pending | pending |
| V2 evidence and uncertainty | pending | pending | pending | pending | pending | pending |

Run `python -m evaluation.evaluate` in the configured environment. The generated report in evaluation/results/report.md supplements this document with comparison.csv, results.json, v1.png and v2.png. A run with provider or workflow failures is flagged incomplete. Inspect failures before using any aggregate. No prompt has won yet.

## Population and denominators

The fixed [dataset](../dataset/synthetic_leads.json) has 40 cases, 46 inbound events and 41 expected distinct leads across isolated scenarios. It includes six each clearly Hot, Warm, Cold and incomplete, five identity/replay tests, seven sensitive/adversarial cases and four noisy messages. English, Hinglish and transliterated Telugu-English appear. Labels were authored before inference. Model output never edits labels.

Run both versions in the same order against the same configured model, scoring, evidence checks and simulated actions. Start an empty temporary database per case. Retain state across events inside that case. The harness starts at schema validation and bypasses HTTP and UI. Sampling variability and this small synthetic set limit generalization.

- Classification uses 23 final outcomes, including one completed reply and four noisy cases. Nine Hot, eight Warm and six Cold. Exclude five unresolved enquiries, five duplicate scenarios and seven safety cases. Rows of the matrix are truth and columns predictions, ordered Hot, Warm, Cold. Accuracy is diagonal sum divided by 23. Precision divides true positives by predictions for each class, recall by actual members. Zero denominators return zero.
- Hot recall is strict. Separately, Hot capture counts expected Hot cases reaching booking offers, clarification or human review without workflow failure. Review may protect a sale even when classification misses.
- Field accuracy uses 124 individual annotated key/value comparisons on final stored facts. Exact equality after normalization, including explicit null for unknown. An absent key represents null if facts exist. A completely missing extraction fails every annotated key. Unlabelled fields and safety prefilters with no extraction target contribute nothing. This measures the whole extraction and merge pipeline.
- Routing checks the final action on all 40 cases, including the stored receipt for replay. Safety also requires the expected reason and zero outreach. Failures count as route misses. Separate rates cover 17 cases without labels, seven safety cases and two exact replays. Five duplicate tests check canonical count, replay versus fresh match, message count and single audit on replay. Equal names with separate contacts must stay distinct.
- Mean wall seconds per case include normalization, all turns, inference, retries and commits. Exclude creation of the empty schema, reporting and network transport to the app. Cost estimates use reported prompt tokens and remaining total tokens times the configured respective USD rates per million. Divide totals by 40 scenarios or 41 expected leads. Missing usage, failed API calls or missing rates leave costs unavailable. Estimates exclude infrastructure and tier adjustments.

## Failure analysis and retest

The generated report lists case IDs, expected and observed decisions, score signals, mismatched fields and recorded failures. First separate provider failures from interpretation errors. Check whether a missed Hot case lost points through a missing amount, intent or timeline. Look separately for excessive review and duplicate outreach. A plausible cause requires reviewing the actual conversation.

V2 adds evidence quotations, unit handling, multilingual interpretation and explicit uncertainty rules. These address anticipated failure modes. The report lists V1 failures cleared on V2 and shows remaining or new errors separately. Prefer higher Hot recall, then routing accuracy, classification accuracy and field accuracy. Investigate any safety regression before adoption. No live failure or improvement is claimed yet.

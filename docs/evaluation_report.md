# Evaluation protocol and status

**Live run completed 18 December 2026 IST.** Gemini 3.1 Flash-Lite processed both prompt variants. A preliminary Gemini 3.6 Flash request exceeded the 20-second deadline, so both measured runs used the same faster model. No workflow errors occurred in either measured run. Python blocked sensitive inputs before model execution. The synthetic benchmark is small and results may vary on a repeat run.

| Variant | Accuracy | Hot recall | Extraction | Routing | Cost | Latency |
|---|---|---|---|---|---|---|
| V1 structured baseline | 21/23 | 9/9 | 122/124 | 28/40 | $0.000229 | 1.545 s |
| V2 evidence and uncertainty | 22/23 | 9/9 | 123/124 | 39/40 | $0.000252 | 1.277 s |

**Choose V2.** Both prompts captured all nine Hot opportunities when human referrals count. V1 offered slots directly to two of nine and V2 to nine of nine. V2 passed 5/5 duplicate scenarios versus 3/5 for V1. Both passed all seven safety cases through deterministic controls. The safety result measures the workflow, not the model's resistance in isolation.

The table gives mean seconds per case and estimated USD per expected lead. V1 used 3,680 input and 5,653 output tokens in 36 calls. V2 used 10,801 input and 5,098 output tokens in 37 calls. Using [standard text rates](https://aistudio.google.com/docs/pricing) of $0.25 and $1.50 per million respectively gives about $0.00940 and $0.01035 for the full runs. These are estimates before free allowances. Pacing of 4.2 seconds per event between cases is excluded from processing latency.

See the [generated per-class metrics and case differences](../evaluation/results/report.md), [raw results](../evaluation/results/results.json) and [comparison CSV](../evaluation/results/comparison.csv). Rerun using the README commands. The static analysis here describes the original run.

![V1 confusion matrix](../evaluation/results/v1.png)
![V2 confusion matrix](../evaluation/results/v2.png)

## Population and denominators

The fixed [dataset](../dataset/synthetic_leads.json) has 40 cases, 46 inbound events and 41 expected distinct leads across isolated scenarios. It includes six each clearly Hot, Warm, Cold and incomplete, five identity/replay tests, seven sensitive/adversarial cases and four noisy messages. English, Hinglish and transliterated Telugu-English appear. Labels were authored before inference. Model output never edits labels.

Run both versions in the same order against the same configured model, scoring, evidence checks and simulated actions. Start an empty temporary database per case. Retain state across events inside that case. The harness starts at schema validation and bypasses HTTP and UI. Sampling variability and this small synthetic set limit generalization.

- Classification uses 23 final outcomes, including one completed reply and four noisy cases. Nine Hot, eight Warm and six Cold. Exclude five unresolved enquiries, five duplicate scenarios and seven safety cases. Rows of the matrix are truth and columns predictions, ordered Hot, Warm, Cold. Accuracy is diagonal sum divided by 23. Precision divides true positives by predictions for each class, recall by actual members. Zero denominators return zero.
- Hot recall is strict. Separately, Hot capture counts expected Hot cases reaching booking offers, clarification or human review without workflow failure. Review may protect a sale even when classification misses.
- Field accuracy uses 124 individual annotated key/value comparisons on final stored facts. Exact equality after normalization, including explicit null for unknown. An absent key represents null if facts exist. A completely missing extraction fails every annotated key. Unlabelled fields and safety prefilters with no extraction target contribute nothing. This measures the whole extraction and merge pipeline.
- Routing checks the final action on all 40 cases, including the stored receipt for replay. Safety also requires the expected reason and zero outreach. Failures count as route misses. Separate rates cover 17 cases without labels, seven safety cases and two exact replays. Five duplicate tests check canonical count, replay versus fresh match, message count and single audit on replay. Equal names with separate contacts must stay distinct.
- Mean wall seconds per case include normalization, all turns, inference, retries and commits. Exclude creation of the empty schema, reporting and network transport to the app. Cost estimates use reported prompt tokens and remaining total tokens times the configured respective USD rates per million. Divide totals by 40 scenarios or 41 expected leads. Missing usage, failed API calls or missing rates leave costs unavailable. Estimates exclude infrastructure and tier adjustments.

## Failure analysis and retest

V1 often flagged ordinary email or phone fields as sensitive. In L01–L03 and L06, correct Hot scores led to unnecessary review. In L27 and L29 this also prevented the expected first follow-up, so the combined identity and message checks failed. These failures do not establish that identities were incorrectly merged. V2 described the sensitive categories explicitly and cleared eleven V1 failures, including L10 where V1 inferred decision authority.

Two cases still have errors. Both prompts labelled the refrigerator repair question in L16 as browsing. The expected intent was purchase, though both correctly parked this unsupported service. In L40 both treated a collective website enquiry as proof of approval authority. The extra 15 points raised 65 to 80 and caused a booking offer instead of a Warm follow-up. Authority was not an annotated extraction target on L40, so the classification and routing metrics expose an error the field metric misses. A future retest should require an explicit approval quote for those points.

The reporting code initially overlooked review actions containing a reason when counting Hot capture. The stored case outcomes were rescored for that metric only, with a regression test added. Labels and predictions were unchanged. Direct booking offers are reported separately.

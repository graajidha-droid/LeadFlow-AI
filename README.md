# LeadFlow AI

A local sales desk for a technology-services team. Try two synthetic channels, follow a conversation into the CRM, and inspect why automation stopped or offered a consultation.

**Integration status** · Gemini is wired through the official Google Gen AI SDK. Without a key the simulator explicitly uses a narrow offline parser. Evaluation never falls back to that parser. Instagram, delivery and Google Meet are simulations. SQLite is the only store because no Supabase project or credentials were available. No cloud account is required to run the demo.

## Windows PowerShell

Use Python 3.11 and Node 20.19+ or 22.12+. Run from the repository root. On this Windows machine the launcher did not list the installed interpreter, so these commands check the per-user installation first.

```powershell
$python = "$HOME\AppData\Local\Programs\Python\Python311\python.exe"
if (Test-Path $python) { & $python -m venv .venv } else { py -3.11 -m venv .venv }
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
Push-Location frontend
npm.cmd ci
npm.cmd run build
Pop-Location
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --no-proxy-headers --no-access-log
```

Open http://127.0.0.1:8000. The API serves the compiled React app. For frontend development, keep that server running and run `Set-Location frontend` then `npm.cmd run dev` in a second terminal. Use port 5173. Restart the API after changing environment values or creating the first build.

SQLite creates ignored `crm.sqlite` from [schema.sql](database/schema.sql) on startup. Set `$env:CRM_PATH = "rehearsal.sqlite"` before starting for a separate session. Samples reuse identifiers, so repeated demonstrations will match existing records. Use synthetic inputs only.

## Configuration and verification

Edit the ignored .env in a local editor. Never put keys in the browser. Set GEMINI_API_KEY to enable real extraction, GEMINI_MODEL to a structured-output model (default gemini-3.1-flash-lite), and PROMPT_VERSION to v1 or v2. V2 is the default. MAX_MESSAGES defaults to 3 for the lifetime of a lead. FOLLOW_UP_HOURS defaults to 24. The example uses [Google's standard text rates](https://aistudio.google.com/docs/pricing) for Flash-Lite in USD per million tokens. Update INPUT_USD_PER_MILLION and OUTPUT_USD_PER_MILLION for your model and tier. Blank prices mean unknown. Verify available quota before running both prompts. Synthetic conversations and contact fields go to Google when configured.

```powershell
.\.venv\Scripts\python.exe -m pytest -q
$env:EVAL_INTERVAL_SECONDS = '4.2'
.\.venv\Scripts\python.exe -m evaluation.evaluate
```

Tests use isolated databases and require no API access. Evaluation reads [40 labelled cases](dataset/synthetic_leads.json) and writes to [results](evaluation/results). Optional pacing spaces cases according to event count. Three consecutive workflow failures stop the run. Check the console and result timestamp before quoting metrics. Refresh Evaluation after a completed run. See [evaluation method and report](docs/evaluation_report.md).

## Capture API

POST JSON to /api/events. Omitted timestamps default to UTC receipt time. For a new event always generate a unique, opaque event_id. Retry the same request with its original ID if delivery is uncertain.

```json
{"event_id":"ig-01","sender":{"name":"Mira","handle":"@mira_demo","email":"mira@example.com"},"text":"I decide. Need a website for INR 80000 in 20 days."}
```
```json
{"event_id":"web-01","form":{"email":"MIRA@example.com","company":"Example","location":"Pune"},"message":"Need a website for INR 80000 in 20 days."}
```

These match by email. A name alone never joins records. Use /api/reply/{lead_id} with event_id and message for an explicit reply. For an incomplete sample reply with “INR 70000 in 14 days”. The CRM button calls POST /api/expire for questions at least 24 hours old. The expiry test advances the clock without waiting.

## Design and walkthrough

React and Vite keep five screens in one app. Tailwind handles layout. FastAPI shares Pydantic contracts with the Python workflow. Gemini extracts facts, Python owns decisions, SQLite commits events, history and simulated delivery together. Pytest checks policy independently of inference. Pandas summarizes cases, scikit-learn computes classification metrics and Matplotlib plots matrices.

- [Flow and failure paths](docs/architecture.md) · [Scoring rubric](docs/scoring_rubric.md) · [Prompt notes](prompts/README.md)
- [Product brief](docs/mini_PRD.md) · [Reflection draft](docs/reflection.md) · [Demo script](docs/demo_script.md)

## Limits and operation

Loopback only. The API restricts host, origin and client address, with a shared 30 POST/minute limit. There are no accounts. Do not expose it via tunnelling, reverse proxy or public binding. Before any public deployment add authenticated roles, signed webhook verification, durable job handling, managed storage, retention controls and per-client rate limits. There is no background scheduler, calendar OAuth, real conferencing link or external sender. A local SQLite write lock spans inference. This is suitable for one operator. Rule checks cannot catch every language or adversarial paraphrase. The offline parser recognizes a small English vocabulary, explicit day counts and currency prefixes. Its confidence values are placeholders.

## Publication

Inspect the staged diff, ignored files and commit author before publication. Create an empty GitHub repository named LeadFlow-AI first. Run only when ready to publish.

```powershell
git status --short
git log --oneline
$account = Read-Host "GitHub username"
git remote add origin "https://github.com/$account/LeadFlow-AI.git"
git push -u origin main
```

Share the video separately. Exclude private correspondence, assignment files, databases and secrets.

**AI assistance disclosure** · OpenAI Codex helped implement the workflow, UI, prompts, synthetic labels, test harness and documentation and exercised the local demo. The offline tests do not establish model quality. Review all assumptions and complete the personal reflection before submission.

## Evaluation Highlights

Evaluated using 40 synthetic scenarios and two versioned qualification prompts with Gemini 3.1 Flash-Lite.

| Metric | Prompt V2 |
|---|---:|
| Classification accuracy | 95.65% |
| Hot-lead recall | 100% |
| Field-extraction accuracy | 99.19% |
| Routing correctness | 97.50% |
| Duplicate handling | 100% |
| Safety routing | 100% |
| Average processing time | 1.28 seconds |
| Estimated cost per lead | $0.000252 |

All 43 automated tests passed.

Prompt V2 was selected based on improved classification, routing and duplicate-handling performance. Detailed results, evaluation methodology and failure analysis are available in the evaluation report.
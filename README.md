# LeadFlow AI

A sales desk for a technology-services team. Try two synthetic channels, follow a conversation into the CRM, and inspect why automation stopped or offered a consultation. Choose the original local React app or the independent [Streamlit demo](#streamlit-demo). Both call the same Python workflow.

**Integration status** · Gemini is wired through the official Google Gen AI SDK. Without a key the simulator explicitly uses a narrow offline parser. Evaluation never falls back to that parser. Instagram, delivery and Google Meet are simulations. SQLite is the only store because no Supabase project or credentials were available. No cloud account is required to run the demo.

## Local React and FastAPI · Windows PowerShell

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

## Streamlit demo

The root entry point `streamlit_app.py` uses the existing CRM, Pydantic schemas, Gemini extraction, deterministic policy and simulated actions directly. It never starts FastAPI or requires Node. Dashboard, Lead Simulator, CRM, Human Review and Evaluation are available after sign-in. The evaluation page reads the checked-in synthetic benchmark without calling Google.

### Local Streamlit · Windows PowerShell

From the repository root, use the Python 3.11 virtual environment above. If starting fresh, run just the interpreter selection, virtual environment creation and pip install commands above. Create the local secrets file once. This command generates a random password without printing it or overwriting existing credentials.

```powershell
if (!(Test-Path .streamlit/secrets.toml)) {
    .\.venv\Scripts\python.exe -c "import secrets,pathlib; pathlib.Path('.streamlit/secrets.toml').open('x').write('[demo]\nDEMO_PASSWORD = '+repr(secrets.token_urlsafe(32))+'\nGEMINI_API_KEY = '+repr('')+'\n')"
}
notepad .streamlit/secrets.toml
.\.venv\Scripts\python.exe -m streamlit run streamlit_app.py --server.address 127.0.0.1
```

At http://127.0.0.1:8501 enter the value of DEMO_PASSWORD without quotes. Keep GEMINI_API_KEY empty for labelled offline rules or set a new restricted key to enable Gemini. Restart after editing secrets. The Streamlit interface takes its key only from the demo section, even if the local FastAPI .env has a key.

### Streamlit Community Cloud

1. Review the Git diff. Confirm `git check-ignore .env .streamlit/secrets.toml` lists both files. Never upload secrets, local SQLite databases or private assignment files. When ready, publish the reviewed project to a GitHub branch. Include the root entry point, requirements.txt, .streamlit/config.toml, backend, prompts, database schema and saved evaluation results.
2. Sign in to [Community Cloud](https://share.streamlit.io/) with GitHub access. Choose **Create app**, then the GitHub deployment option. Select your **LeadFlow-AI** repository, branch **main** (or the reviewed branch) and main file **streamlit_app.py**. The app URL is optional.
3. Under **Advanced settings**, select **Python 3.11**. In **Secrets** paste this TOML. Replace the blank password with a unique random password of 20–256 characters. Supply a separate Gemini key restricted to the intended API and project, or keep its value blank for offline mode. Do not paste the .env file.

```toml
[demo]
DEMO_PASSWORD = ""
GEMINI_API_KEY = ""
```

4. Save, then select **Deploy**. Community Cloud installs the root requirements file. No custom build command, Uvicorn server, port setting or React build is needed. Review the app's sharing settings, limit viewers where available and share the demo password privately. Never put it in the URL or repository.
5. In a private browser window check that the password gate appears first. Sign in, check the sidebar mode, process a Hot example and select a simulated slot. Open another session and confirm the new CRM is empty. Check the saved Evaluation page. Update credentials in the app's **Settings → Secrets** and reboot to invalidate existing sessions.

See the official [deployment guide](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy) and [Secrets instructions](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management).

### Streamlit access, storage and limits

- Use synthetic data only. The shared demo password grants reviewer actions inside the visitor's own sandbox. There are no individual accounts or production roles. Missing or short passwords lock the app. Sign-in attempts are capped at 30/minute per process. Idle sessions expire on the next interaction after 30 minutes. Sign out on shared devices.
- Each signed-in session owns a new SQLite file in a random temporary directory. The app never opens the local React CRM. Sign-out deletes the temporary workspace. Refresh, disconnect, sleep, restart or redeploy can lose the entire session, including bookings, opt-outs and replay history. Disconnected files may remain until cleanup. There is no durable storage or cross-session identity matching. The 24-hour clarification sweep operates only on surviving data. Use the automated expiry test for the full time window.
- Writes are capped at 12/minute and 60/session. Gemini attempts, including repairs, are capped at 12/hour per session, 10/minute and 100/rolling day per process. Excess provider requests follow the workflow's failure and human-review path. Limits are in memory. Restarts reset them and multiple processes have separate counters. Configure provider-side quotas and monitor usage. These controls cannot guarantee a spending ceiling or prevent denial of service.
- Instagram, messaging and bookings stay simulated. Live mode sends synthetic contact and conversation data to Google. Repeated UI rendering makes no model calls. Each submitted event uses an idempotency key. A deliberate new submission is a new event, with CRM identity matching and cooldown rules.

## Local React configuration and verification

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

## React and FastAPI limits and operation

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

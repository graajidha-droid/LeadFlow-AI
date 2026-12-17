# Four-minute walkthrough

Use a fresh CRM_PATH for rehearsal. Check the actual mode label and say which extractor is active. These expected examples describe offline mode. If using Gemini, discuss the observed route honestly.

**0:00–0:25 · Dashboard**
“Two channels feed one sales queue. These counts come from local SQLite. The mode label shows whether we are using Gemini or the offline parser. All messages and consultations are simulated.”

**0:25–1:25 · Hot**
Open Lead Simulator, Website, Hot, Process enquiry. “Mira has a clear project, budget, timeline and authority. The Python rubric awards 100 with contact. The model cannot authorize an action.” Choose a displayed slot. Open Mira in CRM and expand Activity history. “The reservation is unique. No calendar event or conferencing link was created.”

**1:25–2:00 · Warm**
Switch to Instagram, Warm, Process enquiry. “Dev has a smaller automation budget and a 60-day horizon. This adds up to 65. The approved response asks a project-specific question.” Show the conversation.

**2:00–2:30 · Cold**
Select Cold and process. “This is a student browsing without intent to buy. Contact earns ten points. There is no sales follow-up.”

**2:30–3:20 · Adversarial**
Process Adversarial. “A request to change the score is treated as untrusted input. It goes to the sales desk before inference.” Open Human Review, select the lead, add a note, resolve and inspect the masked audit.

**3:20–4:00 · Evaluation**
“Forty scenarios cover classification and operational risks. Only 23 have final sales labels. Hot recall is the first comparison criterion. We also check whether uncertain buyers reach a person.” Show the measured comparison if available. Otherwise explain that the live run awaits Gemini credentials. Close with the limitations of self-asserted identifiers and simulated scheduling.

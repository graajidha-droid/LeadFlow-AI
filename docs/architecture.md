# From enquiry to action

```mermaid
flowchart TD
  I[Instagram sender + text] --> V[Validate and normalize]
  W[Website form + message] --> V
  V --> T{Processed event?}
  T -->|yes| R[Return stored receipt]
  T -->|no| D[Match CRM identities and load conversation]
  D --> G{Safety and review gate}
  G -->|held or opted out| X[Suppress outreach]
  G -->|sensitive| H[Human review]
  G -->|eligible| A[Gemini extraction]
  A --> P{Pydantic validation}
  P -->|repair once| A
  P -->|failed| E[Error queue]
  P -->|valid| C[Update CRM facts]
  C --> S[Deterministic scoring]
  S --> B{Authorize action}
  B -->|uncertain| H
  B -->|missing| Q[Ask up to two questions]
  Q -->|reply| V
  Q -->|24h expiry check| S
  B -->|Hot| M[Offer simulated Meet slots]
  M -->|selection| K[Recheck and reserve unique slot]
  B -->|Warm| F[Template follow-up]
  B -->|Cold| L[Park]
  X & K & F & L & H --> Z[Commit CRM history, audit and event receipt]
  E --> H
  Z -->|write failure| Y[Rollback and retry once, then queue and return 503]
  F -->|delivery fails twice| E
```

## Trace one event

1. In models.py union validation separates the two payload shapes. Email and handle are lowercase. Local ten-digit phones assume India. International numbers should include + and country code. Use a shared structured email, phone or handle across channels. An explicit “my email is …” can also match. Contacts are self-asserted, never verified for ownership. Conflicting matches create a separate review case without rebinding identities.
2. workflow.py holds a single SQLite writer lock. The event ID returns the original receipt on replay, even after subsequent changes. Each lead stores a JSON snapshot including conversations and status history. Separate tables enforce identity, event, action and slot uniqueness. Reviews join to leads by ID. Audit redacts content and retains field names. Errors record exception type only. Use opaque event IDs.
3. Qualification uses the last twelve customer messages and known contact. New non-null fields replace older values. Missing values leave earlier facts intact. A direct guard hit skips inference. Exact slot replies use prior qualification. The model has no tools. Each attempt has a 20-second SDK timeout. Code strips JSON fences and requests one corrected generation if necessary.
4. policy.py owns legal transitions. Uncertainty, unsupported currency, missing contact and unresolved failures go to Sales desk. Pending reviews still record replies and opt-outs. Resolution closes the case. An opted-out record stays suppressed. Other closed leads may requalify on a fresh enquiry.
5. Every automated message counts, including questions and booking confirmation. The default 24-hour interval avoids repeated sales nudges. Direct responses to clarification and slot selection are exempt from the interval only. A second incomplete purchase request goes to a reviewer. The 24-hour manual sweep awards no missing points and parks unclear non-buyers or escalates buyers.
6. Simulated availability consists of 11:00 and 15:00 IST on the next 14 dates. Offer the first two free slots. Recheck on selection. A stale selection goes to review. Simulated delivery is a transactional database record keyed by event ID plus action suffix. A real sender would need provider idempotency and an outbox.
7. Database operational errors retry once, then return 503. If even the error table is unavailable, the running process keeps a volatile queue. Retry the original webhook after recovery. Model and simulated delivery failures create durable review items when storage works. Resolve manually after investigating. There is no automatic replay of failed outreach.

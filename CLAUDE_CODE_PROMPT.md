# Claude Code Prompt — Ship LeadRescue for a paid pilot

You are the founding engineer for LeadRescue. Work directly in this repository. The goal is to make this existing starter into a reliable, honest, deployable beta that I can demonstrate and sell as a **₹4,999 one-time founding-customer setup** by tomorrow. This is a deadline-driven MVP, not a request to pretend to have enterprise feature parity.

## First: inspect, then execute

1. Read `README.md`, `TOMORROW_LAUNCH_PLAN.md`, `SALES_PLAYBOOK.md`, `CLOUD_CREDITS.md`, `.env.example`, `app.py`, `static/`, and `tests/` before changing anything.
2. Identify the current stack and preserve the working implementation unless a replacement is clearly necessary. Do not rewrite the app into a new framework just because you prefer it.
3. Write a concise prioritized plan into `BUILD_STATUS.md`, then immediately implement it. Do not stop after planning, and do not only provide code snippets.
4. Work in short phases. After each phase, run the available tests and fix failures before proceeding.

## The product and offer

LeadRescue helps small B2B sales teams avoid missed inbound leads. The initial paid service includes:
- one customer lead form or webhook source;
- up to five sales reps;
- up to three routing rules;
- round-robin fallback and workload/availability handling;
- acknowledgement SLA configuration and escalation/reassignment workflow;
- basic event history and a short handover.

The UI may display the proposed offer of ₹4,999 one time. This offer is a manually delivered founding-customer setup, not an automatically fulfilled enterprise self-serve subscription. Make this distinction clear in copy and checkout. Do not promise a CRM integration, email delivery, or automatic recovery unless it is implemented and tested.

## Required customer-facing flow

Make this journey smooth and professional on mobile and desktop:
1. Visitor lands on a polished marketing page and understands the problem, included setup deliverables, limitations, price and next step.
2. Visitor can try a clearly labelled sandbox/demo using fake data.
3. Visitor can submit a pilot/setup request with business email, company, approximate lead volume, CRM/form source and a short description. Validate the form server-side and persist the request.
4. The operator can view and follow up on pilot requests in the existing protected admin area.
5. In the demo/admin app, operator can create a lead, inspect the routing outcome and reason, acknowledge it, change status, run an SLA sweep, see the audit trail, and export leads.
6. Every button shown as functional must have a real action. Remove or mark as “coming later” anything not implemented. No dead controls or fabricated metrics.

## Product requirements — deliver the highest-value items first

### A. Reliability of the core workflow
- Run the existing app and inspect all routes and UI interactions.
- Confirm intake validation, deduplication/idempotency, deterministic rule order, round-robin fallback, inactive/paused rep behavior, workload caps, acknowledgements, SLA breach/recovery, audit events and CSV export.
- Add tests for any important missing cases, especially duplicate webhooks, invalid payloads, rule no-match, reassignment loops, auth/session behavior, and persistence.
- Ensure SLA actions are idempotent and can never endlessly reassign the same lead.
- Show an explicit reason for each routing decision and a visible unassigned queue when no rep qualifies.

### B. Agent infrastructure (bounded, safe and useful)
Implement or verify a small server-side agent layer, not an arbitrary autonomous agent with broad permissions:
- Routing Copilot: accepts a natural-language instruction, asks Claude to produce a typed/validated proposed routing rule, previews the impact, and requires a human approval before saving it.
- Recovery Assistant: summarizes an overdue lead and drafts an internal next step or optional follow-up email; it must not send external messages automatically.
- SLA Watchdog: deterministic code, not an LLM, evaluates deadlines and policy. Provide a manual “Run SLA check” control for the beta and document how to schedule it.
- Store run status, timestamps, task type, redacted summaries, errors and retries. Keep a strict timeout/retry bound and allow-listed tools only. The agent must not run shell commands, arbitrary SQL, or arbitrary URL requests.
- With no Anthropic API key, the core application still works. Any deterministic fallback must be labelled as demo; never pretend that Claude was called.
- Keep model/API keys only in server-side environment variables. Never expose credentials in browser JavaScript or logs.

### C. Live beta safety and deployment
- Inspect production mode for secure sessions, CSRF protection, server-side validation, safe escaping, auth checks on mutations and protected cron/webhook routes.
- Make production startup fail closed or show a clear non-live warning if required secrets/admin credentials are missing; do not allow a public admin with a default password.
- Check `.env.example` includes every setting actually needed and contains placeholders only.
- Verify the app can use a durable managed PostgreSQL database via `DATABASE_URL`; document SQLite as local/demo only if the host has ephemeral storage.
- Add or verify health check and smoke test instructions.
- Keep secrets out of git, source code, client bundles, logs and error pages. Never commit `.env` or production credentials.
- Add request/body size limits and basic rate limits to public lead intake and pilot forms if missing.
- Make terms/privacy copy clearly a draft for operator review; avoid unsubstantiated compliance/security claims.

### D. Payments and first sale
- Do not build a fake payment gateway or fake payment success.
- Support a real `PAYMENT_URL` environment setting for an externally created payment link. Make its label and amount configurable, and verify the link is present before displaying a “Pay” action.
- When a payment URL is absent, show “Request setup / book a call” instead, not an inactive button.
- Document a minimal way to collect the ₹4,999 setup payment using a payment provider actually available to the operator. Never claim payment account activation has happened.
- Add a post-payment/manual fulfillment checklist for the operator. Do not automatically mark a pilot paid without verified evidence.

### E. User experience
- Keep the UI consistent, polished, responsive, quick to understand and accessible.
- Use real database values for metrics. Any seeded charts, fake lead records, or scripted outcomes must be clearly marked “Demo”.
- Add clear empty states, error states, success states, loading feedback and confirmation for consequential actions.
- Review every main page at desktop and mobile widths.

## Out of scope for tomorrow
Do not delay the beta trying to finish all of these: full multi-tenant SaaS billing, complete HubSpot OAuth/sync, advanced territory hierarchy, fully autonomous outreach, enterprise SSO, complex analytics, or broad CRM coverage. Add clear setup notes/todo states instead. Only build a feature if it can be completed, tested and demonstrated honestly within the time.

## Environment and cloud costs
- Keep the app deployable as a container, and preserve or improve the existing Dockerfile.
- Review `CLOUD_CREDITS.md`; document the simplest launch path with explicit required credentials and commands. Prefer one simple hosting setup rather than maintaining multiple competing deploy paths.
- For Google Cloud Run, use a managed durable PostgreSQL database. Do not persist real customer data in SQLite on an ephemeral container filesystem.
- Include budget alerts and warn about costs/credit expiration. Free credits are not cash and coverage is service-specific.
- Do not claim deployment is complete unless you personally run the deployment and verify the resulting public URL; if credentials aren't present, finish source code/configuration and give the exact commands and remaining steps.

## Test and quality gate
Run all available checks, at minimum:
- `python -m unittest discover -s tests -v`
- `python -m py_compile app.py`
- launch the app locally and hit `/healthz` (or the actual documented health endpoint); smoke-test the landing page, demo, lead intake, routing, acknowledgement, SLA sweep, CSV export, agent proposal/approval, and pilot request.
- inspect the browser console or static JavaScript for obvious errors if browser automation is available.
- test both demo mode and production configuration validation without using real customer PII.

Fix test/build errors; do not silently ignore them. Update or add tests for bugs fixed. Create/update `BUILD_STATUS.md` with:
- implemented and tested;
- implemented but not fully tested;
- not implemented;
- exact commands run and results;
- setup/credential steps I must do;
- deployment status and public URL only if genuinely verified;
- highest-priority remaining blocker to accepting the first payment.

## Working rules
- Make reasonable decisions without repeatedly asking me questions.
- Do not fabricate API credentials, integrations, analytics, customer testimonials, payments, emails, deployments or test results.
- Keep changes focused on getting a trustworthy paid-pilot beta live.
- Avoid destructive changes and preserve the existing work.
- If blocked by missing credentials, finish everything else and clearly list the exact variable/console step needed.
- End with concise instructions for running locally, configuring real services, deploying, and using the app to serve the first pilot customer.

Now start by inspecting the repository and implementing the highest-priority items. Do not stop after writing this plan.

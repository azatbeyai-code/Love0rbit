# LoveOrbit MAXIMUM — delivery roadmap

This roadmap separates shipped behavior from planned work. A checked item means it exists in the current codebase; it does not imply a live production test.

## Current foundation
- [x] 18+ self-declared onboarding, consent and Uzbek/Russian/English interface
- [x] Profiles, profile visibility, profile editing and data export
- [x] Discovery with mutual preferences, age and city filters
- [x] Likes, mutual matches and bot-relayed private chat
- [x] Blocks, reports and basic rate limits
- [x] Telegram Stars checkout, payment receipt storage and Premium expiry
- [x] Premium Like cap removal, profile boost and incognito
- [x] Admin moderation, reports, broadcast confirmation, support, CSV export and database backup/restore
- [x] SQLite-backed FSM state
- [x] Additional query indexes for discovery, incoming likes, reverse block/skip checks, reports, payments and expiry lookups

## MAXIMUM delivery phases

### Phase 1 — reliability and safety
- [x] Add automated smoke coverage for discovery eligibility, hidden profiles, expired Premium, Super Like persistence/UI and admin audit storage (full reciprocal/block scenario coverage remains to expand)
- [ ] Add structured operational logging and admin alerts for critical failures
- [ ] Add durable, tested backup/restore and database migration tests
- [ ] Add per-user and per-chat flood protection for chat, reports and onboarding
- [ ] Review all user-generated text and media handling, consent and deletion paths

### Phase 2 — premium product
- [ ] Add explicit Premium plan catalogue and localized comparison screen
- [ ] Add idempotent payment reconciliation and renewal/expiry notifications
- [x] Add Premium-only Super Like with a five-per-day cap and incoming-Like priority; existing Premium Boost is available (configurable boost schedule remains planned)
- [ ] Add an incoming-Likes screen with privacy-safe Premium gating
- [ ] Add purchase history, restore/check subscription and refund-support workflow

### Phase 3 — trust and moderation
- [ ] Add age-verification provider integration before claiming verified age
- [ ] Add photo moderation provider integration and a human-review queue
- [ ] Add verified-profile review with auditable admin decisions
- [ ] Add report reasons, evidence retention policy, appeal and moderation audit log
- [ ] Add anti-scam signals and rate-limited first-contact messaging

### Phase 4 — discovery and engagement
- [ ] Add explainable recommendation scoring (preference fit, activity and distance only when location is explicitly shared)
- [ ] Add online/last-active display with user-controlled privacy
- [ ] Add saved filters, pagination and seen-profile history controls
- [ ] Add match expiry/retention controls and chat safety prompts

### Phase 5 — admin and operations
- [ ] Add role-based admin permissions and searchable audit history (basic privileged-action audit storage is implemented)
- [ ] Add searchable user detail, moderation queue filters and bulk-safe actions
- [ ] Add broadcast segmentation, scheduling, delivery summaries and pause/resume
- [ ] Add health checks, process restart monitoring and database growth alerts
- [ ] Configure persistent storage and scheduled off-host backups

### Phase 6 — launch readiness
- [ ] Publish and verify production Privacy Policy and Terms URLs
- [ ] Complete security, privacy and local legal review
- [ ] Run end-to-end tests on a staging bot, including real Telegram Stars test purchases
- [ ] Run load and recovery tests before public launch
- [ ] Verify FadeHost deployment, persistent disk, logs and 24/7 process health

## Important boundaries
- The current 18+ gate is self-declared, not identity or legal-age verification.
- A profile badge must not claim verified identity or age until a real verification provider and review process are integrated.
- Telegram Stars payment recording is not the same as automatic recurring billing; do not advertise auto-renewal unless it is implemented and tested.
- Free hosting does not guarantee 24/7 uptime. Persistent storage, external monitoring and tested backups are launch requirements.
- This roadmap does not claim the planned items are implemented.

# Love0rbit — Premium Dating Bot Product & Implementation Plan

Status: prepared specification only. This branch does not change the live `main` branch and is not deployed.

## Product direction

Build Love0rbit as a polished, Telegram-native, 18+ dating experience. Keep the current aiogram 3 + SQLite MVP as the starting point; implement features incrementally, with migrations and tests. Primary interface language and copy should be Uzbek initially, with a clean path to Russian and English localization.

## Main menu (premium visual direction)

Use a consistent heart / rose visual language, short labels, and predictable Back buttons. Telegram reply keyboard:

- 🔎 Anketalarni ko‘rish
- ❤️ Menga yoqqanlar
- 💞 O‘zaro mosliklar
- 💬 Xabarlar
- 👤 Mening profilim
- 🎯 Qidiruv filtri
- 👑 Premium
- ⚙️ Sozlamalar

Admin-only entry: 🛡 Admin panel. Never expose it to ordinary users.

## Feature specifications

### 1. Discovery and recommendations
- Profile cards show approved photo, display name, age, city, short bio, and verification badge where applicable.
- Actions: ❤️ Like, ⏭ Skip, 🚫 Block, ⚑ Report.
- Never show a user's exact location or private contact details.
- Exclude self, blocked users, users who blocked the viewer, hidden/deleted profiles, and profiles already passed where appropriate.
- Add a daily recommendations queue with configurable limits and fair rotation.
- Search filters: age range, city, gender preference, online recently (only if presence is enabled).
- Location search must be city-level and opt-in; do not collect or reveal precise GPS by default.

### 2. Likes, matches, and messaging
- A match is created only after mutual likes; notify both parties.
- “Menga yoqqanlar” is a privacy-aware incoming-like inbox. Reveal incoming likes only according to the selected product tier and clear user consent; do not leak identity through notifications.
- Conversations are available only after a match.
- Add mute, unmatch, block, and report actions inside every conversation.
- Rate-limit messages and prevent unsolicited contact after unmatch/block.
- Do not forward Telegram numeric IDs, usernames, or contact details between users.

### 3. Profile management
- Edit name, age, city, bio, gender, preference, and photos.
- Preview profile before publishing.
- Hide / reactivate profile and permanently delete account with confirmation.
- Explain what data is stored and how to request deletion.
- Validate age as 18+ at registration and re-check on relevant profile edits.

### 4. Verified profiles
- Optional verification workflow with clear consent and minimal data collection.
- Admin review queue: pending, approved, rejected.
- Display a verified badge only after a human/admin approval.
- Do not store identity documents unless a separate secure process and retention policy are designed; prefer a low-data verification method.

### 5. Super Like and Premium
- Super Like is a limited, clearly labelled action; prevent spam with daily quotas.
- Premium page explains exact benefits, duration, price, renewal/cancellation terms, and support contact before purchase.
- Candidate benefits: see incoming likes, more daily likes, extra filters, rewind last skip, profile boost, and discreet mode.
- Implement payment only after selecting a supported Telegram payment provider and configuring credentials securely. Never hardcode payment secrets.
- Server-side entitlement checks must protect every Premium feature; hiding buttons is not sufficient.
- Provide restore/status and expiry handling; do not promise recurring billing unless the provider supports it.

### 6. Online status and profile views
- Online/last-active is opt-in and coarse (e.g. active recently); provide a privacy toggle.
- Profile views are recorded only with a transparent notice and a privacy setting.
- Do not expose a viewer's identity if they use discreet mode.
- Define retention limits for presence and view events.

### 7. Discreet mode and privacy
- Allow users to pause discovery and control who can see their profile.
- Explain the limits of discreet mode (e.g. already-created matches may remain visible).
- Support export/deletion requests where feasible.
- Minimize stored personal data, restrict admin access, and never log bot tokens or private chat content unnecessarily.

### 8. Safety and moderation
- Report reasons: fake profile, harassment, underage concern, spam/scam, inappropriate content, other.
- Block takes effect immediately and both sides disappear from discovery and messaging.
- Admin moderation queue with report context, action history, warn/suspend/ban, and appeal path.
- Add rate limits for likes, messages, profile edits, and reports.
- Add configurable photo moderation/review before public display.
- Explicitly state 18+ only; route credible underage reports to urgent review and suspend visibility while reviewed.
- Add community rules and a concise safety reminder.

### 9. Admin panel
- Dashboard: total users, active users, new registrations, matches, pending reports, suspended users.
- User lookup by Telegram ID; view only data needed for moderation.
- Moderation queue: reports, photo review, verification requests.
- Actions: warn, temporary suspend, permanent ban, restore, resolve report.
- Broadcast with preview, audience selection, confirmation, and delivery summary.
- Configure daily quotas, Premium settings, supported cities, and maintenance mode.
- Log admin actions with timestamp and admin ID. Restrict panel to configured ADMIN_IDS.

### 10. Settings and localization
- Language: Uzbek / Russian / English.
- Privacy controls: online visibility, profile visibility, discreet mode, notifications.
- Help, community rules, privacy notice, terms, and contact/support.
- Every submenu must include a reliable Back-to-main action.

## Suggested database additions

Use versioned SQLite migrations rather than editing an existing database destructively.

- `schema_migrations(version, applied_at)`
- `likes(id, from_user_id, to_user_id, created_at, kind)`
- `matches(id, user_a_id, user_b_id, created_at, status)`
- `blocks(blocker_id, blocked_id, created_at)`
- `reports(id, reporter_id, target_id, reason, details, status, created_at, reviewed_by, reviewed_at)`
- `messages(id, match_id, sender_id, body, created_at, deleted_at)` (store only what is needed; define retention)
- `user_settings(user_id, language, show_online, discreet_mode, profile_visible, notifications_enabled)`
- `profile_views(viewer_id, viewed_id, created_at)`
- `verification_requests(id, user_id, status, submitted_at, reviewed_by, reviewed_at)`
- `subscriptions(user_id, plan, status, starts_at, expires_at, provider, provider_charge_id)`
- `admin_actions(id, admin_id, target_id, action, details, created_at)`

Add indexes for discovery filters, match lookup, reports, and message pagination. Use foreign keys where practical and transactions for match creation and subscription updates.

## Implementation phases

1. **Foundation:** inspect and refactor current handlers, centralize keyboards/copy, add migrations, configuration validation, logging, and automated tests.
2. **Core UX:** premium menu, profile editing/preview, robust discovery filters, incoming likes, match list, conversation controls.
3. **Safety:** report/block flows, moderation queue, rate limits, photo review, privacy controls, deletion flow.
4. **Premium:** entitlement model, Super Like, premium filters, boost, discreet mode; payment integration only after provider selection.
5. **Operations:** admin dashboard, broadcast preview/confirmation, backups, monitoring, deployment checklist, privacy/terms.

## Definition of done

- Existing registration, likes, matches, and bot-relayed chat continue to work.
- All handlers enforce 18+, blocks, match-only messaging, and authorization on the server side.
- Database upgrades are non-destructive and tested against a copy of an existing database.
- User-facing errors are friendly; secrets and personal data are not written to logs.
- Tests cover registration, age gate, like/match creation, block/report, Premium entitlement, admin authorization, and deletion.
- No production deployment or merge to `main` occurs until the owner explicitly approves it.

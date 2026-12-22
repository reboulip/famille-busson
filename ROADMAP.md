# Roadmap — Famille Busson

> Shipped items are moved to [`docs/ROADMAP_ARCHIVE.md`](docs/ROADMAP_ARCHIVE.md) at
> release time (see the `/release` skill's release-time housekeeping step) — this file
> only ever tracks pending work.

## Phase 9 — Socle : correctifs, sauvegardes et tâches de fond

> The archive has no backup, the platform has no shared cache, and it cannot do any work
> outside the request/response cycle. This phase fixes the one reopened bug, then builds
> the foundation the next four phases stand on. Deliberately small — but backups come
> before Phase 10 invites the family to pour an irreplaceable photo archive into a box
> nobody has ever restored.

### Cluster: Sauvegardes et restauration
- [ ] 9.3 · [deferred] Tested restore procedure — a runbook plus an actually-executed restore into a
  scratch container, with the result recorded. A backup nobody has restored is not a
  backup. (requires: 9.2) — **infra shipped** (`scripts/restore.sh`,
  `docker-compose.restore.yml`, `docs/restore.md`); the drill itself is not yet executed
  — see `docs/restore.md`'s empty drill log. Check this off once a drill has actually run
  and been recorded.

## Phase 20 — Sécurité et pertes de données

> From the December 2026 audit. Everything here either lets someone see or do what they
> should not, or silently loses family data. Comes before any other bug.

### Cluster: Sécurité
- [ ] 20.1 · Private security advisories, first half — content rendering and access to
  restricted, deleted or deactivated content. Details stay in the repository's private
  Security tab until the fix is deployed.
- [ ] 20.2 · Private security advisories, second half — sign-in, personal data and
  safe-by-default configuration. Same rule on details.

### Cluster: Données
- [ ] 20.3 · Restore drill support — check `restore.sh` end to end with a stub docker, like
  `backup.sh`; the server-side checks stay in 9.3. [#167]
- [ ] 20.4 · Event edit keeps the existing organisers. [#168]
- [ ] 20.5 · Post and story edits keep the links the editor cannot see. [#169]
- [ ] 20.6 · Background extraction saves only the fields it computed, and a failing file ends
  in error instead of being retried forever. [#170]
- [ ] 20.7 · The site survives a stopped Valkey: configuration, rate limits, queue and
  `/healthz`. [#171]
- [ ] 20.8 · GEDCOM apply is atomic, applied once, and reuses an existing couple. [#173]
- [ ] 20.9 · Person merge keeps trashed content and relation citations. [#174]

## Phase 21 — Corrections de bugs

> From the December 2026 audit: wrong results and error pages.

### Cluster: Données et dates
- [ ] 21.1 · Read the capture date where cameras write it, and backfill existing photos. [#172]
- [ ] 21.2 · End dates cannot precede start dates; relations are unique and never point to
  oneself; the citation constraint really applies. (requires: 20.8, 20.9) [#175]
- [ ] 21.3 · Calendar and iCal: absolute links, no birthday before birth, bounded range, no
  empty month, site time zone. [#176]

### Cluster: Notifications et corbeille
- [ ] 21.4 · Reminders survive an SMTP outage, batches are never cut short, and each mail uses
  the recipient's language. [#177]
- [ ] 21.5 · Trashed content disappears from feeds and counts; the nightly purge does not stop
  at the first failure. [#178]

### Cluster: Robustesse
- [ ] 21.6 · Unexpected input gives a clean answer, never a 500. [#179]
- [ ] 21.7 · Small member-facing inconsistencies: current spouse, email case, comment form
  without a profile, event restricted to someone else's group. [#180]

## Phase 22 — Interface, performance et traduction

> From the December 2026 audit: what members see and wait for.

### Cluster: Interface
- [ ] 22.1 · Profile photo thumbnails, minified Bootstrap, no caching of placeholder images,
  fewer queries. [#181]
- [ ] 22.2 · Mobile tables, labels and keyboard search lists. [#182]
- [ ] 22.3 · No French left in the English interface. [#183]
- [ ] 22.4 · Accent-insensitive directory and pickers. [#184]

## Phase 23 — Nettoyage et outillage

> From the December 2026 audit: less code to maintain, and checks that would have caught
> the bugs above.

### Cluster: Maintenance
- [ ] 23.1 · Drop unused dependencies, vendored files and duplicate code. (requires: 22.1, 22.2) [#185]
- [ ] 23.2 · Tests stop writing to the local `media/`, a browser smoke test fails on any
  JavaScript error, and the dev tooling works on Linux. [#186]

## Backlog

> Unscoped items held for a future triage pass — not tied to any phase or sprint.
> Promote an item into a numbered `## Phase N` (with a proper `N.M` id) once it's ready
> to be scoped and sprinted.

### Cluster: Engagement
- [ ] B.1 · Digest email — a weekly or monthly summary of what happened on the site, so
  members who don't log in still hear from it. (requires: 9.6)
- [ ] B.2 · In-app notification centre — replaces "email or nothing" with a read/unread
  inbox: comments on your publications, tags in photos, event invitations.
- [ ] B.3 · Comment replies and @mentions — threaded replies, and mentioning a member by
  name, each notifying the person concerned.
- [ ] B.4 · Reactions — a lightweight acknowledgement on publications, comments and photos,
  for the many readers who never comment.
- [ ] B.5 · PWA — installable on a phone home screen, with web push carrying the
  notifications above. (requires: B.2)

### Cluster: Chalets et présences
- [ ] B.6 · Booking conflicts and capacity — nothing today prevents two overlapping
  `Stay` rows on the same place, or more people than there are beds.
- [ ] B.7 · Frais et travaux — shared expense tracking and a works log per chalet.

### Cluster: Administration des membres
- [ ] B.8 · Self-serve invitations — a member invites a relative, with the invitation's
  state visible and re-sendable; extends today's staff-only bulk account creation.
- [ ] B.9 · Incomplete-profile nudges — surface a missing photo, address or birth date to
  the member concerned, rather than to nobody.

### Cluster: Infrastructure
- [ ] B.10 · Object storage — move media and document storage to an S3-compatible provider.
  Changes the protected-document serving path, which is currently a deliberate local-disk
  design (`DocumentStorage.url()` raises on purpose).
- [ ] B.11 · Multi-tenancy assessment — one deploy serving several families, each on its
  own subdomain. Explicitly *not* the chosen path: Phases 15–16 make the app a
  single-tenant template instead. Kept here as the costed alternative — a tenant model
  scoping every query, per-tenant media isolation, a person belonging to several families,
  a cross-tenant leak test suite, and a data-processor posture including a DPA. Roughly
  four to five phases, touching every view and every test.

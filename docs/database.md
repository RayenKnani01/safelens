# Data model — MongoDB (Atlas)

Collections (Mongoose schemas in `safelens-backend/src/**/*.schema.ts`):

| Collection | Content | Sprint |
| --- | --- | --- |
| `users` | fullName, email (unique), passwordHash, role, siteId, language, isActive | 1 ✅ |
| `sites` | name (unique), location, embedded `zones[]` with `equipment[]` | 1 (name only) |
| `incidents` | reference, title, description, type, severity, status, GPS point, reporterId, siteId, zone/equipment, clientUuid (offline id), embedded `media[]` (MinIO key, transcript, detections) and `history[]` (workflow steps) | 2–4 |
| `aiResults` | raw model output for traceability | 4 |
| `correctiveActions` | incidentId, description, ownerId, dueDate, status, proof key, verifiedBy | 6 |
| `notifications` | userId, channel, message, isRead | 5 |

Why embedded: media and workflow history are always read with their incident, so one document = one read (good offline sync too).

Roles: `inspector`, `supervisor`, `hse_manager`, `admin`, `viewer`.
Incident lifecycle: draft → submitted → (returned) → approved → actions_in_progress → verification → closed.
AI search over past reports: Atlas Vector Search (available on the free tier) — Sprint 9.

# 08. REST API Specification

## 1. Conventions

- Base path `/api/v1`; JSON request/response; HTTPS.
- Authenticated actor derived from session, never from client-supplied `actor_id` or role.
- Pagination for lists, stable sorting and filtering parameters.
- Mutating versioned resources requires `expected_version`; administrative data changes require `reason`.
- Error format: `{ "error": { "code": "...", "message": "...", "details": {} } }`.
- `GET /auth/me` returns the authenticated user and the session's `csrf_token`; the response is not cacheable. Send the token in `X-CSRF-Token` for authenticated mutations.
- `POST /auth/register` accepts an optional `profile` object with student profile fields. When supplied, account and profile are created atomically. `GET /students/me` and `PATCH /students/me` access the current Student's profile.
- `GET /periods/registration-open` lists periods currently accepting Student applications. `GET /contracts` lists contracts scoped to the current Student or all contracts for Admin/Manager; `GET /contracts/{id}/transfer-room-options` lists eligible target rooms for the owning Student's active contract.
- `GET /applications/{id}/room-options` lists eligible rooms for allocation, including `zone_code`, `floor_code` and `effective_gender_designation` to distinguish rooms and explain the applicable gender policy.
- `409` stale version/capacity/duplicate active application; `422` invalid lifecycle transition; `403` role/ownership; `404` missing/hidden resource.

## 2. Endpoint matrix

| Method | Endpoint | Purpose | Permission |
|---|---|---|---|
| POST | `/auth/register` | Create active Student account/profile | Public |
| POST | `/auth/login` | Start session | Public |
| POST | `/auth/logout` | End session | Authenticated |
| GET | `/auth/me` | Current account/profile | Authenticated |
| PATCH | `/students/me` | Change phone/address only | Student |
| GET/POST | `/students` | Search/create student records | Admin/Manager |
| GET/PATCH/DELETE | `/students/{id}` | View/update/soft delete | Admin/Manager |
| GET/POST | `/zones`, `/zones/{id}/floors`, `/floors/{id}/rooms` | Manage facilities | Admin/Manager |
| PATCH/DELETE | `/{entity}/{id}` | Update/soft delete facility | Admin/Manager |
| POST | `/periods` | Create period and tariffs | Admin/Manager |
| GET/PATCH | `/periods/{id}` | View/update period | Admin/Manager |
| POST | `/applications` | Submit current-period application | Student |
| GET | `/applications` | Own list for Student; filtered list for Manager/Admin | Role-scoped |
| POST | `/applications/{id}/review` | Move to UNDER_REVIEW | Admin/Manager |
| POST | `/applications/{id}/approve` | Assign room, create contract/invoices | Admin/Manager |
| POST | `/applications/{id}/reject` | Reject with required reason | Admin/Manager |
| POST | `/applications/{id}/cancel` | Student cancels before approval | Owner Student |
| POST | `/contracts/{id}/transfer-requests` | Request room move | Owner Student |
| GET | `/transfer-requests` | List pending or filtered transfer requests | Admin/Manager |
| POST | `/transfer-requests/{id}/approve` | Move assignment/update contract | Admin/Manager |
| POST | `/transfer-requests/{id}/reject` | Reject transfer with reason | Admin/Manager |
| POST | `/contracts/{id}/confirm-cancel` | Confirm unpaid 7-day cancellation | Admin/Manager |
| POST | `/contracts/{id}/checkout` | Confirm checkout/end contract; closing meter cannot decrease below the latest applicable reading | Admin/Manager |
| POST | `/contracts/{id}/terminate` | End for violation with reason/effective date | Admin/Manager |
| GET/POST | `/invoices` | Student own read; Manager/Admin create/list | Role-scoped |
| POST | `/invoices/{id}/record-payment` | Record full payment date | Dormitory Manager only |
| POST | `/invoices/{id}/void`, `/adjust` | Correct/void with reason | Admin/Manager |
| POST | `/contracts/{id}/financial-adjustments` | Record charge/refund caused by early checkout or room move | Admin/Manager |
| POST | `/financial-adjustments/{id}/settle` | Record adjustment settlement date/status | Dormitory Manager |
| POST | `/rooms/{id}/meter-readings` | Record monthly start/end readings | Admin/Manager |
| POST | `/invoices/{id}/release-restrictions` | Confirm removal after room bill paid | Dormitory Manager |
| GET/POST | `/incidents` | Own Student incidents; manager queue | Role-scoped |
| POST | `/incidents/{id}/transition` | Update status/event | Admin/Manager |
| POST | `/incidents/{id}/close` | Close own report if no longer needed | Owner Student; Admin/Manager |
| GET/POST | `/announcements` | Read all/publish global notice | Student read; Admin/Manager write |
| POST | `/announcements/{id}/read` | Record read state | Student |
| GET | `/dashboard/summary?from=&to=` | Student/room/fill/revenue/payment metrics | Admin/Manager |
| GET | `/history/{type}/{id}/versions` | List snapshots | Admin/Manager |
| GET | `/history/{type}/{id}/versions/{n}` | Read snapshot | Admin/Manager |
| POST | `/history/{type}/{id}/restore` | Restore old snapshot as new version | Admin/Manager |
| GET | `/audit-events` | Filter audit events | Administrator only |
| GET | `/trash` | List eligible deleted master data | Admin/Manager |
| POST | `/trash/{type}/{id}/restore` | Restore soft-deleted row | Admin/Manager |

## 3. State transition rules

- Application: PENDING → UNDER_REVIEW → APPROVED or REJECTED; PENDING/UNDER_REVIEW may become CANCELLED by Student. Payment timeout does not auto-cancel; Manager confirms CANCELLED.
- Contract: PENDING_PAYMENT → ACTIVE after full first payment; Manager may confirm cancellation after seven days only while at least one initial invoice remains UNPAID/OVERDUE. Unpaid invoices become VOID; PAID invoices and payment events remain unchanged. Refunds, if any, are handled outside this cancellation flow.
- Transfer: PENDING → APPROVED/REJECTED; approval updates assignment/contract atomically.
- Invoice: UNPAID → PAID after Manager records full payment; may become VOID with reason; partial payment unsupported.
- Room gender eligibility uses the most-specific non-null designation. Reservations and transfers cannot introduce a gender that conflicts with current active room-stay residents, and designation changes that conflict with residents are rejected.
- Incident: SUBMITTED → RECEIVED → IN_PROGRESS → RESOLVED → CLOSED; Student can close own report; no reopen.

## 4. Dashboard definition

Dashboard fields:

- `student_count`: students with active contracts or a room reservation, counted once.
- `occupancy_rate`: occupied/reserved beds ÷ total capacity in active rooms; maintenance and soft-deleted rooms are excluded.
- `available_rooms`: rooms with remaining capacity (including partially occupied rooms); `maintenance_rooms` may be returned separately.
- `payment_status`: invoice counts/amounts grouped as PAID, UNPAID, OVERDUE (unpaid and past due date).
- `total_collected`: sum of full payment events with `paid_at` in the requested date interval; gross cash collected, not net of refunds/adjustments.

## 5. Security

Strict CORS origin allowlist; CSRF token for cookie-auth requests; permission/ownership checks in backend service; student-specific queries constrain student_id from auth context. Never return database secrets or write audit mutation endpoints.

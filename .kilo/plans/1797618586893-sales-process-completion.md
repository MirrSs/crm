# CRM Sales Process Completion Plan

## Goal
Extend the CRM with lead→deal conversion, deal quotes/invoices, product catalog management, and sales funnel reporting so the sales cycle can be managed end-to-end within the app.

## Scope
**In scope:**
- Lead → Deal conversion (convert a qualified lead into a deal in a chosen pipeline/stage)
- Deal quote/invoice generation from deal items (products + services) with order-level discount
- Product catalog (existing model, needs UI create/edit/assign on deal card)
- Sales funnel report (deals by stage with amount, conversion rate, win/loss)
- UI pages for all of the above in the Next.js frontend
- Backend endpoints + migrations for any new tables/columns

**Out of scope:**
- Email/SMS integration, notifications, omnichannel chat
- Payment processing, PDF invoice export (can follow later)
- Multi-currency conversion, taxes

## Affected Boundaries

**Backend (`services/main/src`):**
- Models: `Lead`, `Deal`, `Product`, `Service`, `DealProduct`, `DealService`
- Schemas: `deal_schema.py`, `lead_schema.py`, `product_schema.py`, `service_schema.py`
- Managers: `lead_manager.py`, `deal_manager.py`, `product_manager.py`, `service_manager.py`
- Routers: `lead_router.py`, `deal_router.py`, `product_router.py`, `service_router.py`
- Services: none new required (reuse `HistoryService` for audit on conversion)
- DB: new migration(s) under `services/main/src/migrations/versions/`
- Auth: existing JWT scope-based auth (`scopes=["deals"]`, `scopes=["leads"]`, etc.) — reuse

**Frontend (`ui/app`):**
- Add `(app)/leads/[id]/convert/` page or inline convert action on lead card
- Add `(app)/deals/[id]/quote/` page or quote section on deal card
- Enhance `(app)/products/page.tsx` and `(app)/services/page.tsx` with edit/delete (currently create-only list)
- Add `(app)/reports/funnel/` page
- Update `(app)/(app)/layout.tsx` nav to include Reports

## Key Design Decisions

### 1. Lead → Deal conversion
- **Endpoint:** `POST /api/v1/leads/{lead_id}/convert/` on `lead_router`
- **Body:** `pipeline_id` (required), `stage_id` (required), optional `name` (defaults to lead name/company_name), optional `expected_close_date`, optional `owner_user_id` (defaults to current user)
- **Behavior:** Creates a `Deal` copying lead fields (contact email/phone used to find-or-create a `Contact` linked to the deal; `company_name` used to find-or-create a `Company`). Logs a `History` record with action `convert`. Marks the lead status as `converted` (or leaves lead intact — decision: keep lead record and add `converted_deal_id` FK).
- **Decision needed:** Should the lead be soft-deleted or marked converted? **Recommended:** Keep the lead record, add a nullable `converted_deal_id` column to `leads`, and set `status='converted'`. Do not delete.
- **Auth:** `scopes=["leads"]` + `scopes=["deals"]`; account-scoped (user.account_id must match lead.account_id).

### 2. Deal quote/invoice calculation
- **Backend:** No new table. Reuse `deal.amount` + `deal.discount_type`/`deal.discount_value` + `deal_products`/`deal_services` line items. Add a read-only endpoint or compute in the existing deal GET response: `subtotal`, `order_discount`, `grand_total`.
- **Decision needed:** Should `deal.amount` be auto-calculated from line items on save, or remain manual? **Recommended:** Keep manual `amount` but expose a computed `grand_total` read-only field in `DealSchema` and a `POST /api/v1/deals/{deal_id}/recalculate/` endpoint that sets `amount` = sum of line items minus order discount.
- **UI:** Deal card page already calculates client-side; add a "Пересчитать сумму" button that calls the recalc endpoint and persists.

### 3. Product catalog management
- **Backend:** Existing `Product`/`Service` models + CRUD routers already exist but lack edit/delete UI coverage and inline assign on deal card partially exists. Add `PATCH`/`DELETE` already exist on routers. Ensure `product_router`/`service_router` enforce account scoping (they do).
- **UI:** Make product/service list pages support inline edit (click row → edit modal) and delete per item (already bulk delete exists). Add "Добавить в сделку" action from product list.

### 4. Sales funnel report
- **Endpoint:** `GET /api/v1/stats/funnel/` (new router or extend `stats_router`)
- **Query params:** `start` (date), `end` (date), `pipeline_id` (optional)
- **Response:** per stage: stage_id, stage_name, is_closed_won, is_closed_lost, deals_count, deals_amount, win_rate, avg_deal_size
- **Auth:** `scopes=["accounts"]` (owner/manager)
- **UI:** New page `(app)/reports/funnel/` with bar chart-ish table (can use simple HTML/CSS bars, no new chart lib to avoid dependency). Reuse existing `api` axios instance.

## Data Flow

**Lead conversion:**
1. UI opens lead card → "Конвертировать в сделку" modal → picks pipeline/stage
2. POST `/api/v1/leads/{id}/convert/` → backend validates account scope → finds/creates Contact & Company from lead email/phone/company_name → creates Deal with `account_id` from lead → sets `lead.converted_deal_id = deal.id`, `lead.status = 'converted'` → logs History (entity_type='leads', action='convert', changes) → returns Deal
3. UI redirects to `/deals/{deal.id}`

**Deal recalculation:**
1. UI deal card → "Пересчитать сумму" → POST `/api/v1/deals/{id}/recalculate/`
2. Backend sums `deal_products.quantity * unit_price` + `deal_services.quantity * unit_price`, applies order-level discount, sets `deal.amount`, returns updated Deal
3. UI refreshes deal card

**Funnel report:**
1. UI `/reports/funnel/` → GET `/api/v1/stats/funnel/?start=&end=&pipeline_id=`
2. Backend aggregates `Deal` rows grouped by `stage_id`, joined to `Stage` for name and closed flags
3. UI renders table with counts, amounts, win rate (closed_won / (closed_won + closed_lost))

## Migration Plan

New Alembic migration(s) under `services/main/src/migrations/versions/`:
1. Add `converted_deal_id` (nullable FK → deals.id) to `leads`
2. No new tables required for quotes (reuse existing). If we add an `invoices` table later, out of scope.

Run via `alembic upgrade head` (already wired in docker-compose entrypoint for main service).

## Rollback / Failure Modes

- Conversion fails if pipeline/stage don't belong to the user's account → 404/400
- Duplicate contact email across accounts is allowed (email unique only within account? currently `Contact.email` is indexed but not unique; no account-unique constraint). Decision: don't enforce uniqueness, just find first match by email within account.
- Recalc with no line items sets amount to 0.
- Funnel with no deals returns empty items list.

## Validation Steps

- Backend: run `docker compose exec main pytest -v` (existing test infra uses sqlite test.db). Add tests for:
  - `/api/v1/leads/{id}/convert/` creates deal + links contact/company
  - `/api/v1/deals/{id}/recalculate/` computes amount from line items
  - `/api/v1/stats/funnel/` returns per-stage aggregation
  - Account scoping: user A cannot convert lead of account B
- Frontend: `cd ui && npm run build` (typecheck via tsc) + `npm run lint`
- Manual: `docker compose up` → sign up → create lead → convert → deal appears in kanban + quote recalculates → funnel report shows data

## Open Questions (mark resolved or out of scope)
None blocking. Recommended answers are embedded above.

## Success Criteria
- A lead can be converted into a deal in one click from the lead card
- A deal card shows product/service line items and can recalculate its total amount
- Product and service catalog items can be created, edited, and deleted from their list pages
- A funnel report page shows deals grouped by stage with amounts and win rates within a date range
- All new endpoints are account-scoped and covered by tests

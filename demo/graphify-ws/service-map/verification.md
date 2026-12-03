# Map verification

37 mapped calls checked against `payloads/`. No edge was re-pointed. Nothing in the code gave support for a different service, and payload evidence alone never moves an edge.

## Scenario counts

| Scenario | Calls | Result label |
|---|---|---|
| S1 aligned | 11 | `verified` |
| S2 name-only (no body to compare) | 21 | `not-payload-checked`, map status unchanged |
| S3b payload contradicts, no better home | 4 | 1 `warning` (front-end POST /register), 1 `warning` (orders GET /cards/{id}), 2 `needs-human` (the two `/customers/{id}` reads) |
| S4 name says one, payload says another | 1 | `needs-human` (orders -> carts GET items) |

Swaps (S5): none. Unresolved calls (S6, S8): none. Queue mismatches (S11): none. The queue edge shipping -> queue-master matches on the queue name `shipping-task` and the Shipment fields. The exchange `shipping-task-exchange` is listed only on the consumer, so the match rests on the name (still `verified`).

Edge labels in `graph.verified.json`: verified 11, not-payload-checked 21, warning 2, needs-human 3.

## Corrections

None. Every disagreement the checker raised came from one cause. For the four orders -> runtime calls, the checker pooled the fields of all four reads in `OrdersController.newOrder` into one payload: `getResource` for address, customer and card, and `getDataList` for items (`OrdersController.java#L62-L73`, `AsyncGetService.java#L54-L82`). Its "best home" for all of them is therefore the address read, user `GET /addresses/{id}` (0.83). That is wrong for the customer, card and items calls. The input at fault is the payload comparison, not the map. The checker's other S3b hits are real mismatches or common-field overlaps, covered below.

Other notes:

- S2 calls that the map earlier marked as confirmed by payload (`GET /customers/{id}/cards` and `/addresses`) stay `not-payload-checked` here, because the checker found no body to compare. Their map status is unchanged.
- S9, uncalled endpoints: the front-end entries (`POST /cart`, `GET /orders`, `POST /register` and so on) are the front-end's own routes, called from browsers. `catalogue GET /catalogue/size` is reachable through the `/catalogue*` proxy, so the existing `candidate` edge `front-end GET /catalogue*` is its likely caller. That edge stays `candidate` and is not payload-checked.

## Human review list

Each item keeps the current edge. Full option records are in `verification.json` (`human_review`) and in `graph.verified.json` (`options`).

### 1. front-end GET /customers/{custId} -> user GET /customers/{id}

**Question:** Does user's `GET /customers/{id}` return the `_links.customer`, `_links.addresses` and `_links.cards` that the front-end reads?

**Why it is open:** Host and path match exactly, but the payload fit is 0.0. The front-end reads those links, and the user sample returns only `_links.self`. Either the sample is stale or `users.Href` serialises as `{}`. This also affects the two runtime front-end calls to `/customers/{id}/addresses` and `/cards`.

**Options, ranked:**

1. `user/user` `GET /customers/{id}` (fit 0.0): keep. Host and path match; only the `_links` part disagrees. Recommended.
2. `user/user` `GET /customers/{id}`: keep, and treat the two runtime `_links` calls as unconfirmed until a live response shows the links.
3. `carts/carts` `GET /carts/{customerId}` (fit 0.0): same fit, no name evidence. Not supported.

**Evidence:** user `api/transport.go#L50`; front-end `api/endpoints.js#L22`.

**What would settle it:** one live response from user `GET /customers/{id}`, or the `users.Href` serialisation code.

### 2. orders -> user GET /customers/{id} (runtime URL)

**Question:** Is the Customer that orders reads from the front-end's `_links.customer.href` complete (addresses and cards) in the user response?

**Why it is open:** The call is `getResource(item.customer, ResourceType<Customer>)` and the URL names host user, so the edge is not in doubt. The checker's 0.02 fit is the pooling artefact. The real question is the same as item 1: orders expects addresses and cards, and the user sample has only id, names, username and `_links.self` (fit 0.42).

**Options, ranked:**

1. `user/user` `GET /customers/{id}` (fit 0.42): keep. Recommended.
2. `user/user` `GET /addresses/{id}` (fit 0.83): the checker's pick, but it belongs to the address read; the customer field carries a `/customers` URL.

**Evidence:** orders `OrdersController.java#L65`, `AsyncGetService.java#L54`; user `api/transport.go#L50`.

**What would settle it:** same as item 1.

### 3. orders -> carts GET /carts/{customerId}/items (runtime URL)

**Question:** Which host does the `items` URL in the POST /orders body point to in production?

**Why it is open (S4):** The checker scored carts at 0.02 and user `GET /addresses/{id}` at 0.83. That score is the pooling artefact. The call is `getDataList(item.items, List<Item>)` and carts `GET /carts/{customerId}/items` returns exactly `List<Item>` (`id`, `itemId`, `quantity`, `unitPrice`). The only name evidence is the sample URL `http://carts/carts/{custId}/items`; the real URL is chosen by the client at runtime. Nothing supports re-pointing to user.

**Options, ranked:**

1. `carts/carts` `GET /carts/{customerId}/items` (fit 1.0): keep. Return type matches exactly. Recommended.
2. `user/user` `GET /addresses/{id}` (fit 0.83): pooled address-read score; user does not return a list of Items.
3. `front-end/front-end` `GET /customers/{id}` (fit 0.17): weak overlap on common fields only.

**Evidence:** orders `OrdersController.java#L71`, `AsyncGetService.java#L74`; carts `payloads/carts/payloads.md#L26`.

**What would settle it:** the items URL a real client sends, or the name `carts` resolving to the carts service in the deployment config.

### Kept with a warning (not escalated)

- front-end POST /register -> user POST /register: the caller forwards the body unchanged and reads only the common field `id`; user returns `{id}`. The 0.06 fit rests on a common field, so it does not contradict. Host and path match.
- orders -> user GET /cards/{id} (runtime): checker artefact; the user card sample (`longNum`, `expires`, `ccv`, `id`) fits the Card read (graph fit 0.76). The orders `Card` class was not read in this pass, so a warning stays.

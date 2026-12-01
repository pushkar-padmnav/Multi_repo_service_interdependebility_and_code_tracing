# Map Verification

On 2026-12-01, I checked 33 HTTP calls and 1 queue link from `graph.json` against the sample payloads in `payloads/*/payloads.json`, using `verify.py` and then reading the wiki pages myself. The sources are the 8 repo wikis on disk. No OpenWiki MCP server was used.

| Scenario | Count | Verification |
|---|---|---|
| S1 aligned | 9 (8 HTTP + 1 queue) | `verified` |
| S2 name-only (no body on either side) | 17 | `not-payload-checked` |
| S13 payload not decisive (common fields only) | 6 | `not-payload-checked` |
| S3 payload weak | 2 | 1 `verified` (explained), 1 `warning` |
| S3b / S4 / S5 / S6 / S7 / S8 / S11 / S14 | 0 | — |

The checker found no swaps (S5), no payload-only matches (S6), no orphans (S8) and no queue mismatches (S11). Every edge in the map keeps its callee.

## Corrections made

None. No call had a better payload home elsewhere (no S4 or S5), so no edge was re-pointed. No edge was dropped or downgraded.

## Needs a human

### 1. orders GET runtime `http://cart/carts/{id}/items`
**Question:** Is `cart` a real deployed hostname for carts, or a stale example in the orders wiki? The edge stays on carts either way. The answer decides whether to record `cart` as an alias, and whether clients that copy the orders example can reach the service.

| Option | Name evidence | Payload fit | Notes |
|---|---|---|---|
| **A. carts `GET /carts/{customerId}/items`, with `cart` a stale example** (current; recommended) | front-end builds the items URL as `http://carts/carts/{custId}/items` (front-end `api/user-and-orders.md`). The path exists only on carts. | 0.52 on `quantity`, `unitPrice` | orders names only 2 of the 4 Item fields (`partial` sample). No other service fits. |
| B. carts, same endpoint, with `cart` a live DNS alias | `cart` is carts's Java package and Mongo collection name (carts `architecture/persistence.md`). No wiki gives it as a hostname or container name. | 0.52 | If confirmed, add `cart` to `_aliases.json`. |
| C. `external:cart` (an undocumented gateway or service) | none | 0.00 | No evidence. Least likely. |

**What would settle it:** the deployment or compose file that defines the carts container, or a DNS or service record for `cart`. The edge is marked `warning` with these options in `graph.verified.json`.

## Warnings kept

- **orders → carts items** (above). The host `cart` in the orders wiki example is not tied to carts by any wiki.
- **Port mismatch** on calls to catalogue, user and payment. This is carried over from `graph.json` and does not affect the callee.
- **front-end → user `POST /register`** (S3, fit 0.59). The gap is explained, so the call is `verified`. The front-end sample is a partial sender body: its payload page says first and last name are also sent, but their keys are not documented. user accepts `username`, `password`, `email`, `firstName` and `lastName`. No other endpoint fits better.

## Payload-sample defects found (not map errors)

- **user `GET /addresses/{id}` and `GET /cards/{id}`:** the example bodies contain `_links.self.href`, but the field lists name only `_links`. As a result, the orders address and card fetches score 0.0 on the mapped endpoint and 1.0 on `/customers/{id}`. This is a common-field tie (S13), so the edges were not moved.
- **orders search response:** it uses a placeholder rel, `_embedded.<rel>`. front-end's wiki names the rel as `_embedded.customerOrders`.
- **`front-end POST /addresses`:** the checker reports `best` = `/register` at fit 0.0. This is a tie-break artefact. The fit on the mapped endpoint is 1.0 (`userID`).

## Lookalikes noted

front-end serves the same paths as user (`/customers/{id}`, `/addresses`, `/cards`, `/register`, `/login`) and as orders and catalogue, because it proxies them. On common fields, these give payload ties (for example, orders `GET http://user/customers/{id}` matches both user and front-end at 1.0). Name evidence decides each of these calls: the host is `user`, taken from user's HATEOAS links. None was moved.

## Not payload-checked

**S2 (no body on either side), 17 calls:**
- front-end → catalogue: `GET /catalogue{rest}`, `/catalogue/images/{path}`, `/tags`, `/catalogue/{id}`
- front-end → carts: `DELETE /carts/{custId}`, `DELETE /carts/{custId}/items/{id}`, `GET …/merge`
- front-end → orders: `GET /orders/{path}`
- front-end → user: `GET /customers`, `/customers/{custId}/cards`, `/customers/{custId}/addresses`, `/addresses`, `/cards`, `/cards/{id}`; `POST /customers`; `DELETE /{customers|addresses|cards}/{id}`; the runtime HAL-link `GET`

**S13 (common fields only), 6 calls:**
- orders → user: `GET` customer, address and card
- front-end → carts: `GET /carts/{custId}/items`
- front-end → orders: `GET /orders/search/customerId`
- front-end → user: `GET /customers/{custId}`

## Uncalled endpoints (S9)

- front-end's own endpoints, such as `/cart`, `/register` and `/orders`, are called by the browser.
- catalogue `GET /catalogue` and `/catalogue/size` are reached through front-end's `/catalogue{rest}` proxy call.
- No orphan calls needed a home.

## Other open questions carried from the map (not routing questions)

These do not change any edge. They are listed so they are not lost:
- Which ports are reachable in deployment (80 compared with 8080/8084).
- orders, shipping and queue-master state no hostname of their own.
- The routes of `edge-router` are undocumented.
- Other consumers of `shipping-task` are unknown.
- orders's optional HTTP proxy.
- Endpoints with no documented caller.

Full detail is in `graph.json` under `open_questions`.

## Outputs

- `service-map/verification.json`: the checker output plus `verification`, `decision`, `reason` and `evidence` per call, the `human_review` list and a `summary`.
- `service-map/graph.verified.json`: `graph.json` with `verification` added on every call and edge, and `options` on the warned call.

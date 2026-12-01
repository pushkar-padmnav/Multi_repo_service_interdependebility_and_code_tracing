# Service Map

Generated from OpenWiki wikis by openwiki-service-map on 2026-11-30 (wiki files only; no OpenWiki MCP server and no source code used).
Legend: solid arrow = proven, dashed = likely, dotted = candidate. Thick arrow = queue.

**Totals:** 8 services in 8 repos, 9 edges (7 proven, 2 likely, 0 candidate), 37 calls (31 proven, 6 likely), 1 async link, 0 unmatched publishers.

## Services Overview

| Service | Repo | Hostnames | Port | Kind | Owns data |
|---|---|---|---|---|---|
| front-end | storefront | `front-end` (dev only) | 8079 (image), 8080 (`make server`) | web-frontend / BFF | session-db (Redis, optional) |
| orders | orders | `orders` | 8082 default; image 80 | http-api | orders-db (MongoDB) |
| user | identity | `user` | 8084 binary/dev; 8080 release image; compose maps to 80 ⚠ | http-api | user-db (MongoDB `users`) |
| baskets | basket-svc | `baskets` (alias, from storefront compose) | 8081 default; image 80 | http-api | baskets-db (MongoDB) |
| inventory | inventory-svc | `inventory` | 80 binary; 8080 image ⚠ | http-api | inventory-db (MySQL `lampsdb`) |
| billing | billing-svc | `billing` | 8080 binary; 80 in compose (inferred) ⚠ | http-api | none (stateless) |
| dispatch | dispatch-svc | `dispatch` | 8080 default; image 80 | http-api | none; publishes to RabbitMQ |
| fulfil-worker | fulfil-worker | `fulfil-worker` (alias, from storefront compose) | 8080 default; image 80 (health/metrics only) | worker | none |

External nodes (no repo in the workspace builds them): `rabbitmq`, `edge-router` (named only in storefront's `test/docker-compose.yml`), `zipkin`, and the databases above.

## Dependency Graph

```mermaid
flowchart LR
  browser(["Browser"]) --> front_end["front-end<br/>(storefront)"]
  edge_router{{"edge-router<br/>(external, role unknown)"}}
  front_end -->|"HTTP 4 calls"| inventory["inventory<br/>(inventory-svc)"]
  front_end -->|"HTTP 6 calls"| baskets["baskets<br/>(basket-svc)"]
  front_end -->|"HTTP 3 calls"| orders["orders<br/>(orders)"]
  front_end -->|"HTTP 15 calls"| user["user<br/>(identity)"]
  front_end -.->|"HTTP runtime HAL links (2)"| user
  orders -->|"POST /billingAuth"| billing["billing<br/>(billing-svc)"]
  orders -->|"POST /dispatch"| dispatch["dispatch<br/>(dispatch-svc)"]
  orders -.->|"HTTP runtime URLs: customer/address/card"| user
  orders -.->|"HTTP runtime URL: items"| baskets
  dispatch ==>|"queue: dispatch-task"| rabbitmq[("rabbitmq")]
  rabbitmq ==>|"queue: dispatch-task"| fulfil_worker["fulfil-worker"]
  front_end --- session_db[("session-db Redis")]
  orders --- orders_db[("orders-db Mongo")]
  user --- user_db[("user-db Mongo")]
  baskets --- baskets_db[("baskets-db Mongo")]
  inventory --- inventory_db[("inventory-db MySQL")]
```

The front-end → user pair has both a proven edge (15 literal-URL calls) and 2 likely calls (runtime HAL links). In graph.json they are one edge with status `proven`.

## Synchronous Calls

Evidence shows wiki pages (repo: page); the full list with `repo://` code references is in `graph.json`.

| Caller | Callee | Method and path (caller → callee) | Status | Checks | Payload | Evidence |
|---|---|---|---|---|---|---|
| front-end | inventory | `GET /inventory/images/{path}` → `GET /inventory/images/{file}` | proven | host, path:exact | not comparable | storefront: `api/catalogue-and-basket.md`<br>inventory-svc: `reference/http-api.md#get-inventoryimagesfile--static-images`<br>storefront: `architecture/backend-service-endpoints.md` |
| front-end | inventory | `GET /inventory/{path}` → `GET /inventory/size` | proven | host, path:exact | not comparable | storefront: `api/catalogue-and-basket.md`<br>inventory-svc: `reference/http-api.md#get-inventorysize--count-lamps`<br>storefront: `frontend/static-storefront-ui.md` |
| front-end | inventory | `GET /inventory/{id}` → `GET /inventory/{id}` | proven | host, path:exact, payload | confirms | storefront: `api/catalogue-and-basket.md`<br>inventory-svc: `reference/http-api.md#get-inventoryid--one-lamp` |
| front-end | inventory | `GET /tags` → `GET /tags` | proven | host, path:exact | not comparable | storefront: `architecture/backend-service-endpoints.md`<br>inventory-svc: `reference/http-api.md#get-tags--all-tag-names`<br>storefront: `api/catalogue-and-basket.md` |
| front-end | baskets | `GET /baskets/{custId}/items` → `GET /baskets/{customerId}/items` | proven | host, alias, path:exact | not comparable | storefront: `api/catalogue-and-basket.md`<br>basket-svc: `api/rest-endpoints.md#get-basketscustomeriditems`<br>storefront: `concepts/customer-identity-and-sessions.md` |
| front-end | baskets | `DELETE /baskets/{custId}` → `DELETE /baskets/{customerId}` | proven | host, alias, path:exact | not comparable | storefront: `api/catalogue-and-basket.md`<br>basket-svc: `api/rest-endpoints.md#delete-basketscustomerid` |
| front-end | baskets | `DELETE /baskets/{custId}/items/{id}` → `DELETE /baskets/{customerId}/items/{itemId}` | proven | host, alias, path:exact | not comparable | storefront: `api/catalogue-and-basket.md`<br>basket-svc: `api/rest-endpoints.md#delete-basketscustomeriditemsitemid` |
| front-end | baskets | `POST /baskets/{custId}/items` → `POST /baskets/{customerId}/items` | proven | host, alias, path:exact, payload | confirms | storefront: `api/catalogue-and-basket.md`<br>basket-svc: `api/rest-endpoints.md#post-basketscustomeriditems` |
| front-end | baskets | `PATCH /baskets/{custId}/items` → `PATCH /baskets/{customerId}/items` | proven | host, alias, path:exact, payload | confirms | storefront: `api/catalogue-and-basket.md`<br>basket-svc: `api/rest-endpoints.md#patch-basketscustomeriditems` |
| front-end | baskets | `GET /baskets/{custId}/merge?sessionId={sessionId}` → `GET /baskets/{customerId}/merge` | proven | host, alias, path:exact | not comparable | storefront: `api/user-accounts-and-auth.md`<br>basket-svc: `api/rest-endpoints.md#get-basketscustomeridmergesessionidsessionid` |
| front-end | orders | `POST /orders` → `POST /orders` | proven | host, path:exact, payload | confirms | storefront: `api/orders-and-checkout.md`<br>orders: `architecture/service-overview.md#http-surface`<br>orders: `workflows/order-placement.md` |
| front-end | orders | `GET /orders/search/customerId?sort=date&custId={custId}` → `GET /orders/search/customerId` | proven | host, path:exact, payload | confirms | storefront: `api/orders-and-checkout.md`<br>orders: `architecture/service-overview.md#http-surface` |
| front-end | orders | `GET /orders/{path}` → `GET /orders/{id}` | proven | host, path:exact | not comparable | storefront: `api/orders-and-checkout.md`<br>orders: `architecture/service-overview.md#http-surface` |
| front-end | user | `GET /login` → `GET /login` | proven | host, path:exact, payload | confirms | storefront: `api/user-accounts-and-auth.md`<br>identity: `architecture/http-api.md#route-table`<br>identity: `concepts/authentication.md` |
| front-end | user | `POST /register` → `POST /register` | proven | host, path:exact, payload | confirms | storefront: `api/user-accounts-and-auth.md`<br>identity: `architecture/http-api.md#route-table` |
| front-end | user | `GET /customers/{custId}` → `GET /customers/{id}` | proven | host, path:exact, wiki-review | confirms | storefront: `api/orders-and-checkout.md`<br>identity: `architecture/http-api.md#endpoint-response-shaping`<br>storefront: `api/user-accounts-and-auth.md` |
| front-end | user | `GET /customers/{custId}/cards` → `GET /customers/{id}/cards` | proven | host, path:exact, wiki-review | weak ⚠ Field naming not confirmed: identity cards carry longNum, the front-end output is 'number'. If the front-end reads a 'number' field from identity the result is empty. | storefront: `api/user-accounts-and-auth.md`<br>identity: `architecture/http-api.md#endpoint-response-shaping` |
| front-end | user | `GET /customers/{custId}/addresses` → `GET /customers/{id}/addresses` | proven | host, path:exact, payload | confirms | storefront: `api/user-accounts-and-auth.md`<br>identity: `architecture/http-api.md#endpoint-response-shaping` |
| front-end | user | `GET /customers` → `GET /customers` | proven | host, path:exact | not comparable | storefront: `api/user-accounts-and-auth.md`<br>identity: `architecture/http-api.md#route-table` |
| front-end | user | `POST /customers` → `POST /customers` | proven | host, path:exact | not comparable | storefront: `api/user-accounts-and-auth.md`<br>identity: `architecture/http-api.md#route-table` |
| front-end | user | `DELETE /customers/{id}` → `DELETE /{entity}/{id}` | proven | host, path:generic, wiki-review | not comparable | storefront: `api/user-accounts-and-auth.md`<br>identity: `architecture/http-api.md#request-decoding`<br>identity: `architecture/persistence.md` |
| front-end | user | `GET /addresses` → `GET /addresses` | proven | host, path:exact | not comparable | storefront: `api/user-accounts-and-auth.md`<br>identity: `architecture/http-api.md#route-table` |
| front-end | user | `POST /addresses` → `POST /addresses` | proven | host, path:exact, payload | confirms | storefront: `api/user-accounts-and-auth.md`<br>identity: `architecture/http-api.md#route-table` |
| front-end | user | `DELETE /addresses/{id}` → `DELETE /{entity}/{id}` | proven | host, path:generic, wiki-review | not comparable | storefront: `api/user-accounts-and-auth.md`<br>identity: `architecture/http-api.md#request-decoding`<br>identity: `architecture/persistence.md` |
| front-end | user | `GET /cards` → `GET /cards` | proven | host, path:exact | not comparable | storefront: `api/user-accounts-and-auth.md`<br>identity: `architecture/http-api.md#route-table` |
| front-end | user | `GET /cards/{id}` → `GET /cards/{id}` | proven | host, path:exact | not comparable | storefront: `api/user-accounts-and-auth.md`<br>identity: `architecture/http-api.md#route-table` |
| front-end | user | `POST /cards` → `POST /cards` | proven | host, path:exact, payload | confirms | storefront: `api/user-accounts-and-auth.md`<br>identity: `architecture/http-api.md#route-table` |
| front-end | user | `DELETE /cards/{id}` → `DELETE /{entity}/{id}` | proven | host, path:generic, wiki-review | not comparable | storefront: `api/user-accounts-and-auth.md`<br>identity: `architecture/http-api.md#request-decoding`<br>identity: `architecture/persistence.md` |
| front-end | user | `GET /customers/{custId}/addresses` → `GET /customers/{id}/addresses` | likely | runtime-url-in-payload, path:exact, wiki-review | not comparable | storefront: `api/orders-and-checkout.md`<br>identity: `architecture/http-api.md#endpoint-response-shaping`<br>identity: `concepts/domain-model-and-hateoas.md#hateoas-links` |
| front-end | user | `GET /customers/{custId}/cards` → `GET /customers/{id}/cards` | likely | runtime-url-in-payload, path:exact, wiki-review | not comparable | storefront: `api/orders-and-checkout.md`<br>identity: `architecture/http-api.md#endpoint-response-shaping`<br>identity: `concepts/domain-model-and-hateoas.md#hateoas-links` |
| orders | billing | `POST /billingAuth` → `POST /billingAuth` | proven | host, path:exact, payload | confirms ⚠ Orders sends the whole BillingRequest (address, full card number + CCV, customer, amount); billing reads only 'amount'. Handling of the extra keys is not stated; card data is logged at INFO by orders. | orders: `concepts/order-data-model.md#request-and-billing-value-objects`<br>billing-svc: `architecture/request-pipeline.md#routes`<br>orders: `workflows/order-placement.md#step-by-step`<br>(+3 more in graph.json) |
| orders | dispatch | `POST /dispatch` → `POST /dispatch` | proven | host, path:exact, payload | confirms | orders: `workflows/order-placement.md#step-by-step`<br>dispatch-svc: `api/http-endpoints.md#post-dispatch--enqueue-a-shipment`<br>orders: `concepts/order-data-model.md#embedded--supporting-entities`<br>(+2 more in graph.json) |
| orders | user | `GET /customers/{id}` → `GET /customers/{id}` | likely | runtime-url-in-payload, path:exact, wiki-review | weak ⚠ Orders' Customer model expects addresses/cards arrays; identity does not serialise them on User (sub-resource links only), so orders stores empty lists. Required _links.self.href is present. | orders: `integrations/downstream-services.md#asyncgetservice`<br>identity: `architecture/http-api.md#endpoint-response-shaping`<br>storefront: `api/orders-and-checkout.md`<br>(+3 more in graph.json) |
| orders | user | `GET /addresses/{id}` → `GET /addresses/{id}` | likely | runtime-url-in-payload, path:exact, payload, wiki-review | confirms | orders: `integrations/downstream-services.md#asyncgetservice`<br>identity: `architecture/http-api.md#route-table`<br>storefront: `api/orders-and-checkout.md`<br>(+3 more in graph.json) |
| orders | user | `GET /cards/{id}` → `GET /cards/{id}` | likely | runtime-url-in-payload, path:exact, payload, wiki-review | confirms | orders: `integrations/downstream-services.md#asyncgetservice`<br>identity: `architecture/http-api.md#route-table`<br>storefront: `api/orders-and-checkout.md`<br>(+3 more in graph.json) |
| orders | baskets | `GET /carts/{id}/items` → `GET /baskets/{customerId}/items` | likely | runtime-url-in-payload, alias, path:exact, payload, wiki-review | confirms ⚠ Orders wiki example uses the stale name http://carts/carts/{id}/items; no current service or alias is called 'carts'. Preferred the storefront-produced baskets URL. | orders: `integrations/downstream-services.md#asyncgetservice`<br>basket-svc: `api/rest-endpoints.md#get-basketscustomeriditems`<br>storefront: `api/orders-and-checkout.md`<br>(+3 more in graph.json) |

## Async Communication

| Queue / topic | Producer | Consumer(s) | Broker | Message | Status |
|---|---|---|---|---|---|
| `dispatch-task` (default exchange, routing key `dispatch-task`; the consumer also binds topic exchange `dispatch-task-exchange` with key `dispatch-task`) | dispatch (`POST /dispatch` → `convertAndSend("dispatch-task", shipment)`) | fulfil-worker | RabbitMQ (`rabbitmq`, guest/guest) | `Shipment {id, name}` JSON (Jackson2JsonMessageConverter; consumer default type `works.acme.lamps.dispatch.entities.Shipment`) | proven (queue name + message fit 1.0) |

Chain: `[orders] POST /orders → POST /dispatch → [dispatch] publishes Shipment to dispatch-task → [fulfil-worker] consumes Shipment` (handler only; its Docker spawner is dormant, so nothing further happens).

- Publishers with no consumer: none.
- Consumers with no publisher: none.
- ⚠ The queue is declared non-durable on both sides, and dispatch returns 201 even when publishing fails, so a shipment can be lost without orders noticing.

Evidence: dispatch-svc `integrations/rabbitmq-messaging.md#publishing-path`, `#connection`; fulfil-worker `architecture/dispatch-queue-consumer.md#consumption-flow`, `#broker-topology`.

## Multi-Service Flows

### Place order (checkout): entry `front-end POST /orders`
1. [front-end] needs the `logged_in` cookie; `GET http://user/customers/<custId>` (user) and read `_links.customer`, `_links.addresses`, `_links.cards`.
2. [front-end] in parallel, follow `_links.addresses` and `_links.cards` (user) and take the first entry's `_links.self.href` (null if none).
3. [front-end] `POST http://orders/orders` with `{customer, address, card, items: http://baskets/baskets/<custId>/items}`.
4. [orders] any null link → 406. Otherwise 4 parallel GETs: customer, address, card from user (HAL) and items from baskets (JSON list).
5. [orders] total = Σ quantity × unitPrice + 4.99.
6. [orders] `POST http://billing/billingAuth` (billing). If `authorised=false` or the body is null → 406, and the message goes back to the browser. Billing declines amounts over `-decline` (default 105; storefront's test compose uses 999).
7. [orders] `POST http://dispatch/dispatch` with `Shipment{id=UUID, name=customerId}` → async: dispatch-task → fulfil-worker.
8. [orders] save `CustomerOrder` in orders-db → 201, which front-end relays unchanged.
9. [browser] clears the basket after success (`DELETE /basket` → `DELETE http://baskets/baskets/<custId>`). The server does not clear it.

Failure handling stated in the wikis: each downstream `Future.get` waits `http.timeout` (5 s) on its own, so the chain can take several timeouts; a timeout returns 500. There is no compensation: an authorised payment is not reversed if dispatch or the save fails, a dispatched shipment can exist without an order, and a retry repeats billing and dispatch because there is no idempotency key.

### Add to basket: entry `front-end POST /basket`, `POST /basket/update`
1. [front-end] `GET http://inventory/inventory/<id>` for the price.
2. [front-end] `POST http://baskets/baskets/<custId>/items {itemId, unitPrice}` (expects 201; baskets increments quantity if the item is already there). `/basket/update` sends `PATCH {itemId, quantity, unitPrice}` and expects 202.

### Login / register with basket merge: entry `front-end GET /login`, `POST /register`
1. [front-end] `GET http://user/login` (forwards the Basic `Authorization` header) or `POST http://user/register`.
2. [front-end] sets the session customer id (in Redis session-db when `SESSION_REDIS` is set).
3. [front-end] `GET http://baskets/baskets/<custId>/merge?sessionId=<sid>` merges the anonymous basket and deletes it.

### Browse catalogue: entry `front-end GET /inventory*`, `/tags`
1. [front-end] passes `GET http://inventory/inventory[/size|/<id>]` (with the query string) and `GET http://inventory/tags` straight through, and streams images from `/inventory/images/*` (inventory reads inventory-db).

### Order history: entry `front-end GET /orders`, `/orders/*`
1. [front-end] `GET http://orders/orders/search/customerId?sort=date&custId=<custId>`; `/orders/*` streams `http://orders/orders/<id>`.

### Account details: entry `front-end GET /card`, `/address`, `POST /addresses`, `/cards`
1. [front-end] `GET http://user/customers/<custId>/cards|addresses` → first entry; `POST http://user/addresses|cards` with `userID`.

## Data Ownership

| Service | Store | Shared? |
|---|---|---|
| orders | orders-db (MongoDB, `mongodb://orders-db:27017/data`) | No. Stores copies of the customer, address, card (full card number + CCV) and items fetched from user and baskets |
| user | user-db (MongoDB `users`: collections customers, addresses, cards) | No. Other services hold only links into it |
| baskets | baskets-db (MongoDB `data`) | No |
| inventory | inventory-db (MySQL 5.7 `lampsdb`) | No |
| front-end | session-db (Redis, optional) | No |
| billing, dispatch, fulfil-worker | none | dispatch and fulfil-worker share the RabbitMQ queue `dispatch-task` |

## How the matching was decided

- **Inputs:** `service-inventory/services.json` (8 services) and `payloads/*/payloads.json` (8 repos). `scripts/match.py` ran first; results are in `_candidates.json`: 27 proven, 6 likely, 1 candidate, 1 unresolved, plus 1 queue link.
- **Aliases** (`_aliases.json`): `baskets` → basket-svc and `fulfil-worker` → fulfil-worker. Both come from storefront's `test/docker-compose.yml`, which the wiki says runs the `acmedemo/*` images for these hosts; basket-svc's image is `acmedemo/baskets` and its `spring.application.name` is `baskets`. `carts` was **not** accepted as an alias, because it appears only inside a URL in an orders wiki example.
- **Domain suffix:** front-end and orders both support `--domain=<suffix>`, which defaults to empty. All edges assume bare hostnames.
- **Upgraded in review:**
  - front-end `DELETE /customers|addresses|cards/{id}`: likely → **proven**. Identity's generic `DELETE /{entity}/{id}` uses the entity segment as the collection name, and those three collections exist.
  - front-end runtime HAL-link GET: unresolved → **likely**, split into two calls. Identity's `AddCustomer` emits `http://user/customers/<id>/addresses|cards`.
  - orders items GET: candidate → **likely**. The URL's real producer, storefront, sends `http://baskets/baskets/<custId>/items`. The `carts` name in the orders wiki is treated as stale.
- **Payload reviews:** front-end `GET /customers/{id}` was weak → confirmed (only a wildcard in the sampler lowered the score). front-end `GET /customers/{id}/cards` stays weak with a warning (`number` vs `longNum`). orders `GET /customers/{id}` stays weak with a warning (`addresses`/`cards` arrays are not serialised). The orders → billing payload confirms, but billing reads only `amount`.
- **Not edges:** Zipkin tracing, the dormant Docker spawner in fulfil-worker, the startup UDP dial to 8.8.8.8 (billing, user), and orders' optional HTTP proxy (`proxy.host`, off by default).
- Per-caller review notes are in `_notes/front-end.md`, `_notes/orders.md` and `_notes/dispatch.md`.

## Open Questions

1. front-end `GET /card`: identity returns cards with `longNum`, but front-end answers `{number: <last 4>}`. Which identity field does it read? (The wiki does not say; if it reads `number`, the result is empty.)
2. orders: the orders wiki's example items URI is `http://carts/carts/{id}/items`. No service is named `carts`, and storefront sends `http://baskets/baskets/<custId>/items`. Is `carts` just a leftover name? (This map assumes it is.)
3. orders → user/baskets targets are runtime URLs from the request body, with no allow-list. Any other client of `POST /orders` could point orders somewhere else.
4. orders' Customer model expects `addresses`/`cards` arrays that identity does not serialise. Are the empty lists in stored orders and billing requests intended?
5. Ports: the wikis give conflicting in-container listen ports for billing (8080 vs 80), user (8084 / 8080 / compose 80) and inventory (80 vs 8080). Every caller uses the default port 80, so only variants that listen on 80 are reachable as documented.
6. Does any deployment set a `--domain` suffix (front-end, orders)?
7. edge-router: it is named in storefront's `test/docker-compose.yml`, but no wiki describes it and no repo builds it. Does it sit in front of front-end and act as the real external entry point?
8. front-end's production hostname and port are not stated (dev: `front-end:8080`; image default 8079).
9. fulfil-worker's deployment hostname is not stated. This matters only for monitoring, since it serves only `/health` and `/prometheus`.
10. dispatch → fulfil-worker uses a non-durable queue, and dispatch returns 201 even when publishing fails. Is message loss acceptable?
11. orders sends the full card data to billing, which reads only `amount`. Is that intended?

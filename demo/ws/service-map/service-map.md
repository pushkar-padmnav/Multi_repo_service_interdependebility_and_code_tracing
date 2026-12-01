# Service Map

Generated from OpenWiki wikis by openwiki-service-map on 2026-12-01. The sources are the 8 repo wikis on disk (no MCP server), `service-inventory/services.json` and `payloads/*/payloads.json`. Every repo is marked **deprecated** in its README.

Legend: solid arrow = proven, dashed = likely, dotted = candidate. After review, every edge is **proven**.

Machine-readable form: [`graph.json`](graph.json). The audit trail is in [`_candidates.json`](_candidates.json), [`_aliases.json`](_aliases.json) and [`_notes/`](_notes/).

## Services Overview

| Service | Repo | Hostnames | Port (listen) | Kind | Owns data |
|---|---|---|---|---|---|
| front-end | front-end | `front-end` (dev/e2e container) | 8079 (`PORT`); dev 8080 | web-frontend: storefront + API proxy/BFF | HTTP sessions (memory or Redis `session-db`) |
| catalogue | catalogue | `catalogue` | flag 80; image 8080 ⚠ | http-api: product catalogue (read-only) | MySQL `catalogue-db/socksdb` |
| carts | carts | `carts` | 8081; image 80 | http-api: shopping cart | MongoDB `carts-db/data` |
| orders | orders | *not stated* (callers use `orders`) | 8082; image 80 | http-api: order orchestration | MongoDB `orders-db` (`CustomerOrder`) |
| payment | payment | `payment` | 8080; compose 8082:80 ⚠ | http-api: payment authorisation | none |
| shipping | shipping | *not stated* (callers use `shipping`) | 8080; image 80 | http-api: shipping (queue producer) | none (publishes to RabbitMQ) |
| queue-master | queue-master | *not stated* | 8080; image 80 | worker: queue consumer | none |
| user | user | `user` (compose, `HATEAOS`, Swagger) | 8084; release image 8080 ⚠ | http-api: customer accounts (HAL) | MongoDB `user-db/users` |
| external:rabbitmq | — | `rabbitmq` | default | broker | queue `shipping-task` |
| external:edge-router | — | `edge-router` | ? | gateway (e2e compose only; routes undocumented) | — |
| external:zipkin | — | `zipkin` | 9411 | optional tracing collector | — |

⚠ The listen port does not match the port callers use (80). See the open questions.

## Dependency Graph

```mermaid
flowchart LR
  browser(["Browser / storefront"]) --> alpha
  alpha["front-end<br/>(storefront + BFF)"]
  bravo["catalogue<br/>catalogue"]
  charlie["carts<br/>cart"]
  delta["orders<br/>orders"]
  echo["payment<br/>payment auth"]
  foxtrot["shipping<br/>shipping"]
  golf["queue-master<br/>worker"]
  hotel["user<br/>accounts"]
  mq[("rabbitmq")]

  alpha -->|HTTP catalogue, images, price| bravo
  alpha -->|HTTP cart CRUD + merge| charlie
  alpha -->|HTTP login, register, customers, addresses, cards| hotel
  alpha -->|HTTP runtime HAL links| hotel
  alpha -->|HTTP place / list orders| delta
  delta -->|HTTP runtime URL: customer, address, card| hotel
  delta -->|HTTP runtime URL: items| charlie
  delta -->|HTTP POST /paymentAuth| echo
  delta -->|HTTP POST /shipping| foxtrot
  foxtrot -->|queue: shipping-task| mq
  mq -->|queue: shipping-task| golf
```

## Synchronous Calls

Checks: `host` = the caller's hostname matches a service hostname or name. `path:*` = path match. `payload` = field fit. `runtime-url-in-payload` = the URL was found inside a documented payload. `wiki-review` = settled by reading the wikis.

| Caller | Callee | Method and path | Status | Checks | Payload | Evidence |
|---|---|---|---|---|---|---|
| front-end | catalogue | GET `/catalogue{rest}` → `/catalogue`, `/catalogue/size`, `/catalogue/{id}` | proven (was candidate) | host, path:exact, wiki-review | n/c | alpha `api/catalogue-and-cart.md`; bravo `api/http-api.md` |
| front-end | catalogue | GET `/catalogue/images/{path}` | proven | host, path:exact | n/c | alpha `api/catalogue-and-cart.md` |
| front-end | catalogue | GET `/tags` | proven | host, path:exact | n/c | alpha `architecture/overview.md` |
| front-end | catalogue | GET `/catalogue/{id}` (price lookup; endpoint corrected from `/size`) | proven | host, path:exact | n/c | alpha `api/catalogue-and-cart.md` |
| front-end | carts | GET/POST/PATCH `/carts/{custId}/items` | proven | host, path:exact, payload | confirms (1.0 / 0.66 / 1.0) | alpha `api/catalogue-and-cart.md`; charlie `api/rest-endpoints.md` |
| front-end | carts | DELETE `/carts/{custId}`, `/carts/{custId}/items/{id}` | proven | host, path:exact | n/c | same |
| front-end | carts | GET `/carts/{customerId}/merge?sessionId=` | proven | host, path:exact | n/c | alpha `api/user-and-orders.md#login-and-registration` |
| front-end | orders | GET `/orders/search/customerId?sort=date&custId=` | proven | host(name), path:exact, payload | confirms | alpha `api/user-and-orders.md`; delta `architecture/persistence-and-rest-api.md` |
| front-end | orders | POST `/orders` | proven | host(name), path:exact, payload | confirms (0.5; request 1.0) | alpha `api/user-and-orders.md`; delta `workflows/order-creation.md` |
| front-end | orders | GET `/orders/{path}` (pass-through) | proven | host(name), path:exact | n/c | same |
| front-end | user | GET `/login`; POST `/register` | proven | host, path:exact, payload | confirms (1.0 / 0.55) | alpha `api/user-and-orders.md`; hotel `api/http-api.md` |
| front-end | user | GET `/customers`, `/customers/{id}`, `/customers/{id}/cards`, `/customers/{id}/addresses`, `/addresses`, `/cards`, `/cards/{id}` | proven | host, path:exact (+payload on `/customers/{id}`) | confirms / n/c | same |
| front-end | user | POST `/addresses`, `/cards`, `/customers` | proven | host, path:exact, payload | confirms / n/c | same |
| front-end | user | DELETE `/{customers\|addresses\|cards}/{id}` → `/{entity}/{id}` | proven (was likely) | host, path:generic, wiki-review | n/c | hotel `api/http-api.md#request-decoding` |
| front-end | user | GET runtime `_links.addresses` / `_links.cards` → `/customers/{id}/addresses`, `/customers/{id}/cards` | proven (was candidate → orders, re-targeted) | runtime-url-in-payload, host, path:exact, wiki-review | n/c | alpha `api/user-and-orders.md`; hotel `domain/accounts-and-data-model.md#hateoas-links`, `operations/configuration-and-deployment.md` |
| orders | payment | POST `/paymentAuth` (`http://payment[.domain]`) | proven | host, path:exact, payload | confirms (0.62) | delta `workflows/order-creation.md`, `operations/configuration-and-observability.md`; echo `http-api.md` |
| orders | shipping | POST `/shipping` (`http://shipping[.domain]`) | proven | host(name), path:exact, payload | confirms (1.0) | delta `workflows/order-creation.md`; foxtrot `architecture/shipping-http-api.md` |
| orders | user | GET runtime customer → `/customers/{id}` | proven (was likely) | runtime-url-in-payload, host, path:exact, wiki-review | confirms | delta `workflows/order-creation.md#request`; alpha POST /orders payload; hotel `operations/configuration-and-deployment.md` |
| orders | user | GET runtime address → `/addresses/{id}`; card → `/cards/{id}` (endpoints corrected) | proven (was likely) | same | confirms | same |
| orders | carts | GET runtime items → `/carts/{customerId}/items` | proven (was likely) ⚠ | runtime-url-in-payload, host, path:exact, wiki-review | confirms (0.52) | delta `workflows/order-creation.md#request`; alpha `api/user-and-orders.md` |

n/c = not comparable (no body on one side). Warnings carried on edges in `graph.json`:
- **Port mismatch** on every call to catalogue, user and payment. Callers use port 80, but those images or defaults listen on 8080 (user dev: 8084).
- **Items host:** the orders wiki example uses `http://cart/carts/{id}/items`. No wiki ties `cart` to carts.

## Async Communication

| Queue / topic | Producer | Consumer(s) | Broker | Message | Status |
|---|---|---|---|---|---|
| `shipping-task` (default exchange, routing key `shipping-task`; also bound to topic exchange `shipping-task-exchange`) | shipping (`POST /shipping` → `convertAndSend`) | queue-master (`ShippingTaskHandler.handleMessage`) | RabbitMQ host `rabbitmq`, guest/guest | `Shipment` JSON `{id, name}` + Spring AMQP type-id `works.weave.socks.shipping.entities.Shipment` | proven (queue-name + payload 1.0) |

- Unmatched publishers: none. Unmatched consumers: none.
- Chain: `[orders] create order → POST shipping → [shipping] publishes Shipment → [queue-master] consumes and logs "Received shipment task: <name>"` (Docker spawning is commented out).
- Reliability: the queue is non-durable on both sides. shipping swallows publish errors and still returns 201, so shipments can be lost.

## Multi-Service Flows

### Place order (entry: front-end `POST /orders`)
1. [browser] `order()` → front-end `POST /orders`. This requires the `logged_in` cookie.
2. [front-end] `GET user/customers/{custId}` → `_links.customer`, `_links.addresses`, `_links.cards`.
3. [front-end] In parallel, GET the addresses and cards links (user) and take the first `self` hrefs.
4. [front-end] `POST orders/orders` `{customer, address, card, items: http://carts/carts/{custId}/items}`.
5. [orders] Returns 406 if a field is missing. Otherwise, in parallel: GET customer/address/card (user, HAL) and items (carts, JSON).
6. [orders] `total = Σ quantity×unitPrice + 4.99`, then `POST payment/paymentAuth {address, card, customer, amount}`. Returns 406 if not authorised.
7. [orders] `POST shipping/shipping {id: uuid, name: customerId}` → [shipping] publishes to `shipping-task` → [queue-master] logs.
8. [orders] Saves the `CustomerOrder` snapshot to MongoDB `orders-db` and returns 201. The browser then `DELETE /cart` → front-end → `DELETE carts/carts/{custId}`.
9. Failure handling: each wait has a 5 s timeout (500 on timeout). There is no compensation: payment is not reversed if the shipment or save fails, and the shipment persists if the save fails.

### Login (entry: front-end `GET /login`)
1. [front-end] Forwards Basic auth to user `GET /login` and stores `user.id` in the session.
2. [front-end] `GET carts/carts/{customerId}/merge?sessionId=`. A merge error is only logged.
3. Sets the `logged_in` cookie and returns 200. Returns 401 on failure.

### Register (entry: front-end `POST /register`)
1. [front-end] user `POST /register`. `body.id` becomes the session customer.
2. [front-end] carts merge. A merge error **fails** the request with 500.

### Add / update cart item (entry: front-end `POST /cart`, `POST /cart/update`)
1. [front-end] catalogue `GET /catalogue/{id}` for the price.
2. [front-end] carts `POST` (201) or `PATCH` (202) `/carts/{custId}/items`.

### Browse catalogue (entry: front-end `GET /catalogue*`, `/tags`)
1. [front-end] Proxies to catalogue and streams images. [catalogue] reads MySQL `socksdb`.

### List orders (entry: front-end `GET /orders`)
1. [front-end] orders `GET /orders/search/customerId?sort=date&custId=` → `_embedded.customerOrders` (404 → `[]`).

## Data Ownership

| Service | Store | Shared? |
|---|---|---|
| front-end | Redis `session-db` (optional) or in-memory sessions | No |
| catalogue | MySQL `catalogue-db:3306/socksdb` | No |
| carts | MongoDB `carts-db:27017/data` (`cart`, `item`) | No in runtime. front-end's e2e helper empties these collections directly (test only, via stale host `test_cart-db_1`) |
| orders | MongoDB `orders-db` (`CustomerOrder`, denormalised snapshots of customer/address/card/items/shipment) | No. It copies data owned by user and carts |
| user | MongoDB `users` at `MONGO_HOST` (`user-db`) | No |
| shipping → queue-master | RabbitMQ queue `shipping-task` (non-durable) | Shared broker |
| payment, queue-master | none | — |

## How the matching was decided

- **Inputs:** services.json (8 services, 33 outbound calls, 2 messaging entries) and payloads for all 8 repos. `match.py` result before review: 26 proven, 5 likely, 2 candidate, plus 1 queue link.
- **Aliases:** none accepted (`_aliases.json` = `[]`). `cart` was rejected because it appears only in an example URL, a Java package and an Express sub-app name, never as carts's image, build context or application name. orders and shipping match by service name / `spring.application.name`.
- **Domain suffixes stripped:** front-end `--domain`; orders `domain` (for payment and shipping).
- **Runtime URLs resolved:**
  - user HAL links use `HATEAOS=user` (user images).
  - front-end builds the order body from those links plus `http://carts/carts/{custId}/items` (front-end POST /orders payload).
  - So orders's four runtime GETs go to user (×3) and carts.
- **Upgrades:**
  - front-end `/catalogue{rest}`: candidate → proven, because the wiki states it proxies list/size/detail.
  - front-end DELETE generic: likely → proven, because user uses the entity segment as the collection name.
  - orders runtime ×4: likely → proven, because the producer and host are documented.
- **Re-targeted:** the front-end runtime GET. The script proposed orders on payload similarity alone. The wiki says it follows user `_links.addresses` / `_links.cards`, so it now points to user.
- **Endpoint corrections (script tie-breaks):**
  - front-end `/catalogue/{id}`: the script picked `/size`.
  - orders address and card: the script picked `/customers/{id}`; corrected to `/addresses/{id}` and `/cards/{id}`.
- **No downgrades.** No payload check was `weak` or `contradicts`.

## Open Questions

1. **Items host `cart`.** The orders wiki example uses `http://cart/carts/{id}/items`, but front-end sends `http://carts/carts/...`. Is `cart` a real deployed name for carts, or a stale example? The map uses carts.
2. **Ports.** Callers reach catalogue, user and payment on port 80. catalogue's image listens on 8080, user's release image on 8080 (dev 8084), and payment's default is 8080 (its Dockerfile is missing). Which ports are reachable in deployment?
3. **No stated hostnames.** orders, shipping and queue-master state no hostname of their own. The edges assume the DNS name equals the service name.
4. **edge-router.** It appears only in front-end's e2e compose. Its routes are not described, so no edge is drawn.
5. **Other consumers of `shipping-task`.** queue-master is the only documented consumer. Consumers outside this workspace are unknown.
6. **Uncalled endpoints.**
   - carts `/items/**` (Spring Data REST)
   - orders PUT/PATCH/DELETE `/orders/{id}`
   - shipping GET stubs
   - queue-master `/health` and `/prometheus`
7. **orders HTTP proxy.** The optional proxy (`proxy.host`/`proxy.port`) may sit between orders and all its callees. No deployment value is documented.

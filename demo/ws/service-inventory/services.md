# Service inventory

Source: the OpenWiki files on disk for 8 repos (no MCP server). This is step 1 of cross-repo mapping. Outbound targets are written exactly as each wiki states them; they have **not** been matched to services yet. Each fact's evidence (wiki page plus `repo://` claim reference) is in [`services.json`](services.json). Research notes for each repo are in [`_notes/`](_notes/).

Every repo's README marks it **deprecated**.

## Summary

| Repo | Service | Kind | Hostnames (other services use) | Ports | Endpoints | Outbound targets | Queues |
|---|---|---|---|---|---|---|---|
| front-end | front-end | web-frontend (Node/Express storefront + API proxy) | `front-end` (dev/e2e container name) | listen 8079 (`PORT`); dev 8080 published | 28 | `http://catalogue`, `http://catalogue/tags`, `http://carts/carts`, `http://orders`, `http://user`, runtime HAL links | — |
| catalogue | catalogue | http-api (Go/go-kit catalogue) | `catalogue` | flag default 80; image 8080; compose 8080:80 ⚠ | 5 | — | — |
| carts | carts | http-api (Spring Boot cart) | `carts` | default 8081; image 80; compose-zipkin 8081:80 | 9 | — | — |
| orders | orders | http-api (Spring Boot orders) | *unknown* | default 8082; image 80 | 7 | `http://payment[.domain]/paymentAuth`, `http://shipping[.domain]/shipping`, runtime URLs from the request body | — |
| payment | payment | http-api (Go/go-kit payment auth) | `payment` | default 8080; compose 8082:80 ⚠ | 1 | — | — |
| shipping | shipping | http-api (Spring Boot shipping) | *unknown* | default 8080; image 80 | 3 | — | publishes `shipping-task` |
| queue-master | queue-master | worker (Spring Boot AMQP consumer) | *unknown* | default 8080; image 80 | 0 (ops only) | — | consumes `shipping-task` |
| user | user | http-api (Go/go-kit accounts) | `user` | default 8084; release image 8080; compose 8080:80 ⚠ | 14 | — | — |

⚠ = the published port does not match the listen port (see that service's notes).

**Totals:** 8 repos, 8 services, 0 libraries, 0 unclassified. 67 endpoints, 33 outbound call entries across 8 distinct targets (including `runtime`), 2 messaging entries on one queue, and 9 open questions.

---

## front-end / front-end

Node.js/Express. One process that serves the static jQuery storefront in `public/` and a JSON API. The API proxies and orchestrates the backend services. Its only state is the HTTP session (in memory, or Redis at `session-db` when `SESSION_REDIS` is set).

- **Hostnames:** `front-end`. This comes from the Makefile dev container name and from the e2e tests, which browse `http://front-end:8080/`. No production name is documented.
- **Ports:** listens on `PORT`, default 8079 (the image sets 8079). The Makefile `server` target sets PORT=8080 and publishes 8080. The smoke test maps host 8080 to container 8079.
- **Backend addressing:** `api/endpoints.js` uses bare hostnames. Starting with `--domain=<suffix>` appends `.<suffix>` to every host.

**Serves (http)**

| Method | Path | Summary |
|---|---|---|
| GET | `/catalogue/images/{path}` | stream product images |
| GET | `/catalogue`, `/catalogue/size`, `/catalogue/{id}`, `/tags` | product proxies |
| GET / DELETE | `/cart` | read / delete cart |
| DELETE | `/cart/{id}` | remove item |
| POST | `/cart`, `/cart/update` | add / update item (price looked up from catalogue) |
| GET | `/login` | Basic-auth login, sets `logged_in` cookie |
| POST | `/register` | register and log in |
| GET | `/customers`, `/customers/{id}`, `/addresses`, `/cards`, `/cards/{id}`, `/card`, `/address` | account proxies |
| POST | `/addresses`, `/cards`, `/customers` | create (customers is testing only) |
| DELETE | `/customers/{id}`, `/addresses/{id}`, `/cards/{id}` | testing only |
| GET | `/orders`, `/orders/{path}` | list orders / pass-through |
| POST | `/orders` | place order |

Ops: `GET /metrics`.

**Calls** (`url_source: config`, built in `api/endpoints.js`)

| Target | Method + path | Purpose |
|---|---|---|
| `http://catalogue` | GET `/catalogue{rest}`, `/catalogue/images/{path}`, `/catalogue/{id}` | catalogue proxy, images, price lookup |
| `http://catalogue/tags` | GET `/tags` | tags |
| `http://carts/carts` | GET/POST/PATCH `/carts/{custId}/items`; DELETE `/carts/{custId}`, `/carts/{custId}/items/{id}`; GET `/carts/{customerId}/merge?sessionId=` | cart operations and the post-login merge |
| `http://orders` | GET `/orders/search/customerId?sort=date&custId=`; POST `/orders`; GET `/orders/{path}` | orders |
| `http://user` | GET `/login`; POST `/register`; GET `/customers[/{id}[/cards\|/addresses]]`, `/addresses`, `/cards[/{id}]`; POST `/addresses`, `/cards`, `/customers`; DELETE `/{entity}/{id}` | accounts |
| `runtime` | GET | follows the customer's `_links.addresses` and `_links.cards` from user to build an order |

Infra: Redis `session-db` (optional).

## catalogue / catalogue

Go/go-kit, read-only product catalogue over MySQL `socksdb`.

- **Hostnames:** `catalogue`, the compose service name in this repo's `docker-compose.yml`.
- **Ports:** the `-port` flag defaults to 80. The image runs `-port=8080` and EXPOSEs 8080. Compose publishes `8080:80` and the tests call port 80, so neither reaches the 8080 listener.

**Serves (all GET):** `/catalogue` (query `tags`, `sort`, `page`, `size`), `/catalogue/size`, `/catalogue/{id}`, `/tags`, `/catalogue/images/{file}`. Ops: `/health`, `/metrics`.

**Calls:** none. Infra: MySQL `catalogue-db:3306/socksdb`; optional Zipkin.

## carts / carts

Spring Boot 2.0 shopping-cart service over MongoDB. Every endpoint is keyed by an opaque `customerId`.

- **Hostnames:** `carts`. This is the Swagger host and the Dredd target `http://carts/`.
- **Ports:** default 8081. Both Dockerfiles start with `--port=80`. The zipkin compose file maps 8081 to 80.

**Serves:**

| Method | Path |
|---|---|
| GET / DELETE | `/carts/{customerId}` |
| GET | `/carts/{customerId}/merge?sessionId=` |
| GET / POST / PATCH | `/carts/{customerId}/items` |
| GET / DELETE | `/carts/{customerId}/items/{itemId}` |
| GET | `/items/**` (Spring Data REST) |

Ops: `/health`, `/metrics`.

**Calls:** none. Infra: MongoDB `carts-db:27017/data`; optional Zipkin.

## orders / orders

Spring Boot 1.4 order service. It orchestrates order creation and stores denormalised `CustomerOrder` documents in MongoDB.

- **Hostnames:** *not stated* (see the open questions).
- **Ports:** default 8082; the images use 80.

**Serves:** POST `/orders` (custom orchestration; returns 201, or 406 when the order is invalid or payment is declined). GET `/orders`, `/orders/{id}`, `/orders/search/customerId?custId=`. PUT/PATCH/DELETE `/orders/{id}` (Spring Data REST defaults). Ops: `/health`, `/metrics`.

**Calls**

| Target | Source | Method + path | Purpose |
|---|---|---|---|
| `http://payment[.domain]/paymentAuth` | config (fixed host + `domain`) | POST `/paymentAuth` | authorise `{address, card, customer, amount}` |
| `http://shipping[.domain]/shipping` | config | POST `/shipping` | create shipment `{id, name}` |
| `runtime` ×4 | URLs taken from the request body | GET | customer, address, card (HAL); items (JSON). The wiki's example hosts are `user` and `cart` (`http://cart/carts/{id}/items`) |

Infra: MongoDB `orders-db`; optional Zipkin; an optional HTTP proxy for all outbound calls (`proxy.host` and `proxy.port`).

## payment / payment

Go/go-kit payment-authorisation service. It approves amounts up to `-decline` (default 105). It has no storage and makes no outbound calls.

- **Hostnames:** `payment` (the Swagger host).
- **Ports:** `-port` defaults to 8080. Compose maps host 8082 to container 80, and the service Dockerfile is missing from the snapshot.

**Serves:** POST `/paymentAuth` `{amount}` → `{authorised, message}`. Ops: `/health`, `/metrics`.

**Calls:** none. Infra: optional Zipkin.

## shipping / shipping

Spring Boot 1.4 shipping service. It accepts shipments over HTTP and enqueues them on RabbitMQ.

- **Hostnames:** *not stated*.
- **Ports:** default 8080; the image uses 80.

**Serves:** POST `/shipping` (returns 201 even when the publish fails); GET `/shipping` and `/shipping/{id}` (stubs). Ops: `/health`, `/metrics`.

**Messaging:** **publishes** `Shipment` JSON with `convertAndSend("shipping-task", …)`. That sends to the default exchange with routing key `shipping-task`, which delivers to queue `shipping-task` (non-durable). It also declares topic exchange `shipping-task-exchange` with a binding on the same key, but does not publish to it.

**Calls:** none. Infra: RabbitMQ at host `rabbitmq` (guest/guest); optional Zipkin.

## queue-master / queue-master

Spring Boot 1.4 RabbitMQ worker. It only logs each shipment; the Docker-spawning code is commented out.

- **Hostnames:** *not stated*.
- **Ports:** default 8080; the image uses 80.

**Serves:** no business endpoints. Ops: `/health`, `/prometheus`.

**Messaging:** **consumes** queue `shipping-task`, bound to `shipping-task-exchange` with key `shipping-task`. The message type is `works.weave.socks.shipping.entities.Shipment` (JSON `{id, name}`).

**Calls:** none. Infra: RabbitMQ at host `rabbitmq`; a Docker daemon (dormant).

## user / user

Go/go-kit customer-accounts service: login, registration, customers, addresses and cards, returned as HAL+JSON. Data is in MongoDB `users`.

- **Hostnames:** `user`. It is the compose service name, the `HATEAOS` link domain set in the image, and the Swagger host.
- **Ports:** `-port` defaults to 8084. The release image runs 8080. Compose publishes `8080:80` against the dev image on 8084, which does not reach it. The zipkin compose file publishes `8084:8084`.

**Serves:**

| Method | Path |
|---|---|
| GET | `/login` (Basic auth) |
| POST | `/register`, `/customers`, `/addresses`, `/cards` |
| GET | `/customers`, `/customers/{id}`, `/customers/{id}/addresses`, `/customers/{id}/cards` |
| GET | `/cards`, `/cards/{id}`, `/addresses`, `/addresses/{id}` |
| DELETE | `/{entity}/{id}` |

Ops: `/health`, `/metrics`.

**Calls:** none. It emits HAL `_links` such as `http://user/customers/{id}`, which other services may follow. Infra: MongoDB at `MONGO_HOST` (`user-db` in the image); optional Zipkin.

---

## Open questions

1. carts: the Spring Data REST export of `ItemRepository` at `/items/**` — which methods and paths are actually exposed? The wiki only says it is exported.
2. orders: what hostname do other services use to reach it? Its own wiki gives none; front-end's wiki uses `http://orders`.
3. payment: which port does the container actually listen on? The binary default is 8080, compose maps `8082:80`, and the Dockerfile is not in the snapshot.
4. shipping: what hostname do other services use to reach it? Its own wiki gives none; orders's wiki uses `http://shipping[.domain]`.
5. queue-master: what hostname, if any, reaches its `/health` and `/prometheus` endpoints? Not stated.
6. catalogue: in deployment, which port is reachable? The image listens on 8080, but compose and the tests expect container port 80.
7. front-end: what hostname does it have in a real deployment? Only the dev/test container name and an `edge-router` in the e2e compose are documented, and the edge-router's routing is not described.
8. The orders order example uses items host `cart` (`http://cart/carts/{id}/items`), while front-end builds the URL from `http://carts/carts`. Which host is correct in deployment?
9. Queue `shipping-task`: queue-master is the only documented consumer. Does anything else consume it?

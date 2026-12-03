# Service map

Generated 2026-12-03 from `service-inventory/services.json`, `payloads/`, `seeds/` and the eight repo code graphs. Machine-readable version: `graph.json`. Scripts output: `_aliases.json`, `_candidates.json`.

Result: 36 HTTP calls and 1 queue link. 29 proven, 7 likely, 1 candidate. Every call in `_candidates.json` is an edge call; none was left unplaced.

## Services

| Service | Repo | Kind | Host | Language / framework | Serves | Infra |
|---|---|---|---|---|---|---|
| front-end/front-end | front-end | web-frontend | none (port 8079) | JavaScript / Express | 26 routes (browser gateway) | session-db (redis) |
| carts/carts | carts | http-api | carts | Java / Spring Boot | 8 | carts-db (mongodb), zipkin |
| catalogue/catalogue | catalogue | http-api | catalogue | Go / go-kit | 5 | catalogue-db (mysql), zipkin |
| orders/orders | orders | http-api | orders | Java / Spring Boot | POST /orders, plus Spring Data REST resources | orders-db (mongodb), zipkin |
| payment/payment | payment | http-api | payment | Go / gorilla-mux | POST /paymentAuth | zipkin |
| shipping/shipping | shipping | http-api | shipping | Java / Spring Boot | 3 | rabbitmq, zipkin |
| queue-master/queue-master | queue-master | worker | none | Java / Spring Boot | none (consumes shipping-task) | rabbitmq |
| user/user | user | http-api | user | Go / gorilla-mux + go-kit | 9, plus prefix routes | user-db (mongodb), zipkin |

## Graph

Solid = proven, dashed = likely, dotted = candidate (Mermaid has one dashed style, so the candidate edge is labelled). A pair drawn solid may also have likely calls; see the table below. The thick arrow is the queue.

```mermaid
graph LR
  FE[front-end]
  CA[carts]
  CT[catalogue]
  OR[orders]
  PA[payment]
  SH[shipping]
  QM[queue-master]
  US[user]

  FE --> CA
  FE --> OR
  FE --> US
  FE --> CT
  FE -.-> OR
  FE -.-> US
  FE -. candidate .-> CT
  OR -.-> US
  OR -.-> CA
  OR --> PA
  OR --> SH
  SH ==>|shipping-task| QM
```

Per caller and callee pair (the status of the pair is its strongest call):

| Pair | Calls | Status mix |
|---|---|---|
| front-end -> carts | 6 | 6 proven |
| front-end -> catalogue | 4 | 3 proven, 1 candidate |
| front-end -> orders | 3 | 2 proven, 1 likely |
| front-end -> user | 17 | 15 proven, 2 likely |
| orders -> user | 3 | 3 likely |
| orders -> carts | 1 | 1 likely |
| orders -> payment | 1 | 1 proven |
| orders -> shipping | 1 | 1 proven |
| shipping -> queue-master (queue) | 1 | 1 proven |

In the graph, `FE -.-> OR` is `GET /orders/*`, `FE -.-> US` the two runtime links, and the labelled edge to catalogue is the `/catalogue*` proxy.

## Sync calls

| Caller | Call | Callee endpoint | Status | Payload | Notes |
|---|---|---|---|---|---|
| front-end | GET /carts/{custId}/items | carts GET /carts/{customerId}/items | proven | not comparable | |
| front-end | DELETE /carts/{custId} | carts DELETE /carts/{customerId} | proven | not comparable | |
| front-end | DELETE /carts/{custId}/items/{id} | carts DELETE /carts/{customerId}/items/{itemId} | proven | not comparable | |
| front-end | POST /carts/{custId}/items | carts POST /carts/{customerId}/items | proven | confirms | |
| front-end | PATCH /carts/{custId}/items | carts PATCH /carts/{customerId}/items | proven | confirms | |
| front-end | GET /carts/{custId}/merge | carts GET /carts/{customerId}/merge | proven | not comparable | |
| front-end | GET /catalogue/{id} | catalogue GET /catalogue/{id} | proven | confirms | |
| front-end | GET /catalogue/images* | catalogue GET /catalogue/images/ | proven | not comparable | Script chose `/catalogue/{id}`; corrected in review |
| front-end | GET /catalogue* | catalogue GET /catalogue | candidate | not comparable | Pass-through proxy; endpoint depends on the browser request |
| front-end | GET /tags | catalogue GET /tags | proven | not comparable | |
| front-end | GET /orders/search/customerId | orders GET /orders/search/customerId | proven | not comparable | Spring Data REST search; route added with `kg route` |
| front-end | GET /orders/* | orders GET /orders/{id} | likely | not comparable | Pass-through proxy; route added with `kg route` |
| front-end | POST /orders | orders POST /orders | proven | confirms | |
| front-end | GET /customers | user GET /customers | proven | not comparable | PathPrefix route; added with `kg route` |
| front-end | GET /customers/{custId} | user GET /customers/{id} | proven | contradicts | Warning: links missing from the user's sample |
| front-end | GET /cards/{id} | user GET /cards/{id} | proven | not comparable | |
| front-end | GET /addresses | user GET /addresses | proven | not comparable | PathPrefix route; added with `kg route` |
| front-end | GET /cards | user GET /cards | proven | not comparable | PathPrefix route; added with `kg route` |
| front-end | POST /customers | user POST /customers | proven | not comparable | |
| front-end | POST /addresses | user POST /addresses | proven | confirms | |
| front-end | GET /customers/{custId}/cards | user GET /customers/{id}/cards | proven | confirms | Prefix route; added with `kg route` |
| front-end | GET /customers/{custId}/addresses | user GET /customers/{id}/addresses | proven | confirms | Prefix route; added with `kg route` |
| front-end | POST /cards | user POST /cards | proven | confirms | |
| front-end | DELETE /customers/{id} | user DELETE /{entity}/{id} | proven | not comparable | Generic path, confirmed in `decodeDeleteRequest` |
| front-end | DELETE /addresses/{id} | user DELETE /{entity}/{id} | proven | not comparable | same |
| front-end | DELETE /cards/{id} | user DELETE /{entity}/{id} | proven | not comparable | same |
| front-end | POST /register | user POST /register | proven | weak | Script said contradicts (0.06); body is forwarded unchanged |
| front-end | GET /login | user GET /login | proven | confirms | |
| front-end | GET runtime `_links.addresses.href` | user GET /customers/{id}/addresses | likely | not comparable | URL in customer document; warning |
| front-end | GET runtime `_links.cards.href` | user GET /customers/{id}/cards | likely | not comparable | URL in customer document; warning |
| orders | GET runtime `address` | user GET /addresses/{id} | likely | confirms | URL in the POST /orders body |
| orders | GET runtime `customer` | user GET /customers/{id} | likely | weak | URL in the POST /orders body; warning |
| orders | GET runtime `card` | user GET /cards/{id} | likely | confirms | URL in the POST /orders body |
| orders | GET runtime `items` | carts GET /carts/{customerId}/items | likely | confirms | `body_urls.items` of front-end's POST /orders |
| orders | POST /paymentAuth | payment POST /paymentAuth | proven | confirms | |
| orders | POST /shipping | shipping POST /shipping | proven | confirms | |

## Async calls

| Publisher | Consumer | Broker | Queue | Message | Status | Payload |
|---|---|---|---|---|---|---|
| shipping (ShippingController.java#L43) | queue-master (ShippingConsumerConfiguration.java#L37) | rabbitmq | shipping-task | Shipment | proven | confirms (1.0) |

No unmatched publishers.

## Flows

**Login.** front-end `GET /login` -> user `GET /login`.

**Register.** front-end `POST /register` -> user `POST /register`; then front-end -> carts `GET /carts/{customerId}/merge`.

**Add to cart / update cart.** front-end `POST /cart` -> catalogue `GET /catalogue/{id}` (price) -> carts `POST /carts/{customerId}/items`. `POST /cart/update` ends in carts `PATCH`.

**Checkout** (entry: front-end `POST /orders`):

1. front-end -> user `GET /customers/{id}`, then user `GET /customers/{id}/addresses` and `/cards` through the links in the customer document (likely).
2. front-end -> orders `POST /orders`, with the customer, address and card URLs on user and the items URL on carts.
3. orders -> user `GET /addresses/{id}`, `/customers/{id}`, `/cards/{id}` (likely) and orders -> carts `GET /carts/{customerId}/items` (likely).
4. orders -> payment `POST /paymentAuth`.
5. orders -> shipping `POST /shipping`.
6. Async: shipping publishes a `Shipment` to `shipping-task`; queue-master consumes it.

**Order history.** front-end `GET /orders` -> orders `GET /orders/search/customerId`.

## Open questions

1. **User `_links`.** The documented `GET /customers/{id}` response has `_links.self` only. front-end reads `_links.customer/addresses/cards.href` and orders expects `addresses` and `cards` on the Customer resource. If `users.Href` serializes as `{}` or the links are absent, the two front-end runtime calls and the orders customer call break. The edges stay with warnings.
2. **`GET /catalogue*`** stays a candidate. The code proxies whatever path the browser sends, so which of `/catalogue`, `/catalogue/size` or `/catalogue/{id}` is called is not fixed.
3. **`GET /orders/*`** is likely, not proven, for the same reason. The route `GET /orders/{id}` was not in the inventory; it comes from the Spring Data REST repository and was added with `kg route`.
4. **`POST /register`** payload check is weak: front-end forwards the body unchanged and reads only `id`.
5. **Queue link** rests on the queue name `shipping-task`. The inventory lists exchange `shipping-task-exchange` on the consumer and none on the publisher.
6. **Infrastructure** (carts-db, orders-db, user-db, catalogue-db, session-db, rabbitmq, zipkin) does not appear as an HTTP call in any repo's call list, so there are no `external:<name>` nodes.

## Changes made to repo graphs during review

- orders: `GET /orders/search/customerId`, `GET /orders/{id}` (Spring Data REST, `CustomerOrderRepository.java#L11-L13`).
- user: `GET /customers`, `GET /customers/{id}/addresses`, `GET /customers/{id}/cards`, `GET /cards`, `GET /addresses` (prefix routes, `api/transport.go#L50-L62`).

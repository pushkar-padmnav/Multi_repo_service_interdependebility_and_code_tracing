---
type: api-reference
title: REST API Endpoints
description: HTTP surface of the baskets service — basket get/delete/merge, basket item list/get/add/update/remove, the /health check, the Spring Data REST item export, status codes, and how the Swagger contract in api-spec relates to the implementation.
tags: [api, rest, http, baskets, items, swagger, dredd]
verified:
  - by: openwiki/0.9.0
    at: 2026-11-30T12:14:35.584Z
sources:
  - id: openwiki-source-f76141fdc4fe742f7d07df68
    resource: repo://api-spec/baskets.json
  - id: openwiki-source-3b8966d4cef96738b47d7809
    resource: repo://api-spec/hooks.js
  - id: openwiki-source-cbed65727c47a0ee2714e621
    resource: repo://src/main/java/works/acme/lamps/basket/basket/BasketResource.java
  - id: openwiki-source-172e6363b59e0bcb8afc89df
    resource: repo://src/main/java/works/acme/lamps/basket/controllers/BasketsController.java
  - id: openwiki-source-6e6d78d1076324046510b70a
    resource: repo://src/main/java/works/acme/lamps/basket/controllers/HealthCheckController.java
  - id: openwiki-source-ff02df0c046b5b8536989927
    resource: repo://src/main/java/works/acme/lamps/basket/controllers/ItemsController.java
  - id: openwiki-source-dde47e270297bdcc7444ea61
    resource: repo://src/main/java/works/acme/lamps/basket/item/FoundItem.java
  - id: openwiki-source-b32b44f735a2cbe506cc7899
    resource: repo://src/main/java/works/acme/lamps/basket/item/ItemResource.java
  - id: openwiki-source-97f4b0134fd06f8777f052c0
    resource: repo://src/main/java/works/acme/lamps/basket/repositories/BasketRepository.java
  - id: openwiki-source-e5b420c226d23cf5d5f66170
    resource: repo://src/main/java/works/acme/lamps/basket/repositories/ItemRepository.java
  - id: openwiki-source-ece093ad10b91f3da0b7e34f
    resource: repo://src/main/resources/application.properties
generated: { by: "claude-code", at: "2026-11-30T12:14:35.584Z" }
---

# REST API Endpoints

The baskets service exposes a small JSON-over-HTTP API, implemented by three
Spring MVC `@RestController` classes in
`src/main/java/works/acme/lamps/basket/controllers/` plus one Spring Data REST
repository export. The service listens on port `8081` by default and on port `80`
inside its Docker image (see [Configuration and Observability](../operations/configuration-and-observability.md)).

Every basket is keyed by an opaque `customerId` string. The same key space is
used for logged-in customers and anonymous session baskets — the merge endpoint
relies on this.

## Endpoint summary

| Method | Path | Handler | Success status | Body |
|---|---|---|---|---|
| GET | `/baskets/{customerId}` | `BasketsController.get` | 200 | `Basket` JSON |
| DELETE | `/baskets/{customerId}` | `BasketsController.delete` | 202 | none |
| GET | `/baskets/{customerId}/merge?sessionId=…` | `BasketsController.mergeBaskets` | 202 | none |
| GET | `/baskets/{customerId}/items` | `ItemsController.getItems` | 200 | `Item[]` |
| GET | `/baskets/{customerId}/items/{itemId}` | `ItemsController.get` | 200 | `Item` |
| POST | `/baskets/{customerId}/items` | `ItemsController.addToBasket` | 201 | `Item` |
| PATCH | `/baskets/{customerId}/items` | `ItemsController.updateItem` | 202 | none |
| DELETE | `/baskets/{customerId}/items/{itemId}` | `ItemsController.removeItem` | 202 | none |
| GET | `/health` | `HealthCheckController.getHealth` | 200 | `{"health":[…]}` |
| (various) | `/items/**` | Spring Data REST over `ItemRepository` | — | HAL |

`ItemsController` maps `{customerId:.*}` and `{itemId:.*}` with a regex so that
IDs containing dots are not truncated by Spring's suffix-pattern matching.

## Basket endpoints

### GET `/baskets/{customerId}`

Returns the basket for the customer (serialized as `{"customerId": "..."}`; see
the contract notes below). Lookups go through `BasketResource.value()`,
which **creates and persists an empty basket when none exists**. A GET on an
unknown customer is therefore never a 404 — it silently provisions a basket.
See [Resource and Contents Abstractions](../architecture/resource-abstraction.md).

### DELETE `/baskets/{customerId}`

Resolves the basket (creating it first if necessary, because `destroy()` calls
`value()`), then deletes it. Responds `202 Accepted`. Item documents referenced
by the basket are not deleted.

### GET `/baskets/{customerId}/merge?sessionId={sessionId}`

Used when an anonymous session logs in. The handler:

1. loads the session basket (`sessionId`),
2. adds each of its items to the customer basket one at a time via
   `BasketContentsResource.add`, saving after each addition,
3. deletes the session basket.

It is a `GET` with side effects, and it does not de-duplicate: an item present
in both baskets ends up listed twice in the customer basket (the merge appends,
it does not increment quantity as `POST /items` does). Responds `202`.

## Item endpoints

Items are separate Mongo documents referenced from the basket via `@DBRef`
(see [MongoDB Persistence and Entities](../architecture/persistence.md)). Item
identity inside a basket is the **catalogue `itemId`**, not the Mongo `id` —
`Item.equals` compares only `itemId`.

### GET `/baskets/{customerId}/items`

Returns `basket.contents()` for the (possibly newly created) basket.

### GET `/baskets/{customerId}/items/{itemId}`

Uses `FoundItem` to find the first basket item whose `itemId` matches. If absent,
`FoundItem.get()` throws `IllegalArgumentException("Cannot find item in basket")`.
No `@ExceptionHandler` maps this, so Spring Boot's default error handling
produces a server error response rather than a 404.

### POST `/baskets/{customerId}/items`

Body: `{"itemId": "...", "quantity": n, "unitPrice": x}`. Responds `201 Created`.

- **Item not in basket**: the posted item is saved to the item repository, then
  appended to the basket, and the request body is echoed back.
- **Item already in basket** (same `itemId`): the existing item is copied with
  `quantity + 1` and written through `updateItem`; the incremented item is
  returned. The posted `quantity` is ignored in this branch — each POST adds one.

### PATCH `/baskets/{customerId}/items`

Body: an `Item`. Finds the existing basket item by `itemId` and saves a copy of
it with the **new quantity only** (`ItemResource.merge` keeps the stored id,
itemId and unitPrice). Responds `202`. Throws the same "Cannot find item"
error when the item is not in the basket.

### DELETE `/baskets/{customerId}/items/{itemId}`

Removes the matching item from the basket's reference list, saves the basket,
then deletes the item document from the item repository. Responds `202`; a
missing item fails with the `FoundItem` error.

## Health check

`GET /health` returns two entries, `baskets` and `baskets-db`. The database
status is `OK` unless `mongoTemplate.executeCommand("{ buildInfo: 1 }")` throws,
in which case it becomes `err`. The HTTP status is always `200`; callers must
inspect the body. Spring Boot's actuator health endpoint is disabled
(`endpoints.health.enabled=false`) so this controller owns the path.

## Spring Data REST export

`ItemRepository` is annotated `@RepositoryRestResource` (exported), so Spring
Data REST publishes HAL CRUD endpoints for item documents under `/items`, and
the HAL browser dependency is on the classpath. `BasketRepository` is
explicitly `exported = false`, so baskets are only reachable through the
hand-written controllers. The `/items` export bypasses basket bookkeeping and
should be treated as an internal/debug surface.

## Swagger contract (`api-spec/`)

`api-spec/baskets.json` is a Swagger 2.0 document describing the basket and
item endpoints; it is the contract the container test validates with Dredd
(see [Testing Strategy](../testing/test-strategy.md)). Known gaps between spec
and implementation:

- The spec lists `PATCH /baskets/{customerId}/items` as returning `200`; the
  controller returns `202`. `api-spec/hooks.js` skips the PATCH transaction.
- The merge endpoint and `/health` are not in the spec.
- `Getcartresponse` only describes `customerId`. That matches what Jackson
  emits for `Basket`: `customerId` is the only public field, while `id` and
  `items` are private with no bean getters (`contents()` is not a getter), so
  clients must call `/baskets/{customerId}/items` to see contents.

`api-spec/mock.json` and `api-spec/routes.json` are json-server style fixtures
for a mock basket API and are not used by the Java service.

---
type: api-reference
title: REST API Endpoints
description: HTTP surface of the carts service — cart get/delete/merge, cart item CRUD, health and metrics endpoints — with status codes, failure behavior, and how they compare to the Swagger spec in api-spec/carts.json.
tags: [api, rest, http, controllers, swagger]
verified:
  - by: openwiki/0.9.0
    at: 2026-12-01T12:31:12.377Z
sources:
  - id: openwiki-source-71dce599f2c9f9f66bc7c581
    resource: repo://api-spec/carts.json
  - id: openwiki-source-3b8966d4cef96738b47d7809
    resource: repo://api-spec/hooks.js
  - id: openwiki-source-c8bf07cc9b8155ee63ceb9bb
    resource: repo://src/main/java/works/weave/socks/cart/cart/CartResource.java
  - id: openwiki-source-6a336faf22e80ed9c083317e
    resource: repo://src/main/java/works/weave/socks/cart/controllers/CartsController.java
  - id: openwiki-source-48aa89f24cb28339e83a9967
    resource: repo://src/main/java/works/weave/socks/cart/controllers/HealthCheckController.java
  - id: openwiki-source-7c5a19d2f77da6db94afed55
    resource: repo://src/main/java/works/weave/socks/cart/controllers/ItemsController.java
  - id: openwiki-source-a51d3c8f0c8de73b5eea640d
    resource: repo://src/main/java/works/weave/socks/cart/item/FoundItem.java
  - id: openwiki-source-77de11f530bdc1fe1dad9235
    resource: repo://src/main/java/works/weave/socks/cart/repositories/CartRepository.java
  - id: openwiki-source-94e83dff7d6512371839bf5a
    resource: repo://src/main/java/works/weave/socks/cart/repositories/ItemRepository.java
generated: { by: "claude-code", at: "2026-12-01T12:31:12.377Z" }
---

# REST API Endpoints

The carts service exposes a small JSON-over-HTTP API implemented by three Spring MVC
`@RestController`s plus a handful of framework-provided endpoints. Everything is keyed
by an opaque `customerId` string: the service never validates that the customer exists,
so a logged-in user id and an anonymous session id are treated identically.

The default port is `8081` (`server.port=${port:8081}`); the Docker images start the jar
with `--port=80`. See [Configuration and Observability](../operations/observability-and-configuration.md).

## Cart endpoints — `CartsController`

Mapped under `/carts` (`src/main/java/works/weave/socks/cart/controllers/CartsController.java`).

| Method & path | Status | Behavior |
|---|---|---|
| `GET /carts/{customerId}` | 200 | Returns the customer's `Cart` as JSON. If no cart exists, one is **created and persisted** first, so this never 404s. |
| `DELETE /carts/{customerId}` | 202 | Deletes the customer's cart. Because deletion first resolves the cart through the same lookup, deleting a non-existent cart briefly creates it and then deletes it. |
| `GET /carts/{customerId}/merge?sessionId=…` | 202 | Copies every item from the `sessionId` cart into the `customerId` cart, then deletes the session cart. Used when an anonymous shopper logs in. |

Note that merge is a `GET` with side effects; `sessionId` is a required query parameter.

`Cart` exposes only the public `customerId` field to Jackson: `id` and `items` are
private with no bean getters (`contents()` is not a getter name), so the cart body is
effectively `{"customerId": "…"}`, matching the Swagger `Getcartresponse` definition.
Clients read cart lines through `GET /carts/{customerId}/items`.

## Cart item endpoints — `ItemsController`

Mapped under `/carts/{customerId:.*}/items`
(`src/main/java/works/weave/socks/cart/controllers/ItemsController.java`). The `.*`
regex on both `customerId` and `itemId` lets ids contain dots without Spring treating
the suffix as a file extension.

| Method & path | Status | Behavior |
|---|---|---|
| `GET /carts/{customerId}/items` | 200 | List of `Item`s in the cart (auto-creating the cart if missing). |
| `GET /carts/{customerId}/items/{itemId}` | 200 | The cart line whose `itemId` matches. |
| `POST /carts/{customerId}/items` (JSON body) | 201 | Add-or-increment: if no line with the body's `itemId` exists, the item is saved to the item collection and appended to the cart, and the request body is echoed back. If a line already exists, its quantity is incremented by one (the posted quantity is ignored) and the updated item is returned. |
| `PATCH /carts/{customerId}/items` (JSON body) | 202 | Sets the quantity of the existing line with the body's `itemId` to the body's `quantity`. |
| `DELETE /carts/{customerId}/items/{itemId}` | 202 | Removes the line from the cart document and deletes the item document. |

Item JSON fields are `id`, `itemId`, `quantity` and `unitPrice` (see
[Cart and Item Resource Model](../domain/cart-and-item-resources.md)).

### Failure behavior

There are no `@ExceptionHandler`s or `@ControllerAdvice` in the service. Item lookups go
through `FoundItem.get()`, which throws `IllegalArgumentException("Cannot find item in
cart")` when no line matches. Consequently `GET`, `PATCH` and `DELETE` on an item that is
not in the cart surface as Spring Boot's default error response (HTTP 500), not 404.
`PATCH` and the increment path of `POST` both depend on this lookup.

A `POST` body missing `itemId` is rejected at save time by the Mongo validation listener
(`@NotNull` on `Item.itemId`), see [MongoDB Persistence](../architecture/persistence.md).

## Operational endpoints

| Path | Source | Notes |
|---|---|---|
| `GET /health` | `HealthCheckController` | Always HTTP 200. Body is `{"health":[{service:"carts",status:"OK",…},{service:"carts-db",status:"OK"|"err",…}]}`; the DB entry is `err` if a Mongo `buildInfo` command throws. Actuator's own health endpoint is disabled (`endpoints.health.enabled=false`). |
| `GET /metrics` | Prometheus `@EnablePrometheusEndpoint` | Actuator metrics are disabled and the Prometheus endpoint id is set to `metrics`. |
| `/items/**` | Spring Data REST | `ItemRepository` is annotated `@RepositoryRestResource` (exported), so the raw item collection is reachable through Spring Data REST (HAL browser is on the classpath). `CartRepository` is explicitly `exported = false`. |

## Relation to the Swagger spec

`api-spec/carts.json` (Swagger 2.0, host `carts`) is the contract that the Dredd
container test runs against (see [Testing Strategy](../testing/testing-strategy.md)). It
covers `GET`/`DELETE /carts/{customerId}`, `POST`/`PATCH /carts/{customerId}/items` and
`DELETE /carts/{customerId}/items/{itemId}`. Known divergences:

- The spec documents `PATCH` as returning 200, while the controller returns 202; the Dredd
  hooks skip the `PATCH` transaction.
- The merge endpoint, item `GET` endpoints, and `/health` are not in the spec.
- `api-spec/routes.json` maps `/carts/:cartsId/items/:id` to `/items/:id` for the mock
  server, and `api-spec/mock.json` holds mock data.

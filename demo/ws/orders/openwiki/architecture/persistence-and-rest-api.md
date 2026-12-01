---
type: architecture
title: Persistence and REST API
description: How orders are stored in MongoDB as denormalised CustomerOrder documents, which HTTP endpoints Spring Data REST and the custom controllers expose, and how the health check and OpenAPI spec relate.
tags: [persistence, mongodb, spring-data-rest, api, health]
verified:
  - by: openwiki/0.9.0
    at: 2026-12-01T12:29:11.012Z
sources:
  - id: openwiki-source-63522748de644fc6ec7151ac
    resource: repo://api-spec/orders.json
  - id: openwiki-source-b0b703eb27b313fa1dedc9ee
    resource: repo://src/main/java/works/weave/socks/orders/config/MongoConfiguration.java
  - id: openwiki-source-cada4b886729cf5b952169b9
    resource: repo://src/main/java/works/weave/socks/orders/controllers/HealthCheckController.java
  - id: openwiki-source-157513ca7f0425185599e48b
    resource: repo://src/main/java/works/weave/socks/orders/entities/CustomerOrder.java
  - id: openwiki-source-724e8b959a92484d26d8f01e
    resource: repo://src/main/java/works/weave/socks/orders/repositories/CustomerOrderRepository.java
  - id: openwiki-source-ece093ad10b91f3da0b7e34f
    resource: repo://src/main/resources/application.properties
generated: { by: "claude-code", at: "2026-12-01T12:29:11.012Z" }
---

# Persistence and REST API

## Storage: MongoDB

- Connection: `spring.data.mongodb.uri=mongodb://${db:orders-db}:27017/data` — the host defaults to `orders-db` and can be overridden with the `db` property; the database is always `data`.
- `MongoConfiguration` registers a `MongoClientOptions` bean (applied before `MongoAutoConfiguration`) with a **10 second server-selection timeout**, so requests fail rather than hang indefinitely when Mongo is unreachable.

### The `CustomerOrder` document

`CustomerOrder` is a `@Document` with a Mongo-generated `@Id` and these fields:

| Field | Source at creation time |
|---|---|
| `customerId` | ID parsed from the tail of the customer resource's self link |
| `customer`, `address`, `card` | Full objects fetched from the user service |
| `items` | Full item list fetched from the cart items URL |
| `shipment` | Response body from the shipping service |
| `date` | Creation timestamp |
| `total` | Computed amount (items + flat 4.99 shipping) |

None of these are `@DBRef`s: the order is a **denormalised snapshot**. Later changes to the customer, card, address or cart in other services do not affect stored orders. `@JsonIgnoreProperties(ignoreUnknown = true)` makes the entity tolerant of extra fields.

## Endpoints

| Method & path | Implemented by | Notes |
|---|---|---|
| `POST /orders` | `OrdersController.newOrder` | Custom orchestration; returns `201 Created`. See [Order Creation Flow](../workflows/order-creation.md). |
| `GET /orders`, `GET /orders/{id}` | Spring Data REST via `CustomerOrderRepository` | HAL output; item relation name is `order`. |
| `GET /orders/search/customerId?custId=…` | `CustomerOrderRepository.findByCustomerId` | Exported under the custom path `customerId` with query parameter `custId`. |
| `GET /health` | `HealthCheckController` | Custom health payload (Spring Boot's actuator health endpoint is disabled via `endpoints.health.enabled=false`). |
| `GET /metrics` | Prometheus servlet | See [Configuration and Observability](../operations/configuration-and-observability.md). |

Because `CustomerOrderRepository` is a full `MongoRepository` exported by Spring Data REST, the default write verbs (e.g. `PUT`/`PATCH`/`DELETE` on `/orders/{id}`) are also exposed by the framework; only `POST /orders` is overridden by the custom `@RepositoryRestController`. The `spring-data-rest-hal-browser` dependency adds the HAL browser UI.

### Health check semantics

`GET /health` always returns HTTP 200 with a body of the form `{"health": [{service: "orders", status: "OK", ...}, {service: "orders-db", status: "OK"|"err", ...}]}`. Database status is determined by running the Mongo `buildInfo` command; any exception flips only the `orders-db` entry to `err`. Callers must inspect the body — the HTTP status does not reflect database failure.

## OpenAPI contract

`api-spec/orders.json` is a Swagger 2.0 document describing `POST /orders` (201, `Order` schema) and `GET /orders` (200, `OrdersList`). It is the contract the Dredd container test validates against; `api-spec/hooks.js` seeds Mongo fixtures and injects a request body pointing at the mock users service. See [Test Strategy](../testing/test-strategy.md).

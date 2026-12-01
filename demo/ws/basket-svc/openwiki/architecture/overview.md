---
type: architecture
title: Service Architecture Overview
description: Layered structure of the baskets Spring Boot service — controllers, the lazy Resource/Contents domain layer, DAO interfaces, and Spring Data MongoDB repositories — with bean wiring and an end-to-end request trace.
tags: [architecture, spring-boot, layering, mongodb, request-flow]
verified:
  - by: openwiki/0.9.0
    at: 2026-11-30T12:14:35.584Z
sources:
  - id: openwiki-source-aa7cac7a119594c70e1fa638
    resource: repo://src/main/java/works/acme/lamps/basket/BasketApplication.java
  - id: openwiki-source-d894d6b53782a1495ef8906a
    resource: repo://src/main/java/works/acme/lamps/basket/configuration/BeanConfiguration.java
  - id: openwiki-source-b2202a6782809d5169891894
    resource: repo://src/main/java/works/acme/lamps/basket/configuration/MongoConfiguration.java
  - id: openwiki-source-5f538488ef6711cbadfded99
    resource: repo://src/main/java/works/acme/lamps/basket/configuration/ValidationConfiguration.java
  - id: openwiki-source-ff02df0c046b5b8536989927
    resource: repo://src/main/java/works/acme/lamps/basket/controllers/ItemsController.java
generated: { by: "claude-code", at: "2026-11-30T12:14:35.584Z" }
---

# Service Architecture Overview

`baskets` is a single-module Spring Boot 2.0 (Java 8) microservice that stores
shopping baskets for the "Lamps Shop" demo. It owns two MongoDB collections —
baskets and items — and exposes them over a REST API. Other services refer to
a basket only by a `customerId` string; there are no outbound calls to other
microservices.

## Entrypoint

`BasketApplication` is a plain `@SpringBootApplication` with
`@EnablePrometheusEndpoint`. Component scanning from
`works.acme.lamps.basket` picks up controllers, configuration classes and the
Spring Data repositories. Spring Data REST, Spring Data MongoDB, Sleuth/Zipkin
and the Prometheus simple client are pulled in by `pom.xml`.

## Layers

```
HTTP ──► controllers/                 BasketsController, ItemsController, HealthCheckController
           │  build per-request domain objects
           ▼
         basket/, item/, action/      BasketResource, BasketContentsResource, ItemResource,
           │  (lazy Supplier/Runnable)  FoundItem, FirstResultOrDefault
           ▼
         BasketDAO / ItemDAO          narrow persistence interfaces (+ in-memory Fakes)
           │  adapted in BeanConfiguration
           ▼
         repositories/                BasketRepository, ItemRepository (MongoRepository)
           ▼
         MongoDB  (spring.data.mongodb.uri → mongodb://<db>:27017/data)
```

- **Controllers** are thin. They inject only the DAO interfaces (and
  `ItemsController` also injects `BasketsController` to reuse its `get`), and
  instantiate a fresh `BasketResource`/`ItemResource` per call.
- **Domain layer** (`Resource`, `Contents`, `HasContents`) models each
  operation as a deferred `Supplier` or `Runnable`; nothing touches Mongo until
  the controller calls `.get()` or `.run()`. Detailed in
  [Resource and Contents Abstractions](resource-abstraction.md).
- **DAO interfaces** (`BasketDAO`, `ItemDAO`) define the minimum persistence
  operations the domain needs. Each interface carries a nested `Fake`
  in-memory implementation used by unit tests.
- **Repositories** are Spring Data `MongoRepository` interfaces. `BeanConfiguration`
  wraps them in anonymous DAO implementations, so domain code never depends on
  Spring Data directly. See [MongoDB Persistence and Entities](persistence.md).

## Cross-cutting configuration

| Class | Role |
|---|---|
| `BeanConfiguration` | Adapts repositories to `BasketDAO`/`ItemDAO` beans |
| `MongoConfiguration` | Supplies `MongoClientOptions` with a 10 s server-selection timeout, ordered before Mongo auto-config |
| `ValidationConfiguration` | Registers `ValidatingMongoEventListener` so JSR-303 annotations are checked on save |
| `WebMvcConfig` | Maps `HTTPMonitoringInterceptor` on `/**` for Prometheus latency metrics |

Observability and properties are covered in
[Configuration and Observability](../operations/configuration-and-observability.md).

## End-to-end flow: adding an item

`POST /baskets/c1/items` with `{"itemId":"sku-1","quantity":1,"unitPrice":9.5}`:

1. `ItemsController.addToBasket` builds a `FoundItem` whose item list supplier
   is `basketsController.get("c1").contents()`.
2. `FoundItem.hasItem()` evaluates that supplier: `BasketResource.value()`
   calls `BasketDAO.findByCustomerId("c1")` and, if empty, saves a new
   `Basket("c1")` and re-queries.
3. If no item with `itemId == "sku-1"` is present, `ItemResource.create()`
   saves the item document via `ItemDAO.save`, and
   `BasketContentsResource.add(...)` reloads the basket, appends the item
   reference and saves the basket.
4. If it is present, a copy with `quantity + 1` is passed to `updateItem`,
   which saves the existing item document with the new quantity.

Because every step re-reads state from the DAO, a single request issues several
Mongo round-trips, and there is no transaction or optimistic locking: concurrent
writes to the same basket are last-writer-wins.

## Related pages

- [REST API Endpoints](../api/rest-endpoints.md)
- [Resource and Contents Abstractions](resource-abstraction.md)
- [MongoDB Persistence and Entities](persistence.md)
- [Testing Strategy](../testing/test-strategy.md)

---
type: architecture
title: Service Architecture Overview
description: Layered design of the Sock Shop carts microservice — Spring MVC controllers, functional Resource/Contents abstractions, DAO interfaces with in-memory fakes, and Spring Data MongoDB repositories — plus how Spring Boot wires them together.
tags: [architecture, spring-boot, layering, dependency-injection]
verified:
  - by: openwiki/0.9.0
    at: 2026-12-01T12:31:12.377Z
sources:
  - id: openwiki-source-2355f81d7cf522f8dbdaabd4
    resource: repo://pom.xml
  - id: openwiki-source-56f617df26f26aafc335bde8
    resource: repo://src/main/java/works/weave/socks/cart/cart/CartContentsResource.java
  - id: openwiki-source-9629b159839026c2d0932c55
    resource: repo://src/main/java/works/weave/socks/cart/cart/CartDAO.java
  - id: openwiki-source-8b62e2cd2987cc75d715be29
    resource: repo://src/main/java/works/weave/socks/cart/CartApplication.java
  - id: openwiki-source-6cedc76df822c9e7805035f2
    resource: repo://src/main/java/works/weave/socks/cart/configuration/BeanConfiguration.java
  - id: openwiki-source-0195e21a5cfc132518651e44
    resource: repo://src/main/java/works/weave/socks/cart/configuration/WebMvcConfig.java
  - id: openwiki-source-7c5a19d2f77da6db94afed55
    resource: repo://src/main/java/works/weave/socks/cart/controllers/ItemsController.java
  - id: openwiki-source-59c450463f884a02e1b9f8d2
    resource: repo://src/main/java/works/weave/socks/cart/item/ItemDAO.java
  - id: openwiki-source-dffaf181ab7f5b6293cd6980
    resource: repo://src/test/java/works/weave/socks/cart/controllers/UnitItemsController.java
generated: { by: "claude-code", at: "2026-12-01T12:31:12.377Z" }
---

# Service Architecture Overview

`carts` is the shopping-cart microservice of Weaveworks' *Sock Shop* microservices demo
(the README marks the repository **DEPRECATED**). It is a single Spring Boot 2.0 / Java 8
application (`works.weave.socks.cart.CartApplication`) that stores carts and cart items
in MongoDB and serves them over a small REST API.

## Layers

```
HTTP ─▶ HTTPMonitoringInterceptor (Prometheus latency)            middleware/
     ─▶ CartsController / ItemsController / HealthCheckController   controllers/
          │  build per-request objects
          ▼
        CartResource, CartContentsResource, ItemResource, FoundItem  cart/, item/, action/
          │  depend only on
          ▼
        CartDAO / ItemDAO interfaces (+ in-memory Fake impls)       cart/CartDAO, item/ItemDAO
          │  production impls built in BeanConfiguration
          ▼
        CartRepository / ItemRepository (Spring Data MongoRepository) repositories/
          ▼
        MongoDB (database `data`, collections `cart` and `item`)
```

1. **Controllers** (`controllers/`) translate HTTP requests into operations. They hold no
   state beyond injected DAOs and create short-lived resource objects for each request.
   `ItemsController` reuses `CartsController.get` (injected as a bean) to load a cart's
   contents. Endpoint details live in [REST API Endpoints](../api/rest-endpoints.md).
2. **Resource abstractions** (`cart/`, `item/`, `action/`) encode the domain behavior in a
   functional style: operations return `Supplier`s or `Runnable`s that perform the work
   only when invoked (`resource.destroy().run()`, `resource.value().get()`). This is where
   lazy cart creation, add/delete, merge and quantity updates happen. See
   [Cart and Item Resource Model](../domain/cart-and-item-resources.md).
3. **DAO interfaces** (`CartDAO`, `ItemDAO`) are the persistence seam. Each interface
   carries a nested `Fake` backed by a `HashMap`, which unit tests inject instead of Mongo.
4. **Repositories** (`repositories/`) are Spring Data `MongoRepository` interfaces.
   `BeanConfiguration` adapts them to the DAO interfaces with anonymous classes, so nothing
   above the DAO layer depends on Spring Data. See [MongoDB Persistence](persistence.md).

## Wiring

- `CartApplication` is annotated `@SpringBootApplication` and `@EnablePrometheusEndpoint`;
  component scanning picks up the controllers and the `configuration` package.
- `BeanConfiguration` defines the production `CartDAO` and `ItemDAO` beans by delegating
  to `CartRepository` and `ItemRepository`.
- `MongoConfiguration` contributes `MongoClientOptions` (10 s server-selection timeout)
  before Mongo auto-configuration; `ValidationConfiguration` registers a
  `ValidatingMongoEventListener` so JSR-303 constraints run on save.
- `WebMvcConfig` maps `HTTPMonitoringInterceptor` on `/**` to record request latency.

Cross-cutting runtime concerns — properties, Prometheus, Zipkin tracing via Spring Cloud
Sleuth, and the health check — are covered in
[Configuration and Observability](../operations/observability-and-configuration.md).

## Key dependencies (`pom.xml`)

| Dependency | Role |
|---|---|
| `spring-boot-starter-parent` 2.0.4.RELEASE | Base Spring Boot platform, Java 1.8 |
| `spring-boot-starter-data-mongodb` | MongoDB repositories and `MongoTemplate` |
| `spring-boot-starter-data-rest`, `spring-data-rest-hal-browser` | Spring Data REST export of `ItemRepository` |
| `spring-cloud-starter-zipkin` 1.1.0.RELEASE | Sleuth/Zipkin tracing (disabled by default) |
| `io.prometheus:simpleclient_*` 0.0.21 | Prometheus metrics endpoint and histograms |
| test: `spring-boot-starter-test`, `de.flapdoodle.embed.mongo`, `openpojo` | Unit and integration testing |

## Design consequences

- **No transactions or concurrency control.** Each request reads a cart document,
  mutates it in memory, and saves it back; concurrent writers to the same cart can lose
  updates.
- **Cart identity is the `customerId` string.** Anonymous sessions and logged-in users
  share the same keyspace, which is what makes the merge endpoint work.
- **Extension seam:** new storage backends only need new `CartDAO`/`ItemDAO`
  implementations registered as beans; controllers and resources are unaffected.

Testing of each layer is described in [Testing Strategy](../testing/testing-strategy.md).

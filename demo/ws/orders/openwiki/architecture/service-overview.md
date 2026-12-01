---
type: architecture
title: Service architecture overview
description: Structure of the orders Spring Boot microservice — packages, HTTP surface (POST /orders, Spring Data REST order reads, /health, /metrics) and how the components wire together.
tags: [architecture, spring-boot, spring-data-rest, http-api]
verified:
  - by: openwiki/0.9.0
    at: 2026-11-30T12:14:35.144Z
sources:
  - id: openwiki-source-e241f9905e74de3a5f0bf991
    resource: repo://src/main/java/works/acme/lamps/orders/config/MongoConfiguration.java
  - id: openwiki-source-093090ca36042d89d5df3b7f
    resource: repo://src/main/java/works/acme/lamps/orders/config/PrometheusAutoConfiguration.java
  - id: openwiki-source-67e1f699fb19dab55680a916
    resource: repo://src/main/java/works/acme/lamps/orders/controllers/HealthCheckController.java
  - id: openwiki-source-e66442fbd0c66df848544303
    resource: repo://src/main/java/works/acme/lamps/orders/controllers/OrdersController.java
  - id: openwiki-source-a4284af592db1edb0689127b
    resource: repo://src/main/java/works/acme/lamps/orders/OrderApplication.java
  - id: openwiki-source-4d27061ead093502c5079aef
    resource: repo://src/main/java/works/acme/lamps/orders/repositories/CustomerOrderRepository.java
  - id: openwiki-source-6531c55fce1dc14d75276ed6
    resource: repo://src/main/java/works/acme/lamps/orders/services/AsyncGetService.java
  - id: openwiki-source-ece093ad10b91f3da0b7e34f
    resource: repo://src/main/resources/application.properties
generated: { by: "claude-code", at: "2026-11-30T12:14:35.144Z" }
---

# Service architecture overview

`orders` is a single Spring Boot 1.4 (Java 8) microservice in the "acme lamps" demo shop. It
accepts a new order as a set of links to resources owned by other services, resolves those
links, asks a billing service to authorise payment, asks a dispatch service to create a
shipment, and stores a denormalised snapshot of the result in MongoDB.

## Runtime entrypoint

`OrderApplication` is annotated `@SpringBootApplication` and `@EnableAsync`
(`src/main/java/works/acme/lamps/orders/OrderApplication.java`). `@EnableAsync` is load-bearing:
the `@Async` methods of `AsyncGetService` only run on a separate executor because of it, which
is what lets the order flow fan out downstream calls in parallel (see
[Order placement workflow](../workflows/order-placement.md)).

The build produces `target/orders.jar` (`<finalName>orders</finalName>` in `pom.xml`), which the
Docker image runs with `--port=80`.

## Package responsibilities

| Package | Responsibility |
| --- | --- |
| `controllers` | `OrdersController` (custom `POST /orders`) and `HealthCheckController` (`GET /health`). |
| `services` | `AsyncGetService` — asynchronous HTTP GET/POST helpers for downstream services. |
| `repositories` | `CustomerOrderRepository` — MongoDB repository exported over HTTP by Spring Data REST. |
| `entities` | Persisted `CustomerOrder` and the embedded snapshot types (`Customer`, `Address`, `Card`, `Item`, `Shipment`), plus `HealthCheck`. |
| `resources` / `values` | Request DTO `NewOrderResource` and billing request/response value objects. |
| `config` | Mongo client options, downstream URIs, `RestTemplate`/proxy setup, Prometheus and MVC interceptor wiring. |
| `middleware` | `HTTPMonitoringInterceptor`, which records request latency into Prometheus. |

## HTTP surface

The `/orders` path is shared between two mechanisms:

- **`POST /orders`** is handled by `OrdersController`, which is a `@RepositoryRestController`
  rather than a plain `@RestController`. That lets it override the POST handler of the
  repository-exported `/orders` collection while leaving the Spring Data REST read endpoints in
  place. It consumes `application/json` and returns `201 Created` with the saved order.
- **`GET /orders`, `GET /orders/{id}`** and **`GET /orders/search/customerId?custId=…`** come from
  Spring Data REST because `CustomerOrderRepository` is annotated
  `@RepositoryRestResource(path = "orders", itemResourceRel = "order")` and declares
  `findByCustomerId` with `@RestResource(path = "customerId")`. These are HAL responses.
  The `spring-data-rest-hal-browser` dependency also serves the HAL browser.
- **`GET /health`** (`HealthCheckController`) returns `{"health": [...]}` with an `orders` entry
  and an `orders-db` entry whose status is derived from a Mongo `buildInfo` command.
  Spring Boot's own actuator health endpoint is disabled (`endpoints.health.enabled=false`).
- **`GET /metrics`** is a Prometheus `MetricsServlet` registered by
  `PrometheusAutoConfiguration` (path configurable via `prometheus.metrics.path`); the actuator
  metrics endpoint is disabled so it does not collide.

The contract published for other teams is the Swagger 2.0 document `api-spec/orders.json`,
which describes `POST /orders` (201, `Order`) and `GET /orders` (200, `OrdersList`) and is
verified with Dredd (see [Testing strategy](../testing/test-strategy.md)).

## Component wiring

```
HTTP ─► HTTPMonitoringInterceptor (all paths, latency histogram)
     ├─► OrdersController ──► AsyncGetService ──► RestProxyTemplate.RestTemplate ──► users / carts / billing / dispatch
     │          │                                    (optional HTTP proxy)
     │          └─► CustomerOrderRepository ──► MongoDB (orders-db)
     ├─► Spring Data REST (GET /orders…) ──► CustomerOrderRepository
     └─► HealthCheckController ──► MongoTemplate.executeCommand(buildInfo)
```

- `OrdersConfiguration` registers an `OrdersConfigurationProperties` bean only when none exists
  (`@ConditionalOnMissingBean`); the properties object computes the billing and dispatch URIs.
- `RestProxyTemplate` is a `@Component` that also declares the shared `RestTemplate` bean and,
  at `@PostConstruct`, swaps in a proxying request factory when `proxy.host`/`proxy.port` are set.
- `WebMvcConfig` maps `HTTPMonitoringInterceptor` to `/**`.
- `MongoConfiguration` runs before `MongoAutoConfiguration` and supplies `MongoClientOptions`
  with a 10 s server-selection timeout.

Details live in:

- [Order placement workflow](../workflows/order-placement.md) — the POST flow.
- [Downstream service integration](../integrations/downstream-services.md) — HTTP clients and URIs.
- [Order data model and persistence](../concepts/order-data-model.md) — documents and repository.
- [Configuration, deployment and observability](../operations/configuration-and-observability.md).

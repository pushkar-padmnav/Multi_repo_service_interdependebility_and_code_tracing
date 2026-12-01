---
type: architecture
title: Architecture Overview
description: Component map of the Sock Shop orders microservice — a Spring Boot 1.4 app that orchestrates user, cart, payment and shipping services to create orders and stores them in MongoDB.
tags: [architecture, spring-boot, microservices, orders, mongodb]
verified:
  - by: openwiki/0.9.0
    at: 2026-12-01T12:29:11.012Z
sources:
  - id: openwiki-source-2355f81d7cf522f8dbdaabd4
    resource: repo://pom.xml
  - id: openwiki-source-e52c3897595af95702344b34
    resource: repo://src/main/java/works/weave/socks/orders/config/OrdersConfigurationProperties.java
  - id: openwiki-source-ef5f7f18041c50daa5a367bc
    resource: repo://src/main/java/works/weave/socks/orders/controllers/OrdersController.java
  - id: openwiki-source-0f61e425f37f4197add1c989
    resource: repo://src/main/java/works/weave/socks/orders/OrderApplication.java
  - id: openwiki-source-360afe9f50f425083e365e67
    resource: repo://src/main/java/works/weave/socks/orders/resources/NewOrderResource.java
  - id: openwiki-source-58ca32f0ec5ba2c9e8a573b8
    resource: repo://src/main/java/works/weave/socks/orders/resources/PaymentRequest.java
  - id: openwiki-source-604be08f67ac3de473c0575f
    resource: repo://src/main/java/works/weave/socks/orders/services/AsyncGetService.java
generated: { by: "claude-code", at: "2026-12-01T12:29:11.012Z" }
---

# Architecture Overview

`orders` is the (now deprecated) ordering service of the Weaveworks *microservices-demo* ("Sock Shop"). It is a single Spring Boot application (`works.weave.socks.orders`) built against `spring-boot-starter-parent` 1.4.4 and Java 1.8. It has no business logic of its own beyond **orchestration**: it fetches the customer, address, card and cart items from other services, asks the payment service to authorise the total, asks the shipping service to create a shipment, and persists the resulting `CustomerOrder` document in MongoDB.

## Components

| Layer | Class(es) | Responsibility |
|---|---|---|
| Entrypoint | `OrderApplication` | `@SpringBootApplication` with `@EnableAsync`, so `@Async` service methods run on a task executor and return `Future`s. |
| Write API | `controllers/OrdersController` | A `@RepositoryRestController` that overrides `POST /orders` to run the order-creation orchestration. |
| Read API | `repositories/CustomerOrderRepository` | A Spring Data REST `MongoRepository` exported at `/orders`, providing list/get and `search/customerId`. |
| Health | `controllers/HealthCheckController` | `GET /health` reporting app and Mongo status. |
| Outbound HTTP | `services/AsyncGetService`, `config/RestProxyTemplate` | Asynchronous GET/POST helpers over a shared `RestTemplate`, optionally routed through an HTTP proxy. |
| Downstream addressing | `config/OrdersConfigurationProperties` | Builds the payment (`http://payment[.domain]/paymentAuth`) and shipping (`http://shipping[.domain]/shipping`) URIs. |
| Data model | `entities/*`, `values/*`, `resources/NewOrderResource` | Mongo documents (`CustomerOrder`, `Item`, ...), payment request/response values, and the inbound order request body. |
| Cross-cutting | `config/MongoConfiguration`, `config/PrometheusAutoConfiguration`, `config/WebMvcConfig`, `middleware/HTTPMonitoringInterceptor` | Mongo client options, Prometheus metrics endpoint, per-request latency histogram. |

## Relationship to other services

```
            POST /orders {customer, address, card, items URLs}
client ───────────────────────────────► orders
                                          │  GET (HAL)  customer / address / card   ──► user service
                                          │  GET (JSON) items                       ──► cart service
                                          │  POST /paymentAuth                      ──► payment
                                          │  POST /shipping                         ──► shipping
                                          ▼
                                       MongoDB (orders-db)
```

The user and cart service locations are **not configured** in this service: the client supplies absolute URLs for the customer, address, card and items resources in the request body, and orders dereferences them as given. Only payment and shipping are addressed by convention, using fixed host names `payment` and `shipping` plus an optional `domain` suffix (see [Configuration and Observability](../operations/configuration-and-observability.md)).

## Async model

All four `AsyncGetService` methods are `@Async` and wrap their response in an `AsyncResult`, so the controller can fire the four lookup calls in parallel and then block on each `Future` with a configurable timeout (`http.timeout`, default 5 seconds). Every call goes through `restProxyTemplate.getRestTemplate()`. The constructor also builds a separate HAL-configured `halTemplate` (Jackson `Jackson2HalModule`, unknown properties ignored), but no method uses it; HAL parsing of user-service responses relies on the shared template and the `TypeReferences.ResourceType` passed by the caller.

## Notable quirks

- `PaymentRequest`/`PaymentResponse` exist twice, in `resources/` and `values/`; the controller imports the `values` versions.
- A `GET /orders` override with shipping links is commented out as a TODO; reads are served purely by Spring Data REST.
- The README marks the repository as **DEPRECATED**.

## Where to go next

- [Order Creation Flow](../workflows/order-creation.md) — step-by-step behaviour and error handling of `POST /orders`.
- [Persistence and REST API](persistence-and-rest-api.md) — document model and exported endpoints.
- [Configuration and Observability](../operations/configuration-and-observability.md) — properties, proxying, metrics and tracing.

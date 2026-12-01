---
type: quickstart
title: Quickstart
description: Orientation for the deprecated Sock Shop carts microservice — what it does, how to build, run, check and test it, and which wiki page to read for each kind of task.
tags: [quickstart, overview, onboarding]
verified:
  - by: openwiki/0.9.0
    at: 2026-12-01T12:31:12.377Z
sources:
  - id: openwiki-source-23775c3de52f3ab95a13cb8b
    resource: repo://README.md
  - id: openwiki-source-ece093ad10b91f3da0b7e34f
    resource: repo://src/main/resources/application.properties
generated: { by: "claude-code", at: "2026-12-01T12:31:12.377Z" }
---

# Quickstart

`carts` is the shopping-cart service from Weaveworks' Sock Shop microservices demo. It is
a Spring Boot 2.0 (Java 8) application that keeps one cart per `customerId` in MongoDB and
exposes it over REST. The repository README marks it **DEPRECATED**.

## Five-minute tour

- Entry point: `src/main/java/works/weave/socks/cart/CartApplication.java`.
- HTTP API: `controllers/CartsController`, `controllers/ItemsController`,
  `controllers/HealthCheckController`.
- Business logic: `cart/CartResource`, `cart/CartContentsResource`, `item/ItemResource`,
  `item/FoundItem`.
- Storage: `repositories/` (Spring Data MongoDB) behind `CartDAO`/`ItemDAO`, wired in
  `configuration/BeanConfiguration`.
- Config: `src/main/resources/application.properties`.
- Contract: `api-spec/carts.json` (Swagger 2.0) + `api-spec/hooks.js` (Dredd fixtures).

## Build, run, check

```bash
mvn -DskipTests package                          # build target/carts.jar
mvn spring-boot:run                              # needs MongoDB at carts-db:27017 (override with --db=<host>)
curl http://localhost:8081/health                # {"health":[carts, carts-db]}
curl http://localhost:8081/carts/someone         # auto-creates an empty cart
curl -X POST -H 'Content-Type: application/json' \
     -d '{"itemId":"sock-1","unitPrice":9.5}' http://localhost:8081/carts/someone/items
curl http://localhost:8081/carts/someone/items
GROUP=weaveworksdemos COMMIT=test ./scripts/build.sh   # Docker image weaveworksdemos/carts:test
```

The server listens on **8081** by default and on **80** inside Docker images.

## Testing

`mvn test` runs `Unit*` tests (in-memory fakes); `mvn integration-test` runs `IT*` tests on
embedded MongoDB; `./test/test.sh container.py` runs Dredd contract tests against a
container.

## Where to go next

| If you need to… | Read |
|---|---|
| Understand the layers and how Spring wires them | [Service Architecture Overview](architecture/overview.md) |
| Call or change an endpoint, status codes, error behavior | [REST API Endpoints](api/rest-endpoints.md) |
| Change cart/item behavior (add, increment, merge, delete) | [Cart and Item Resource Model](domain/cart-and-item-resources.md) |
| Work with MongoDB documents, DBRefs, validation | [MongoDB Persistence](architecture/persistence.md) |
| Change ports, Mongo host, metrics, tracing, health | [Configuration and Observability](operations/observability-and-configuration.md) |
| Build images, CI pipelines, release tagging | [Build, Packaging, and Release](operations/build-and-deploy.md) |
| Add or run tests, contract testing with Dredd | [Testing Strategy](testing/testing-strategy.md) |

## Gotchas

- Reading or deleting a missing cart **creates** it first.
- Items are identified by `itemId` only; re-posting an existing `itemId` increments
  quantity by 1.
- Unknown item ids on item `GET`/`PATCH`/`DELETE` produce a 500, not a 404.
- `/health` is always HTTP 200; check the `carts-db` status in the body.

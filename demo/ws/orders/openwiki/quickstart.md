---
type: quickstart
title: Quickstart
description: Orientation for the deprecated Sock Shop orders microservice — what it does, how to build, run and test it, and which wiki page answers which kind of question.
tags: [quickstart, orientation, orders, spring-boot]
verified:
  - by: openwiki/0.9.0
    at: 2026-12-01T12:29:11.012Z
sources:
  - id: openwiki-source-2355f81d7cf522f8dbdaabd4
    resource: repo://pom.xml
  - id: openwiki-source-23775c3de52f3ab95a13cb8b
    resource: repo://README.md
  - id: openwiki-source-ece093ad10b91f3da0b7e34f
    resource: repo://src/main/resources/application.properties
generated: { by: "claude-code", at: "2026-12-01T12:29:11.012Z" }
---

# Quickstart

**orders** is the ordering service of the Weaveworks *microservices-demo* (Sock Shop), marked **DEPRECATED** in its README. It is a Spring Boot 1.4 / Java 8 application that turns a request containing four resource URLs (customer, address, card, cart items) into a paid, shipped order stored in MongoDB.

## Common commands

| Task | Command |
|---|---|
| Build jar | `mvn -DskipTests package` |
| Run locally (port 8082, needs Mongo at `orders-db`) | `mvn spring-boot:run` (override Mongo host with `--db=localhost`) |
| Smoke test | `curl http://localhost:8082/orders` or `curl http://localhost:8082/health` |
| Build Docker image | `GROUP=weaveworksdemos COMMIT=test ./scripts/build.sh` |
| Unit tests | `mvn test` or `./test/test.sh unit.py` |
| Contract test | `./test/test.sh container.py` (needs the image and json-server mock) |

## Repository map

| Path | Contents |
|---|---|
| `src/main/java/works/weave/socks/orders/` | Application: `controllers/`, `services/`, `repositories/`, `entities/`, `config/`, `middleware/` |
| `src/main/resources/application.properties` | Runtime defaults |
| `src/test/java/` | OpenPojo unit test |
| `api-spec/` | Swagger contract and Dredd hooks |
| `test/` | Python Docker test harness and Flask mocks |
| `docker/`, `scripts/` | Image definitions, build/push scripts |
| `.travis.yml`, `.github/workflows/` | CI |

## Where to look

| I want to… | Read |
|---|---|
| Understand the components and service dependencies | [Architecture Overview](architecture/overview.md) |
| Change how an order is created, priced, paid or shipped | [Order Creation Flow](workflows/order-creation.md) |
| Query orders, change the stored model, or check health semantics | [Persistence and REST API](architecture/persistence-and-rest-api.md) |
| Configure hosts, timeouts, proxy, metrics or tracing | [Configuration and Observability](operations/configuration-and-observability.md) |
| Add or run tests, understand the mocks | [Test Strategy](testing/test-strategy.md) |
| Build images or change CI/release tagging | [Build and Release](operations/build-and-release.md) |

## Gotchas

- Docker images listen on port **80**; local runs default to **8082**.
- Payment and shipping are always addressed as hosts `payment` and `shipping` (plus optional `domain`); user and cart locations come from the request body.
- Adding an entity class breaks `UnitPojo` until its expected class count is updated.

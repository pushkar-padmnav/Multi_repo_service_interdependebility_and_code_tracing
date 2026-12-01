---
type: quickstart
title: Quickstart
description: Orientation for the baskets Spring Boot microservice — what it does, how to build, run and test it, and a task-routing map to the right wiki pages and source files.
tags: [quickstart, overview, onboarding, routing]
verified:
  - by: openwiki/0.9.0
    at: 2026-11-30T12:14:35.584Z
sources:
  - id: openwiki-source-2355f81d7cf522f8dbdaabd4
    resource: repo://pom.xml
  - id: openwiki-source-ff02df0c046b5b8536989927
    resource: repo://src/main/java/works/acme/lamps/basket/controllers/ItemsController.java
  - id: openwiki-source-ece093ad10b91f3da0b7e34f
    resource: repo://src/main/resources/application.properties
  - id: openwiki-source-54e0fa30ab96be67f5bfd2a7
    resource: repo://src/test/java/works/acme/lamps/basket/controllers/UnitItemsController.java
generated: { by: "claude-code", at: "2026-11-30T12:14:35.584Z" }
---

# Quickstart

`baskets` is the shopping-basket microservice of the "Lamps Shop" microservices
demo. It is a Spring Boot 2.0 / Java 8 application that stores one basket per
`customerId` (customer or anonymous session) and the item lines in it, in
MongoDB, and exposes them over a REST API on port 8081 (80 in Docker).

## Build, run, test

```bash
mvn test                          # unit tests (Unit*.java)
mvn verify                        # + integration tests against embedded Mongo (IT*.java)
mvn package -DskipTests           # target/baskets.jar
java -jar target/baskets.jar --db=localhost --port=8081   # needs MongoDB on <db>:27017
GROUP=acmedemo COMMIT=dev scripts/build.sh                 # Docker image acmedemo/baskets:dev
```

Key settings (`src/main/resources/application.properties`): `port`
(default 8081), `db` (Mongo host, default `baskets-db`), `zipkin_enabled`,
`zipkin_host`.

## Mental model in one paragraph

Controllers in `controllers/` build short-lived `BasketResource` /
`ItemResource` objects that return lazy `Supplier`/`Runnable` operations; those
talk to `BasketDAO` / `ItemDAO` interfaces, which `BeanConfiguration` adapts
onto Spring Data `MongoRepository` interfaces. Reading a basket that does not
exist creates it. Items inside a basket are identified by catalogue `itemId`
(that is what `Item.equals` compares); adding an existing `itemId` increments
its quantity by one.

## Where to go

| I want to… | Read | Start in source |
|---|---|---|
| Understand the layers and request flow | [Service Architecture Overview](architecture/overview.md) | `controllers/`, `configuration/BeanConfiguration.java` |
| Change or add an endpoint | [REST API Endpoints](api/rest-endpoints.md) | `controllers/BasketsController.java`, `controllers/ItemsController.java`, `api-spec/baskets.json` |
| Change basket/item behaviour (merge, create, lookup) | [Resource and Contents Abstractions](architecture/resource-abstraction.md) | `basket/`, `item/`, `action/` |
| Change stored fields or queries | [MongoDB Persistence and Entities](architecture/persistence.md) | `entities/`, `repositories/` |
| Configure, monitor, trace, health-check | [Configuration and Observability](operations/configuration-and-observability.md) | `application.properties`, `middleware/HTTPMonitoringInterceptor.java` |
| Build images or cut a release | [Build, Packaging and Release](operations/build-and-deploy.md) | `scripts/build.sh`, `scripts/push.sh`, `docker/baskets/Dockerfile` |
| Add or run tests | [Testing Strategy](testing/test-strategy.md) | `src/test/java`, `test/`, `api-spec/hooks.js` |

## Gotchas worth knowing up front

- Test classes must be named `Unit*` or `IT*` or Maven will not run them.
- If you change an endpoint, update `api-spec/baskets.json` too — the
  container test validates the image against it with Dredd.
- Missing items surface as an unhandled `IllegalArgumentException`, not a 404.
- `GET /health` always returns 200; check the `baskets-db` entry's `status`.
- The Python test helpers ignore Maven exit codes; read their output.

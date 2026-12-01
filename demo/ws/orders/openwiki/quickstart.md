---
type: quickstart
title: Quickstart
description: Orientation for the orders microservice — what it does, how to build, run and test it, and which wiki page to read for each kind of task.
tags: [quickstart, overview, onboarding]
verified:
  - by: openwiki/0.9.0
    at: 2026-11-30T12:14:35.144Z
sources:
  - id: openwiki-source-2355f81d7cf522f8dbdaabd4
    resource: repo://pom.xml
  - id: openwiki-source-0ec126bc4e93aa6e6c49d60d
    resource: repo://src/main/java/works/acme/lamps/orders/config/RestProxyTemplate.java
  - id: openwiki-source-ece093ad10b91f3da0b7e34f
    resource: repo://src/main/resources/application.properties
  - id: openwiki-source-fc9a7636d2bb0d1810b13cf4
    resource: repo://test/test.sh
generated: { by: "claude-code", at: "2026-11-30T12:14:35.144Z" }
---

# Quickstart

**orders** is a Spring Boot 1.4 / Java 8 microservice in the acme-lamps demo shop. A client
`POST`s links to a customer, address, card and basket items; the service fetches them, computes
a total (items + 4.99 shipping), gets payment authorised by **billing**, requests a shipment from
**dispatch**, and stores the order in **MongoDB**. Orders are read back through Spring Data REST
(`GET /orders`, `GET /orders/search/customerId?custId=…`).

## Build and run

```bash
mvn package                     # builds target/orders.jar (unit tests run)
java -jar target/orders.jar     # listens on 8082; expects Mongo at orders-db:27017
java -jar target/orders.jar --port=8082 --db=localhost --domain=svc.local --http.timeout=10
```

`billing` and `dispatch` must resolve as hostnames (optionally suffixed with `--domain`).
Container image: `GROUP=<org> COMMIT=<tag> scripts/build.sh`.

Example request (from the comment in `CustomerOrder.java`):

```bash
curl -XPOST -H 'Content-type: application/json' http://localhost:8082/orders -d '{
  "customer": "http://localhost:8080/customer/1", "address": "http://localhost:8080/address/1",
  "card": "http://localhost:8080/card/1", "items": "http://localhost:8081/baskets/1/items"}'
```

## Test

- `mvn test` — OpenPojo entity test (`Unit*` classes only).
- `test/test.sh unit.py` — same, inside Docker.
- `COMMIT=<tag> test/test.sh container.py` — Dredd contract test of the built image against
  `api-spec/orders.json` with Flask mocks.

## Where to go next

| If you need to… | Read |
| --- | --- |
| Understand packages, endpoints and bean wiring | [Service architecture overview](architecture/service-overview.md) |
| Change how an order is created, priced or validated, or debug a 406/500 from POST /orders | [Order placement workflow](workflows/order-placement.md) |
| Change calls to user/cart/billing/dispatch, proxies, or service hostnames | [Downstream service integration](integrations/downstream-services.md) |
| Change stored fields, entities, or the read/search endpoints | [Order data model and persistence](concepts/order-data-model.md) |
| Configure, deploy, monitor (health, Prometheus, Zipkin) | [Configuration, deployment and observability](operations/configuration-and-observability.md) |
| Add or run tests, update the API contract | [Testing strategy](testing/test-strategy.md) |

## Known sharp edges

- Card numbers and CCVs are persisted with each order and written to INFO logs.
- `/health` returns 200 even when the database is down; inspect the body.
- Billing and dispatch are not rolled back if a later step fails.
- `RestProxyTemplate` and `test/test.sh` contain `Lamp` where the JDK/Docker names use `Sock`
  (`InetLampetAddress`, `docker.lamp`); check these before relying on the proxy or test runner.

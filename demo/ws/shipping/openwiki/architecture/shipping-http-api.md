---
type: architecture
title: Shipping HTTP API and Entities
description: The REST surface of the shipping service (ShippingController), the Shipment and HealthCheck entities, how a POSTed shipment flows to RabbitMQ, and how the health endpoint reports broker status.
tags: [api, rest, controller, entities, health]
verified:
  - by: openwiki/0.9.0
    at: 2026-12-01T12:26:31.466Z
sources:
  - id: openwiki-source-836dee111fa6a654faa81094
    resource: repo://src/main/java/works/weave/socks/shipping/controllers/ShippingController.java
  - id: openwiki-source-3bcbed494238a1ad1b611d6e
    resource: repo://src/main/java/works/weave/socks/shipping/entities/HealthCheck.java
  - id: openwiki-source-2038ce7895015d5acb281d96
    resource: repo://src/main/java/works/weave/socks/shipping/entities/Shipment.java
  - id: openwiki-source-ece093ad10b91f3da0b7e34f
    resource: repo://src/main/resources/application.properties
  - id: openwiki-source-ff0684a134735b016dfa3223
    resource: repo://src/test/java/works/weave/socks/shipping/controllers/ITShippingController.java
  - id: openwiki-source-a4a8b1d561d1d1ce0377abda
    resource: repo://src/test/java/works/weave/socks/shipping/entities/UnitPojo.java
generated: { by: "claude-code", at: "2026-12-01T12:26:31.466Z" }
---

# Shipping HTTP API and Entities

The shipping service is a small Spring Boot application whose entire HTTP surface lives in a single class, `ShippingController` (`src/main/java/works/weave/socks/shipping/controllers/ShippingController.java`). It has no database: the only real side effect is publishing accepted shipments to a RabbitMQ queue (see [RabbitMQ Shipping Task Queue](../integrations/rabbitmq-shipping-queue.md)). The README marks the project as **deprecated**.

## Endpoints

| Method & path | Handler | Status | Behavior |
|---|---|---|---|
| `GET /shipping` | `getShipping()` | 200 | Returns the fixed placeholder string `"GET ALL Shipping Resource."`. |
| `GET /shipping/{id}` | `getShippingById(id)` | 200 | Returns `"GET Shipping Resource with id: " + id`. Nothing is looked up. |
| `POST /shipping` | `postShipping(Shipment)` | **201 Created** | Publishes the shipment to RabbitMQ and echoes it back as JSON. |
| `GET /health` | `getHealth()` | 200 | Returns `{"health": [HealthCheck, HealthCheck]}`. |

The two `GET /shipping*` endpoints are stubs: shipments are never stored, so there is no way to read back a posted shipment.

### POST /shipping flow

1. Spring deserializes the JSON body into a `Shipment`.
2. The controller calls `rabbitTemplate.convertAndSend("shipping-task", shipment)`, which uses the JSON message converter configured in `RabbitMqConfiguration`.
3. **Any** exception from the publish is caught and logged to stdout ("Unable to add to queue ... Accepting anyway. Don't do this for real!"); the request still succeeds.
4. The same `Shipment` object is returned with HTTP 201.

This means the endpoint is *fire-and-forget with silent loss*: a client receiving 201 has no guarantee that the shipment reached the broker. This is intentional for the demo and is covered by the `doNotCrashWhenNoQueue` integration test.

### GET /health semantics

`getHealth()` always builds two `HealthCheck` entries stamped with the same current time:

- `shipping-rabbitmq` — starts as `"OK"`; the controller runs a `ChannelCallback` via `rabbitTemplate.execute` that reads the broker's `version` server property. If that throws `AmqpException`, the status becomes `"err"`.
- `shipping` — always `"OK"` (the process answering is the check).

The endpoint returns HTTP 200 even when RabbitMQ is down; consumers must inspect the `status` fields. Spring Boot's own actuator health endpoint is disabled (`endpoints.health.enabled=false` in `application.properties`), so this controller method is the `/health` implementation.

## Entities

Both entities live in `works.weave.socks.shipping.entities` and are plain getter/setter POJOs serialized by Jackson.

### Shipment

Fields: `id`, `name`.

- The no-arg constructor (used by Jackson) delegates to `Shipment("")`, which delegates to `Shipment(UUID.randomUUID().toString(), name)`. A POST body without an `id` therefore gets a server-generated random UUID; a body that supplies `id` overrides it through the setter.
- **Identity is by `id` only**: `equals` and `hashCode` compare/hash only `id`, so two shipments with the same id and different names are equal.

### HealthCheck

Fields: `service`, `status`, `date`.

- Annotated `@JsonIgnoreProperties(ignoreUnknown = true)`.
- `date` defaults to "now" and is serialized with the pattern `yyyy-MM-dd'T'HH:mm:ss.SSSXXX` (ISO-8601 with millis and offset).

## Tests

- `ITShippingController` (integration test, run by Maven failsafe) boots the full Spring context with `RabbitTemplate` replaced by a `@MockBean`. It verifies the GET stubs return non-null, that POST calls `convertAndSend` exactly once and returns an equal shipment, that health returns exactly two entries, and that POST still returns the shipment when `convertAndSend` throws `AmqpException`.
- `UnitPojo` (unit test, run by surefire) uses OpenPojo to assert the entities package contains exactly **2** classes (adding an entity requires bumping `EXPECTED_CLASS_COUNT`), validates getter/setter structure and behavior, and checks the id-only `equals`/`hashCode` contract.

See [Build, Test, and Release Pipeline](../operations/build-test-release.md) for how these suites are split and executed, and [Observability and Runtime Configuration](../operations/observability-and-configuration.md) for the metrics recorded around every request.

---
type: api-reference
title: HTTP API and Shipment Model
description: REST endpoints exposed by DispatchController (/dispatch, /dispatch/{id}, /health), the Shipment and HealthCheck payloads, and how the service behaves when RabbitMQ is unavailable.
tags: [api, rest, shipment, health, controller]
verified:
  - by: openwiki/0.9.0
    at: 2026-11-30T12:14:35.306Z
sources:
  - id: openwiki-source-a97c7a9d18584edcd2488c4e
    resource: repo://src/main/java/works/acme/lamps/dispatch/controllers/DispatchController.java
  - id: openwiki-source-7607412cdff15592a7042939
    resource: repo://src/main/java/works/acme/lamps/dispatch/entities/HealthCheck.java
  - id: openwiki-source-1c7198741fea932102164fea
    resource: repo://src/main/java/works/acme/lamps/dispatch/entities/Shipment.java
  - id: openwiki-source-ece093ad10b91f3da0b7e34f
    resource: repo://src/main/resources/application.properties
  - id: openwiki-source-f4db8bd600e007d4459707e7
    resource: repo://src/test/java/works/acme/lamps/dispatch/controllers/ITDispatchController.java
  - id: openwiki-source-7e0f69a1e3108910dccc4536
    resource: repo://src/test/java/works/acme/lamps/dispatch/entities/UnitPojo.java
generated: { by: "claude-code", at: "2026-11-30T12:14:35.306Z" }
---

# HTTP API and Shipment Model

All business HTTP endpoints live in a single Spring `@RestController`,
`DispatchController` (`src/main/java/works/acme/lamps/dispatch/controllers/DispatchController.java`).
The service has no database; its only side effect is publishing shipments to
RabbitMQ (see [RabbitMQ Dispatch Queue Integration](../integrations/rabbitmq-messaging.md)).

## Endpoints

| Method | Path | Status | Response |
| --- | --- | --- | --- |
| `GET` | `/dispatch` | 200 | Plain string `GET ALL Dispatch Resource.` |
| `GET` | `/dispatch/{id}` | 200 | Plain string `GET Dispatch Resource with id: <id>` |
| `POST` | `/dispatch` | 201 | The submitted `Shipment`, echoed back as JSON |
| `GET` | `/health` | 200 | `{"health": [HealthCheck, HealthCheck]}` |

The two `GET /dispatch` endpoints are placeholders: they do not look anything up
and simply return fixed text (the second interpolates the path variable).

### `POST /dispatch` — enqueue a shipment

1. The JSON body is bound to a `Shipment`.
2. The controller calls `rabbitTemplate.convertAndSend("dispatch-task", shipment)`,
   serialising the shipment to JSON and publishing it with routing key
   `dispatch-task`.
3. The same `Shipment` instance is returned with HTTP `201 Created`.

**Failure semantics:** any exception thrown while publishing is caught and only
logged to stdout ("Unable to add to queue ... Accepting anyway"). The client
still receives `201` and the echoed shipment, so a successful response does
**not** guarantee the shipment reached the queue. The source explicitly marks
this as demo behaviour ("Don't do this for real!").

### `GET /health` — dependency health

Builds two `HealthCheck` entries, both timestamped with the current time:

- `dispatch-rabbitmq` — starts as `OK`; the controller runs a `ChannelCallback`
  that opens a channel and reads the broker's `version` server property. If that
  throws an `AmqpException`, the status is set to `err`.
- `dispatch` — always `OK`.

The endpoint always returns HTTP 200; callers must inspect the `status` fields to
detect a broker outage. Spring Boot Actuator's own health endpoint is disabled
(`endpoints.health.enabled=false` in `application.properties`) so this custom
handler owns `/health`.

## Payload models

### Shipment

`works.acme.lamps.dispatch.entities.Shipment` has two string fields, `id` and `name`.

- The no-arg constructor (used by Jackson when deserialising a request body)
  delegates to `Shipment("")`, which generates a random UUID `id`. A request that
  omits `id` therefore gets a server-generated UUID; a request that supplies one
  has it overwritten by the setter during binding.
- `equals`/`hashCode` are based on `id` only — two shipments with the same `id`
  but different `name` are equal.

Example request/response body:

```json
{ "id": "3f0c...", "name": "lamp-order-42" }
```

### HealthCheck

`works.acme.lamps.dispatch.entities.HealthCheck` has `service`, `status`, and
`date`. `date` is serialised with the pattern `yyyy-MM-dd'T'HH:mm:ss.SSSXXX`, and
the class ignores unknown JSON properties when deserialised.

## Cross-cutting behaviour

Every request passes through the `HTTPMonitoringInterceptor`, which records a
`request_duration_seconds` histogram sample per matched route; see
[Metrics and Tracing](../operations/observability.md).

## Tests

`ITDispatchController` exercises each handler directly with a mocked
`RabbitTemplate`, including `doNotCrashWhenNoQueue`, which makes the publish throw
and asserts the shipment is still returned. `UnitPojo` covers the entity
getters/setters and `Shipment` id-based equality. See
[Testing Strategy](../testing/test-strategy.md).

---
type: integration
title: RabbitMQ Shipping Task Queue
description: How the shipping service connects to RabbitMQ, which queue/exchange/binding it declares, how shipments are serialized and published to the shipping-task queue, and how broker outages are tolerated.
tags: [rabbitmq, amqp, messaging, integration, queue]
verified:
  - by: openwiki/0.9.0
    at: 2026-12-01T12:26:31.466Z
sources:
  - id: openwiki-source-cc613186cf1b3aff8f4bc588
    resource: repo://src/main/java/works/weave/socks/shipping/configuration/RabbitMqConfiguration.java
  - id: openwiki-source-836dee111fa6a654faa81094
    resource: repo://src/main/java/works/weave/socks/shipping/controllers/ShippingController.java
  - id: openwiki-source-ece093ad10b91f3da0b7e34f
    resource: repo://src/main/resources/application.properties
  - id: openwiki-source-ff0684a134735b016dfa3223
    resource: repo://src/test/java/works/weave/socks/shipping/controllers/ITShippingController.java
generated: { by: "claude-code", at: "2026-12-01T12:26:31.466Z" }
---

# RabbitMQ Shipping Task Queue

The shipping service is a **producer only**: it turns accepted `POST /shipping` requests into messages on a RabbitMQ queue named `shipping-task`. Nothing in this repository consumes the queue; a downstream worker (in the wider Sock Shop demo, the queue-master service) is expected to do so. All wiring lives in `RabbitMqConfiguration` (`src/main/java/works/weave/socks/shipping/configuration/RabbitMqConfiguration.java`), and the publish call is in `ShippingController.postShipping`.

## Connection

- `connectionFactory()` builds a Spring AMQP `CachingConnectionFactory` for the host in `spring.rabbitmq.host`, which `application.properties` sets to `rabbitmq` (the expected container/DNS name in the demo deployment).
- Connection and close timeouts are both **5000 ms**, so an unreachable broker fails a request in roughly five seconds rather than hanging.
- Credentials are hard-coded to `guest` / `guest`; they are not read from configuration. The default port is used.

Because this class defines its own `ConnectionFactory`, Spring Boot's RabbitMQ auto-configuration of host/credentials from `spring.rabbitmq.*` properties does not apply beyond the explicitly injected `host` value.

## Declared topology

| Bean | Declaration |
|---|---|
| `queue()` | Queue `shipping-task`, **non-durable** (`durable=false`) |
| `exchange()` | Topic exchange `shipping-task-exchange` |
| `binding()` | Binds `shipping-task` to `shipping-task-exchange` with routing key `shipping-task` |
| `amqpAdmin()` | A `RabbitAdmin`, which declares the queue/exchange/binding beans on the broker when a connection is opened |

The non-durable queue means queued shipments do not survive a broker restart.

## Message format and publishing

- `rabbitTemplate()` is a `RabbitTemplate` configured with a `Jackson2JsonMessageConverter`, so a `Shipment` is sent as a JSON body (`{"id": ..., "name": ...}`) with Spring AMQP type-id headers.
- `postShipping` calls `rabbitTemplate.convertAndSend("shipping-task", shipment)`. The single-string overload treats `"shipping-task"` as the **routing key on the template's default exchange**, so delivery reaches the queue directly through RabbitMQ's default (nameless) exchange. The topic exchange and binding are declared but are not on the publish path; publishing to `shipping-task-exchange` with key `shipping-task` would also reach the queue.

## Failure behavior

- **Publish failures are swallowed.** Any exception from `convertAndSend` is caught, a message is printed to stdout, and the HTTP request still returns 201 with the shipment. Shipments posted while the broker is down are lost. The integration test `doNotCrashWhenNoQueue` locks in this behavior.
- **Health reflects broker reachability.** `GET /health` executes a channel callback that reads the broker's `version` server property; an `AmqpException` marks the `shipping-rabbitmq` entry as `err` while the endpoint still returns 200. See [Shipping HTTP API and Entities](../architecture/shipping-http-api.md).
- The integration tests replace `RabbitTemplate` with a Mockito `@MockBean`, so no broker is needed to run them.

## Changing the integration

- To point at a different broker, override `spring.rabbitmq.host` (e.g. `--spring.rabbitmq.host=...` or the `SPRING_RABBITMQ_HOST` environment variable). Changing user, password, or port requires a code change in `connectionFactory()`.
- Renaming the queue requires changing both `RabbitMqConfiguration.queueName` and the literal routing key in `ShippingController`, since the controller does not reference the constant.

Related: [Observability and Runtime Configuration](../operations/observability-and-configuration.md).

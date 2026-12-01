---
type: integration
title: RabbitMQ Dispatch Queue Integration
description: AMQP topology, connection settings, JSON message format and publish path the dispatch service uses to hand shipments to RabbitMQ, plus the broker health probe and its resilience and security caveats.
tags: [rabbitmq, amqp, messaging, integration, queue]
verified:
  - by: openwiki/0.9.0
    at: 2026-11-30T12:14:35.306Z
sources:
  - id: openwiki-source-876bf7f74fd1e4de08c6c551
    resource: repo://src/main/java/works/acme/lamps/dispatch/configuration/RabbitMqConfiguration.java
  - id: openwiki-source-a97c7a9d18584edcd2488c4e
    resource: repo://src/main/java/works/acme/lamps/dispatch/controllers/DispatchController.java
  - id: openwiki-source-ece093ad10b91f3da0b7e34f
    resource: repo://src/main/resources/application.properties
generated: { by: "claude-code", at: "2026-11-30T12:14:35.306Z" }
---

# RabbitMQ Dispatch Queue Integration

RabbitMQ is the dispatch service's only downstream dependency. Every accepted
shipment is serialised to JSON and published so that a separate consumer (not in
this repository) can process it. All wiring is in
`RabbitMqConfiguration` (`src/main/java/works/acme/lamps/dispatch/configuration/RabbitMqConfiguration.java`).

## Connection

- `CachingConnectionFactory` pointed at `${spring.rabbitmq.host}` — `rabbitmq`
  by default in `application.properties`; the port is the client default.
- Connection timeout and close timeout are both 5000 ms.
- Username and password are hard-coded to `guest`/`guest`. Because the
  `ConnectionFactory` bean is user-defined, Spring Boot's
  `spring.rabbitmq.username/password` properties are not applied; changing
  credentials requires a code change. (RabbitMQ's `guest` user is by default
  limited to localhost connections, so the broker must be configured to allow it.)

## Topology declared at startup

A `RabbitAdmin` (`AmqpAdmin` bean) declares the `Queue`, `TopicExchange` and
`Binding` beans on the broker when a connection is established:

| Object | Name | Notes |
| --- | --- | --- |
| Queue | `dispatch-task` | `durable = false` — lost on broker restart |
| Topic exchange | `dispatch-task-exchange` | Spring defaults (durable, not auto-delete) |
| Binding | queue ← exchange, key `dispatch-task` | |

## Publishing path

`DispatchController.postDispatch` calls
`rabbitTemplate.convertAndSend("dispatch-task", shipment)`. The single-string
overload treats the argument as the **routing key on the template's default
exchange** (the AMQP nameless default exchange, since none is set on the
template). The default exchange routes directly to the queue whose name equals
the routing key, so messages land in `dispatch-task` **without passing through
`dispatch-task-exchange`**. The topic exchange and binding are declared but are
only used by any other publisher that targets them explicitly.

The `RabbitTemplate` uses a `Jackson2JsonMessageConverter`, so the message body
is the JSON form of `Shipment`:

```json
{"id":"<uuid>","name":"<name>"}
```

Jackson's converter also sets type-id headers (e.g. `__TypeId__`) naming the Java
class, which a Spring AMQP consumer can use to deserialise.

## Failure behaviour

- **Publish failure:** any exception from `convertAndSend` is caught in the
  controller and ignored (stdout message only). The HTTP client still gets 201;
  the shipment is silently dropped. There is no retry, outbox, or publisher
  confirm.
- **Health probe:** `GET /health` executes a `ChannelCallback` that reads the
  broker's `version` server property. An `AmqpException` marks the
  `dispatch-rabbitmq` entry as `err`; the HTTP status is still 200. See
  [HTTP API](../api/http-endpoints.md#get-health--dependency-health).

## Testing

`ITDispatchController` replaces `RabbitTemplate` with a `@MockBean`, so tests do
not need a broker; it verifies `convertAndSend` is called once and that a thrown
`AmqpException` does not break the request. See
[Testing Strategy](../testing/test-strategy.md).

## Extension notes

- To route through the topic exchange, use the three-argument
  `convertAndSend("dispatch-task-exchange", "dispatch-task", shipment)` or set the
  template's exchange.
- To make credentials configurable, read them from properties in
  `connectionFactory()` (or drop the custom bean and rely on Spring Boot's
  auto-configuration).
- Making the queue durable requires changing `new Queue(queueName, false)`;
  an existing non-durable queue on the broker must be deleted first, since
  RabbitMQ rejects redeclaration with different arguments.

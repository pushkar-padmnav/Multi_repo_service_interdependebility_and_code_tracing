---
type: architecture
title: Dispatch Queue Consumer
description: How fulfil-worker connects to RabbitMQ, declares the dispatch-task queue and exchange, converts JSON messages into Shipment objects, and hands them to DispatchTaskHandler.
tags: [rabbitmq, amqp, messaging, consumer, shipment, spring-amqp]
verified:
  - by: openwiki/0.9.0
    at: 2026-11-30T12:14:35.284Z
sources:
  - id: openwiki-source-1c7198741fea932102164fea
    resource: repo://src/main/java/works/acme/lamps/dispatch/entities/Shipment.java
  - id: openwiki-source-b2677b648735d3b52c275239
    resource: repo://src/main/java/works/acme/lamps/fulfilworker/configuration/DispatchConsumerConfiguration.java
  - id: openwiki-source-6a294757aa39abdddfd1becc
    resource: repo://src/main/java/works/acme/lamps/fulfilworker/configuration/RabbitMqConfiguration.java
  - id: openwiki-source-2832003446d400615b64838f
    resource: repo://src/main/java/works/acme/lamps/fulfilworker/DispatchTaskHandler.java
  - id: openwiki-source-ece093ad10b91f3da0b7e34f
    resource: repo://src/main/resources/application.properties
  - id: openwiki-source-7e0f69a1e3108910dccc4536
    resource: repo://src/test/java/works/acme/lamps/dispatch/entities/UnitPojo.java
generated: { by: "claude-code", at: "2026-11-30T12:14:35.284Z" }
---

# Dispatch Queue Consumer

fulfil-worker's core runtime job is to consume **dispatch tasks** from RabbitMQ. Each message is a JSON-encoded `Shipment`; the service deserializes it and passes it to `DispatchTaskHandler`. All wiring lives in two Spring `@Configuration` classes in `works.acme.lamps.fulfilworker.configuration`.

## Components

| Component | File | Role |
|---|---|---|
| `RabbitMqConfiguration` | `src/main/java/works/acme/lamps/fulfilworker/configuration/RabbitMqConfiguration.java` | Connection factory, `AmqpAdmin`, JSON converter, queue/exchange/binding declarations |
| `DispatchConsumerConfiguration` | `src/main/java/works/acme/lamps/fulfilworker/configuration/DispatchConsumerConfiguration.java` | Extends `RabbitMqConfiguration`; adds `RabbitTemplate`, a queue bean, the listener container and listener adapter |
| `DispatchTaskHandler` | `src/main/java/works/acme/lamps/fulfilworker/DispatchTaskHandler.java` | Message handler POJO (`handleMessage(Shipment)`) |
| `Shipment` | `src/main/java/works/acme/lamps/dispatch/entities/Shipment.java` | Message payload type (`id`, `name`) |

## Connection

`RabbitMqConfiguration.connectionFactory()` builds a `CachingConnectionFactory` against the host injected from `spring.rabbitmq.host` (set to `rabbitmq` in `application.properties`). It uses 5000 ms connection and close timeouts and **hardcoded `guest`/`guest` credentials** — Spring Boot's `spring.rabbitmq.username/password` properties are not consulted because the factory is built manually. Changing credentials therefore requires a code change. The port is the client library default.

An `AmqpAdmin` (`RabbitAdmin`) bean on the same factory auto-declares the queue, exchange and binding beans when the connection is first opened.

## Broker topology

- **Queue** `dispatch-task`, declared non-durable (`new Queue("dispatch-task", false)`). It is declared twice — by `RabbitMqConfiguration.queue()` and by `DispatchConsumerConfiguration.queueName()` — with identical settings, so the redundant declaration is harmless but worth knowing when changing durability (both must change together or RabbitMQ will reject a mismatched redeclaration).
- **Exchange** `dispatch-task-exchange`, a `TopicExchange`.
- **Binding** of the queue to the exchange with routing key `dispatch-task`.

Producers can therefore publish either directly to the `dispatch-task` queue via the default exchange, or to `dispatch-task-exchange` with routing key `dispatch-task`. Because the queue is non-durable, it and any unconsumed messages disappear when the broker restarts.

## Message conversion

`jsonMessageConverter()` is a `Jackson2JsonMessageConverter` whose class mapper (`DefaultClassMapper`) has `Shipment` as its **default type**. Messages without a `__TypeId__` header are therefore deserialized into `works.acme.lamps.dispatch.entities.Shipment`. The same converter is set on both the `RabbitTemplate` and the listener adapter.

`Shipment` is a plain POJO with `id` and `name`. Its no-arg constructor produces an empty name and a random UUID id, so Jackson fills fields from JSON through setters. Equality and hash code are based on `id` only — two shipments with the same id but different names are equal (asserted in `UnitPojo`).

## Consumption flow

```
RabbitMQ queue "dispatch-task"
  -> SimpleMessageListenerContainer (listenerContainer bean)
  -> MessageListenerAdapter(dispatchTaskHandler, jsonMessageConverter)
  -> Jackson2JsonMessageConverter -> Shipment
  -> DispatchTaskHandler.handleMessage(Shipment)
```

`listenerContainer()` subscribes to `dispatch-task` using the shared connection factory. `MessageListenerAdapter` invokes the delegate's default listener method, `handleMessage`, with the converted payload. Container settings (concurrency, prefetch, acknowledge mode) are left at Spring AMQP defaults, i.e. automatic acknowledgement after the listener returns, with messages re-queued if the listener throws.

## What the handler does today

`DispatchTaskHandler.handleMessage` only prints `Received shipment task: <name>` to stdout. The calls to `DockerSpawner.init()` and `spawn()` are commented out, so no worker container is launched even though `DockerSpawner` is autowired into the handler. See [Docker Worker Spawner](docker-worker-spawner.md) for the dormant spawning path. Because the handler never throws, every delivered message is acknowledged.

## RabbitTemplate

`DispatchConsumerConfiguration.rabbitTemplate()` defines a `RabbitTemplate` defaulting to queue `dispatch-task` with the JSON converter. The service does not publish messages itself; the template is used by the `/health` endpoint to probe the broker (see [Health Check and Prometheus Metrics](../operations/health-and-metrics.md)).

## Extension points

- Real fulfilment logic belongs in `DispatchTaskHandler.handleMessage` (or by re-enabling the spawner calls).
- To accept additional payload types, producers must send a `__TypeId__` header and the class mapper must be configured accordingly; otherwise everything is read as `Shipment`.
- Queue/exchange names are string constants duplicated in both configuration classes.

## Tests

`UnitPojo` validates the `Shipment` POJO contract. There is no test that exercises message consumption; `ITHealthCheckController` boots the full context, which starts the listener container. See [Test Strategy](../testing/test-strategy.md).

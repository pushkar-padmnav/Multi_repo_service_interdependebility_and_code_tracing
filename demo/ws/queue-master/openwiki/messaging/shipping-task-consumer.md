---
type: subsystem
title: Shipping task consumer
description: RabbitMQ wiring for the shipping-task queue — connection factory, queue/exchange/binding declarations, JSON-to-Shipment conversion, and the ShippingTaskHandler message sink.
tags: [rabbitmq, amqp, messaging, shipment, consumer]
verified:
  - by: openwiki/0.9.0
    at: 2026-12-01T12:29:48.485Z
sources:
  - id: openwiki-source-36dafa81cbef988e1b708c55
    resource: repo://src/main/java/works/weave/socks/queuemaster/configuration/RabbitMqConfiguration.java
  - id: openwiki-source-f0deb1c0054950dfb2a88aa7
    resource: repo://src/main/java/works/weave/socks/queuemaster/configuration/ShippingConsumerConfiguration.java
  - id: openwiki-source-0543f9d96696bc9cc682b545
    resource: repo://src/main/java/works/weave/socks/queuemaster/ShippingTaskHandler.java
  - id: openwiki-source-2038ce7895015d5acb281d96
    resource: repo://src/main/java/works/weave/socks/shipping/entities/Shipment.java
  - id: openwiki-source-a4a8b1d561d1d1ce0377abda
    resource: repo://src/test/java/works/weave/socks/shipping/entities/UnitPojo.java
generated: { by: "claude-code", at: "2026-12-01T12:29:48.485Z" }
---

# Shipping task consumer

The main job of queue-master is to consume `Shipment` messages from the RabbitMQ queue `shipping-task`. The wiring is split across two configuration classes. Both use Spring AMQP.

## Connection

`RabbitMqConfiguration.connectionFactory()` builds a `CachingConnectionFactory` for the host in `spring.rabbitmq.host` (default `rabbitmq` in `application.properties`). The factory has these settings:

- 5000 ms connection timeout and 5000 ms close timeout;
- username and password hard-coded to `guest` / `guest`.

The host is the only connection setting you can change through configuration. Spring Boot's own `spring.rabbitmq.username` and `spring.rabbitmq.password` properties have no effect, because this bean replaces the auto-configured factory.

## Topology

`RabbitMqConfiguration` declares these objects. The `RabbitAdmin` bean (`amqpAdmin`) declares them on the broker:

| Object | Definition |
|---|---|
| Queue | `shipping-task`, **non-durable** (`new Queue(queueName, false)`) |
| Exchange | `shipping-task-exchange`, a `TopicExchange` |
| Binding | queue → exchange, routing key `shipping-task` |

`ShippingConsumerConfiguration` extends `RabbitMqConfiguration`. It defines a second queue bean, `queueName()`, for the same non-durable `shipping-task` queue, so the declaration is redundant but harmless.

Because the queue is non-durable, a broker restart drops it and any undelivered tasks. Messages published directly to the default exchange with routing key `shipping-task` also reach the queue.

## Message conversion

- `jsonMessageConverter()` is a `Jackson2JsonMessageConverter` with a `DefaultClassMapper` whose default type is `works.weave.socks.shipping.entities.Shipment`. Messages without a type header are therefore read as `Shipment`.
- `Shipment` lives under the **shipping** service's package name (`works.weave.socks.shipping.entities`), not under `queuemaster`. That way the type id the publisher writes (the shipping service's own `Shipment` class) resolves to this class on the consumer side.
- `Shipment` has two fields, `id` and `name`, with getters and setters. The no-argument constructor creates a random UUID id and an empty name. `equals` and `hashCode` compare **only `id`**, so two shipments with the same id and different names are equal.

## Listener pipeline

`ShippingConsumerConfiguration` assembles the consumer:

1. `listenerContainer()`: a `SimpleMessageListenerContainer` on the shared connection factory that listens to the `shipping-task` queue.
2. `messageListenerAdapter()`: a `MessageListenerAdapter` that delegates to the `ShippingTaskHandler` bean and converts messages with the JSON converter. It uses the adapter's default listener method name, `handleMessage`.
3. `rabbitTemplate()`: a `RabbitTemplate` whose default queue is `shipping-task` and which uses the JSON converter. Nothing in the service publishes with it. `HealthCheckController` uses it to probe the broker (see [Health and metrics endpoints](../operations/health-and-metrics.md)).

The container's acknowledgement, concurrency and retry settings are Spring AMQP defaults, because none are customised. If the handler throws, Spring AMQP's default behaviour applies (rejection and requeue).

## Handler behaviour

`ShippingTaskHandler.handleMessage(Shipment)` prints `Received shipment task: <name>` to stdout. It has `DockerSpawner` injected, but the `docker.init()` and `docker.spawn()` calls are commented out, so no worker containers start. See [Docker worker spawner](../workers/docker-spawner.md) for what re-enabling them would do.

## Tests

`src/test/java/works/weave/socks/shipping/entities/UnitPojo.java` checks the payload contract:

- the `works.weave.socks.shipping.entities` package contains exactly one POJO;
- OpenPojo checks the getters and setters;
- `equals` and `hashCode` depend on `id` only, and `toString` is non-null.

No test drives the listener with a real or embedded broker.

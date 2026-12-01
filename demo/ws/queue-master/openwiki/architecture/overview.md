---
type: architecture overview
title: Architecture overview
description: How the deprecated queue-master Spring Boot service is assembled — a RabbitMQ consumer for shipping tasks plus a custom health endpoint and a Prometheus metrics endpoint.
tags: [architecture, spring-boot, rabbitmq, overview]
verified:
  - by: openwiki/0.9.0
    at: 2026-12-01T12:29:48.485Z
sources:
  - id: openwiki-source-2355f81d7cf522f8dbdaabd4
    resource: repo://pom.xml
  - id: openwiki-source-23775c3de52f3ab95a13cb8b
    resource: repo://README.md
  - id: openwiki-source-9ac3460acc79ac2edb7d4d39
    resource: repo://src/main/java/works/weave/socks/queuemaster/QueueMasterApplication.java
  - id: openwiki-source-0543f9d96696bc9cc682b545
    resource: repo://src/main/java/works/weave/socks/queuemaster/ShippingTaskHandler.java
  - id: openwiki-source-ece093ad10b91f3da0b7e34f
    resource: repo://src/main/resources/application.properties
generated: { by: "claude-code", at: "2026-12-01T12:29:48.485Z" }
---

# Architecture overview

`queue-master` is a small, **deprecated** Spring Boot 1.4 service from the Weaveworks "Sock Shop" microservices demo. Its job is to read shipping tasks from a RabbitMQ queue. The README says it was meant to start Docker containers that simulate shipping. In the current source that code is commented out, so the service only logs each task it receives (see [Shipping task consumer](../messaging/shipping-task-consumer.md) and [Docker worker spawner](../workers/docker-spawner.md)).

## Runtime entrypoint

`QueueMasterApplication` is a plain `@SpringBootApplication` with a `main` method, so component scanning starts at `works.weave.socks.queuemaster`. The Maven build (`pom.xml`) uses `spring-boot-starter-parent` 1.4.0.RELEASE with Java 1.8 and packages an executable jar named `queue-master.jar`.

Configuration lives in `src/main/resources/application.properties`:

| Property | Value | Effect |
|---|---|---|
| `server.port` | `${port:8080}` | HTTP port; the container images pass `--port=80`. |
| `spring.rabbitmq.host` | `rabbitmq` | Broker hostname injected into the custom connection factory. |
| `endpoints.health.enabled` | `false` | Turns off Spring Boot's actuator health endpoint so the custom `/health` controller handles that path. |

## Components

```
            RabbitMQ (host "rabbitmq", guest/guest)
                │  queue "shipping-task"  ◄── exchange "shipping-task-exchange" (topic, key "shipping-task")
                ▼
 SimpleMessageListenerContainer ─► MessageListenerAdapter ─► Jackson JSON ─► Shipment
                                                                     │
                                                                     ▼
                                                         ShippingTaskHandler.handleMessage
                                                         (logs name; DockerSpawner calls commented out)

 HTTP:  GET /health      ─► HealthCheckController (probes RabbitMQ through RabbitTemplate)
        GET /prometheus  ─► PrometheusMvcEndpoint ─► PrometheusEndpoint ─► CollectorRegistry
                                                    ▲
                     Spring Boot actuator metrics ──┘ via PrometheusMetricWriter
```

| Package | Responsibility |
|---|---|
| `configuration` | `RabbitMqConfiguration` (connection factory, JSON converter, queue/exchange/binding), `ShippingConsumerConfiguration` (listener container and template), and `PrometheusEndpointContextConfiguration` (metrics beans). |
| root (`queuemaster`) | `ShippingTaskHandler` (message sink) and `DockerSpawner` (worker containers, not currently called). |
| `controllers` | `HealthCheckController`, `PrometheusEndpoint`, `PrometheusMvcEndpoint`. |
| `entities` | `HealthCheck`, the JSON body type returned by `/health`. |
| `monitoring` | `PrometheusMetricWriter`, which connects actuator metrics to Prometheus collectors. |
| `works.weave.socks.shipping.entities` | `Shipment`, the message payload type. It uses the shipping service's package name so it matches the publisher's type. |

## Message flow

1. At startup, Spring declares the non-durable `shipping-task` queue, the `shipping-task-exchange` topic exchange, and a binding between them with routing key `shipping-task` (through `RabbitAdmin`).
2. The `SimpleMessageListenerContainer` listens on `shipping-task`. The adapter converts each message body to a `Shipment` with `Jackson2JsonMessageConverter`, using `Shipment` as the default type.
3. `ShippingTaskHandler.handleMessage(Shipment)` prints the shipment name to stdout. Nothing is persisted, and no reply or acknowledgement logic is customised.

The service has no database and keeps no state beyond the in-memory Prometheus registry.

## Operational surfaces

- `/health` returns two `HealthCheck` entries: one for the app and one for RabbitMQ connectivity. See [Health and metrics endpoints](../operations/health-and-metrics.md).
- `/prometheus` exposes actuator metrics in Prometheus text format.
- Build, tests and image publishing are described in [Build, test, and release](../operations/build-test-release.md).

## Caveats

- The README marks the service as deprecated and due for redesign: drop the container-spawning behaviour and report status back for queued objects.
- RabbitMQ credentials are hard-coded as `guest`/`guest`. Only the host can be configured.

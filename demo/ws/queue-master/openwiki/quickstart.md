---
type: quickstart
title: Quickstart
description: Entry point for the queue-master wiki — what the deprecated Sock Shop shipping-queue consumer does, how to build and run it, and which page answers which question.
tags: [quickstart, overview, navigation]
verified:
  - by: openwiki/0.9.0
    at: 2026-12-01T12:29:48.485Z
sources:
  - id: openwiki-source-23775c3de52f3ab95a13cb8b
    resource: repo://README.md
  - id: openwiki-source-f0deb1c0054950dfb2a88aa7
    resource: repo://src/main/java/works/weave/socks/queuemaster/configuration/ShippingConsumerConfiguration.java
generated: { by: "claude-code", at: "2026-12-01T12:29:48.485Z" }
---

# Quickstart

**queue-master** is a deprecated Java 8 / Spring Boot 1.4 microservice from the Weaveworks Sock Shop demo. It consumes `Shipment` JSON messages from the RabbitMQ queue `shipping-task`. Today it only logs each shipment name. The original version also started Docker "worker" containers, but that code is switched off.

It also serves `GET /health`, which reports app and RabbitMQ status, and a Prometheus metrics endpoint.

## Fast facts

- Entrypoint: `works.weave.socks.queuemaster.QueueMasterApplication`
- HTTP port: `${port:8080}` (images run with `--port=80`)
- Broker: host `rabbitmq`, user `guest`/`guest` (hard-coded), queue `shipping-task`, exchange `shipping-task-exchange`
- Persistence: none
- Image: `weaveworksdemos/queue-master`

## Build and test

```bash
GROUP=weaveworksdemos COMMIT=test ./scripts/build.sh   # mvn package in Docker + image build
./test/test.sh unit.py                                  # Unit* tests (surefire)
./test/test.sh component.py                             # IT* tests (failsafe)
```

Test classes must be named `Unit*` or `IT*`. Classes with any other name are not run.

## Where to look

| If you need to… | Read |
|---|---|
| Understand overall structure and configuration | [Architecture overview](architecture/overview.md) |
| Change queue/exchange names, message format, or handler logic | [Shipping task consumer](messaging/shipping-task-consumer.md) |
| Re-enable or remove worker container spawning | [Docker worker spawner](workers/docker-spawner.md) |
| Debug `/health` or add metrics | [Health and metrics endpoints](operations/health-and-metrics.md) |
| Work on the Maven build, tests, CI, or image publishing | [Build, test, and release](operations/build-test-release.md) |

## Key source locations

- `src/main/java/works/weave/socks/queuemaster/configuration/`: RabbitMQ and Prometheus wiring
- `src/main/java/works/weave/socks/queuemaster/ShippingTaskHandler.java`: message sink
- `src/main/java/works/weave/socks/shipping/entities/Shipment.java`: payload, kept in the shipping service's package name
- `src/main/resources/application.properties`: port, broker host, actuator health disabled

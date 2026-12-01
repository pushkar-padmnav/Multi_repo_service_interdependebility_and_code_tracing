---
type: quickstart
title: Fulfil Worker Quickstart
description: Orientation for fulfil-worker, a Spring Boot 1.4 service that consumes Shipment dispatch tasks from RabbitMQ, with entrypoints and a map of where to look for each kind of task.
tags: [quickstart, overview, spring-boot, rabbitmq, navigation]
verified:
  - by: openwiki/0.9.0
    at: 2026-11-30T12:14:35.284Z
sources:
  - id: openwiki-source-2355f81d7cf522f8dbdaabd4
    resource: repo://pom.xml
  - id: openwiki-source-f2d6da3e0d58f213fa5443e4
    resource: repo://src/main/java/works/acme/lamps/fulfilworker/FulfilWorkerApplication.java
  - id: openwiki-source-ece093ad10b91f3da0b7e34f
    resource: repo://src/main/resources/application.properties
generated: { by: "claude-code", at: "2026-11-30T12:14:35.284Z" }
---

# Fulfil Worker Quickstart

**fulfil-worker** is the queue-consuming service of the acme microservices demo ("Queue service for microservices-demo application" in `pom.xml`). It is a Spring Boot 1.4 / Java 8 application that:

1. Listens on the RabbitMQ queue `dispatch-task` for JSON `Shipment` messages (`id`, `name`).
2. Hands each to `DispatchTaskHandler`, which currently just logs the shipment name.
3. Contains a dormant `DockerSpawner` that could launch an `acmedemo/worker` container per task.
4. Exposes `/health` (app + RabbitMQ status) and a Prometheus `/prometheus` endpoint.

It has no database and publishes no messages.

## Entrypoints

| What | Where |
|---|---|
| Main class | `src/main/java/works/acme/lamps/fulfilworker/FulfilWorkerApplication.java` (`@SpringBootApplication`, component-scans `works.acme.lamps.fulfilworker`) |
| Message handler | `src/main/java/works/acme/lamps/fulfilworker/DispatchTaskHandler.java` |
| AMQP wiring | `src/main/java/works/acme/lamps/fulfilworker/configuration/` |
| HTTP endpoints | `src/main/java/works/acme/lamps/fulfilworker/controllers/` |
| Config | `src/main/resources/application.properties` (`server.port=${port:8080}`, `spring.rabbitmq.host=rabbitmq`) |
| Build/release | `scripts/build.sh`, `scripts/push.sh`, `docker/fulfil-worker/Dockerfile` |
| Tests | `src/test/java/`, CI harness in `test/` |

## Run it

```bash
mvn package                       # builds target/fulfil-worker.jar (runs Unit* tests)
java -jar target/fulfil-worker.jar --spring.rabbitmq.host=localhost
curl localhost:8080/health
```

RabbitMQ must accept `guest`/`guest` (hardcoded).

## Where to go for…

| Task | Page |
|---|---|
| Changing how messages are consumed, queue/exchange names, payload format | [Dispatch Queue Consumer](architecture/dispatch-queue-consumer.md) |
| Re-enabling or changing per-task worker containers | [Docker Worker Spawner](architecture/docker-worker-spawner.md) |
| Health probes, monitoring, Prometheus metrics | [Health Check and Prometheus Metrics](operations/health-and-metrics.md) |
| Building images, CI tagging/pushing, runtime properties | [Build, Packaging and Release](operations/build-and-release.md) |
| Writing or running tests, coverage | [Test Strategy](testing/test-strategy.md) |

## Gotchas

- Test classes must be named `Unit*` or `IT*` or they will not run.
- The `dispatch-task` queue is non-durable; messages are lost on broker restart.
- `/health` returns 200 even when RabbitMQ is down — check the `status` fields.
- `UnitPojo` fails if you add a class to `works.acme.lamps.dispatch.entities` without bumping its expected count.

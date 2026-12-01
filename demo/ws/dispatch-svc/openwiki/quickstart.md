---
type: quickstart
title: Quickstart
description: Orientation for the dispatch microservice — what it does, how to build, run and test it, and which wiki page to read for each kind of task.
tags: [quickstart, overview, onboarding]
verified:
  - by: openwiki/0.9.0
    at: 2026-11-30T12:14:35.306Z
sources:
  - id: openwiki-source-7ecf5c1a762585a1198c2d40
    resource: repo://docker/dispatch/Dockerfile
  - id: openwiki-source-2355f81d7cf522f8dbdaabd4
    resource: repo://pom.xml
  - id: openwiki-source-a97c7a9d18584edcd2488c4e
    resource: repo://src/main/java/works/acme/lamps/dispatch/controllers/DispatchController.java
  - id: openwiki-source-ece093ad10b91f3da0b7e34f
    resource: repo://src/main/resources/application.properties
generated: { by: "claude-code", at: "2026-11-30T12:14:35.306Z" }
---

# Quickstart

**dispatch** is a stateless Spring Boot 1.4 / Java 8 microservice from the Lamps
Shop demo. It accepts shipments on `POST /dispatch` and publishes them as JSON to
the RabbitMQ queue `dispatch-task`. It exposes `/health` and Prometheus
`/metrics`, and can report traces to Zipkin.

## Build and run

```bash
mvn package                      # target/dispatch.jar
java -jar target/dispatch.jar    # listens on 8080 (override with --port=N)
```

The app expects a RabbitMQ broker reachable at host `rabbitmq` (guest/guest).
Without one it still starts and accepts shipments, but drops them and reports
`dispatch-rabbitmq: err` on `/health`.

```bash
curl -X POST localhost:8080/dispatch -H 'Content-Type: application/json' -d '{"name":"lamp-1"}'
curl localhost:8080/health
curl localhost:8080/metrics
```

Container build: `GROUP=<ns> COMMIT=<tag> scripts/build.sh` (checkout dir must be
named `dispatch`). The image listens on port 80. `docker-compose-zipkin.yml` runs
it with Zipkin tracing enabled.

## Test

```bash
mvn test      # Unit* tests
mvn verify    # + IT* Spring Boot tests (RabbitTemplate mocked; no broker needed)
```

CI wraps these via `test/test.sh unit.py|component.py|coveralls.py`.

## Where to look

| Task | Page | Key source |
| --- | --- | --- |
| Understand overall structure / config properties | [Service Overview](architecture/service-overview.md) | `DispatchServiceApplication`, `application.properties` |
| Change or add endpoints, payload fields | [HTTP API and Shipment Model](api/http-endpoints.md) | `DispatchController`, `entities/` |
| Queue names, broker connection, message format | [RabbitMQ Integration](integrations/rabbitmq-messaging.md) | `RabbitMqConfiguration` |
| Metrics, latency histogram, tracing | [Metrics and Tracing](operations/observability.md) | `PrometheusAutoConfiguration`, `HTTPMonitoringInterceptor` |
| Docker image, CI tagging, compose | [Build, Container Image, and Release](operations/build-and-release.md) | `scripts/`, `docker/dispatch/Dockerfile` |
| Writing or running tests | [Testing Strategy](testing/test-strategy.md) | `src/test/`, `test/` |

## Gotchas

- `POST /dispatch` returns 201 even if the publish failed.
- Shipments are published to the default exchange (routing key `dispatch-task`),
  not to the declared `dispatch-task-exchange`.
- Test classes must be named `Unit*` or `IT*` to run; adding an entity class
  requires updating `UnitPojo.EXPECTED_CLASS_COUNT`.

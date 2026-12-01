---
type: architecture
title: Service Overview and Runtime Configuration
description: How the dispatch Spring Boot service is assembled — bootstrap, configuration classes, runtime properties, dependencies — and how HTTP, RabbitMQ, metrics and tracing fit together.
tags: [architecture, spring-boot, configuration, overview]
verified:
  - by: openwiki/0.9.0
    at: 2026-11-30T12:14:35.306Z
sources:
  - id: openwiki-source-2355f81d7cf522f8dbdaabd4
    resource: repo://pom.xml
  - id: openwiki-source-ee7264e8f01be718d398439e
    resource: repo://src/main/java/works/acme/lamps/dispatch/configuration/PrometheusAutoConfiguration.java
  - id: openwiki-source-876bf7f74fd1e4de08c6c551
    resource: repo://src/main/java/works/acme/lamps/dispatch/configuration/RabbitMqConfiguration.java
  - id: openwiki-source-35f1ded327f7dbc6baa6768f
    resource: repo://src/main/java/works/acme/lamps/dispatch/DispatchServiceApplication.java
  - id: openwiki-source-ece093ad10b91f3da0b7e34f
    resource: repo://src/main/resources/application.properties
  - id: openwiki-source-84c9fa38fd46be4a764f4300
    resource: repo://src/main/resources/log4j.properties
generated: { by: "claude-code", at: "2026-11-30T12:14:35.306Z" }
---

# Service Overview and Runtime Configuration

The dispatch service is a small Spring Boot 1.4 (Java 8) microservice of the
"Lamps Shop" demo. It accepts shipment requests over HTTP and forwards them as
JSON messages to a RabbitMQ queue for downstream processing. It keeps no state
of its own.

```
client ──HTTP──▶ DispatchController ──convertAndSend──▶ RabbitMQ "dispatch-task"
                     │
   HTTPMonitoringInterceptor ──▶ Prometheus histogram ──▶ GET /metrics
                     │
              Sleuth/Zipkin spans (optional) ──▶ zipkin:9411
```

## Bootstrap

`DispatchServiceApplication` is a plain `@SpringBootApplication` whose `main`
calls `SpringApplication.run`. Component scanning from the
`works.acme.lamps.dispatch` package picks up:

| Package | Component | Role |
| --- | --- | --- |
| `controllers` | `DispatchController` | REST API — see [HTTP API](../api/http-endpoints.md) |
| `configuration` | `RabbitMqConfiguration` | AMQP connection, template, queue/exchange — see [RabbitMQ](../integrations/rabbitmq-messaging.md) |
| `configuration` | `PrometheusAutoConfiguration` | `/metrics` servlet + collectors — see [Metrics and Tracing](../operations/observability.md) |
| `configuration` | `WebMvcConfig` | Registers `HTTPMonitoringInterceptor` for `/**` |
| `middleware` | `HTTPMonitoringInterceptor` | Request latency histogram |
| `entities` | `Shipment`, `HealthCheck` | JSON payload POJOs |

## Dependencies (pom.xml)

- `spring-boot-starter-data-rest` (+ HAL browser) — web stack; the interceptor
  also uses Spring Data REST mapping classes.
- `spring-boot-starter-amqp` — RabbitMQ client and `RabbitTemplate`.
- `spring-boot-starter-actuator` — public metrics consumed by the Prometheus collector.
- `spring-cloud-starter-zipkin` 1.1.0 — Sleuth tracing with a Zipkin reporter.
- `io.prometheus` simpleclient `spring_boot`, `hotspot`, `servlet` 0.0.21.
- Test: `spring-boot-starter-test`, `openpojo`.

## Runtime configuration

`src/main/resources/application.properties`:

| Property | Value | Effect |
| --- | --- | --- |
| `server.port` | `${port:8080}` | HTTP port; the container passes `--port=80` |
| `spring.rabbitmq.host` | `rabbitmq` | Broker hostname injected into `RabbitMqConfiguration` |
| `endpoints.health.enabled` | `false` | Frees `/health` for the custom controller |
| `endpoints.metrics.enabled` | `false` | Disables Actuator's `/metrics` so Prometheus' servlet owns it |
| `spring.zipkin.baseUrl` | `http://${zipkin_host:zipkin}:9411/` | Zipkin collector address |
| `spring.zipkin.enabled` | `${zipkin_enabled:false}` | Tracing export off unless enabled |
| `spring.sleuth.sampler.percentage` | `1.0` | Sample every request when tracing is on |
| `spring.application.name` | `dispatch` | Service label used in metrics |

Logging (`log4j.properties`) sends everything to a console appender at `WARN`,
with `org.springframework` at `INFO`. The controller itself writes progress and
failure messages with `System.out.println`.

Note that RabbitMQ credentials (`guest`/`guest`) and timeouts are hard-coded in
`RabbitMqConfiguration`, not configurable through properties.

## Design characteristics

- **Stateless / fire-and-forget:** no persistence; the queue is the only output.
- **Degrades open:** a broker outage does not fail requests (`POST /dispatch`
  still returns 201) and is visible only through `/health`'s `status` field.
- **Operational hooks:** Prometheus metrics are always on; tracing is opt-in via
  environment.

## Related

- Build and deployment: [Build, Container Image, and Release](../operations/build-and-release.md)
- Tests: [Testing Strategy](../testing/test-strategy.md)

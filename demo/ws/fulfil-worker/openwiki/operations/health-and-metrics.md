---
type: operations
title: Health Check and Prometheus Metrics
description: The custom /health endpoint that reports application and RabbitMQ status, and the Prometheus actuator endpoint that exports Spring Boot metrics in text format.
tags: [health, monitoring, prometheus, actuator, metrics, observability]
verified:
  - by: openwiki/0.9.0
    at: 2026-11-30T12:14:35.284Z
sources:
  - id: openwiki-source-26ccc741dec5e0a61614fbff
    resource: repo://src/main/java/works/acme/lamps/fulfilworker/configuration/PrometheusEndpointContextConfiguration.java
  - id: openwiki-source-b33b0b3fd4c65d6935452c04
    resource: repo://src/main/java/works/acme/lamps/fulfilworker/controllers/HealthCheckController.java
  - id: openwiki-source-b02a950c3da077fb1fe5d971
    resource: repo://src/main/java/works/acme/lamps/fulfilworker/controllers/PrometheusEndpoint.java
  - id: openwiki-source-441943325007e9c165f226d4
    resource: repo://src/main/java/works/acme/lamps/fulfilworker/controllers/PrometheusMvcEndpoint.java
  - id: openwiki-source-53d838e0bee413eee5852883
    resource: repo://src/main/java/works/acme/lamps/fulfilworker/monitoring/PrometheusMetricWriter.java
  - id: openwiki-source-ece093ad10b91f3da0b7e34f
    resource: repo://src/main/resources/application.properties
generated: { by: "claude-code", at: "2026-11-30T12:14:35.284Z" }
---

# Health Check and Prometheus Metrics

fulfil-worker exposes two operational HTTP surfaces on the application port (8080 locally, 80 in the images — see [Build, Packaging and Release](build-and-release.md)).

## `GET /health`

Implemented by `HealthCheckController` (`src/main/java/works/acme/lamps/fulfilworker/controllers/HealthCheckController.java`). Actuator's own health endpoint is disabled with `endpoints.health.enabled=false` so this controller owns the path.

The response always has HTTP status **200** and the shape:

```json
{
  "health": [
    {"service": "fulfil-worker",          "status": "OK",  "date": "2026-11-30T12:00:00.000+00:00"},
    {"service": "fulfil-worker-rabbitmq", "status": "OK|err", "date": "..."}
  ]
}
```

Mechanism:

- The application entry is unconditionally `OK`.
- The RabbitMQ entry starts as `OK`; the controller then runs a `ChannelCallback` through the autowired `RabbitTemplate` that reads the broker's `version` server property. Any `AmqpException` (e.g. broker unreachable — the connection factory has a 5 s connection timeout) flips the status to `err`.
- Both entries share one timestamp taken at request time, serialized by `HealthCheck`'s `@JsonFormat` pattern `yyyy-MM-dd'T'HH:mm:ss.SSSXXX`.

Because the HTTP status stays 200 even when RabbitMQ is down, orchestrators or probes that only check the status code will not detect broker failure; they must inspect the `status` fields. Only `AmqpException` is caught — a non-AMQP runtime error (e.g. a broker without a `version` property causing a `NullPointerException`) would surface as a 500.

## Prometheus endpoint

Wiring lives in `PrometheusEndpointContextConfiguration`, annotated `@ManagementContextConfiguration`. There is no `META-INF/spring.factories` in the repository, so the class is picked up by `@SpringBootApplication` component scanning (the annotation is meta-annotated with `@Configuration`) rather than through the management-context factory mechanism. It defines:

| Bean | Purpose |
|---|---|
| `CollectorRegistry` | A dedicated Prometheus registry (not the global `defaultRegistry`) |
| `PrometheusEndpoint` | Actuator `AbstractEndpoint<String>` with id `prometheus`, non-sensitive, enabled by default; `invoke()` renders the registry in Prometheus text format 0.0.4 |
| `PrometheusMvcEndpoint` | MVC adapter, conditional on the endpoint bean and on `endpoints.prometheus.enabled`; serves `GET` with content type `text/plain; version=0.0.4` and returns 404 `{"message": "This endpoint is disabled"}` if the delegate is disabled |
| `PrometheusMetricWriter` | `@ExportMetricWriter` bridging Spring Boot actuator metrics into the registry |

With Spring Boot 1.4 defaults the endpoint is served at `/prometheus`. It can be turned off with `endpoints.prometheus.enabled=false`.

### Metric bridge

`PrometheusMetricWriter` implements actuator's `MetricWriter`, so Spring Boot's metric exporters push into it:

- `increment(Delta)` → Prometheus `Counter.inc`
- `set(Metric)` → Prometheus `Gauge.set`
- `reset(name)` → clears the counter

Collectors are created lazily and cached in `ConcurrentHashMap`s keyed by a sanitized name: every character outside `[a-zA-Z0-9_]` becomes `_` (e.g. `counter.status.200.health` → `counter_status_200_health`). The help text equals the name. Exported metrics are therefore the standard actuator counters/gauges (HTTP status counters, response gauges, JVM memory, etc.); the service defines no custom business metrics, and message consumption is not instrumented.

If a name is first used as a counter and later as a gauge (or vice versa) after sanitization, registering the second collector with the same name in the same registry would fail — keep metric names distinct across types.

## Tests

`ITHealthCheckController` boots the full Spring context and asserts that `/health` returns two entries. It does not assert statuses, so it passes with or without a reachable broker as long as the context starts. See [Test Strategy](../testing/test-strategy.md).

Related: [Dispatch Queue Consumer](../architecture/dispatch-queue-consumer.md) for the connection factory and `RabbitTemplate` used by the probe.

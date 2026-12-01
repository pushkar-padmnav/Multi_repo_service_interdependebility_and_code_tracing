---
type: operations reference
title: Health and metrics endpoints
description: The custom GET /health endpoint that reports app and RabbitMQ status, and the Prometheus actuator endpoint that exposes Spring Boot metrics via a CollectorRegistry-backed MetricWriter.
tags: [health, monitoring, prometheus, actuator, operations]
verified:
  - by: openwiki/0.9.0
    at: 2026-12-01T12:29:48.485Z
sources:
  - id: openwiki-source-f202e0c2d0efb6d6eb0215d7
    resource: repo://src/main/java/works/weave/socks/queuemaster/configuration/PrometheusEndpointContextConfiguration.java
  - id: openwiki-source-1b866734e83553c9e66fc349
    resource: repo://src/main/java/works/weave/socks/queuemaster/controllers/HealthCheckController.java
  - id: openwiki-source-756158a313a63d007a345332
    resource: repo://src/main/java/works/weave/socks/queuemaster/controllers/PrometheusEndpoint.java
  - id: openwiki-source-ca8c2d260e2f6a59dfa06b53
    resource: repo://src/main/java/works/weave/socks/queuemaster/controllers/PrometheusMvcEndpoint.java
  - id: openwiki-source-a2cfbbd3789829218876fd56
    resource: repo://src/main/java/works/weave/socks/queuemaster/monitoring/PrometheusMetricWriter.java
  - id: openwiki-source-12589c50ffe7798c9f252fd0
    resource: repo://src/test/java/works/weave/socks/queuemaster/controllers/ITHealthCheckController.java
generated: { by: "claude-code", at: "2026-12-01T12:29:48.485Z" }
---

# Health and metrics endpoints

queue-master has two operational HTTP surfaces. Both are served on `server.port`: 8080 by default, 80 in the container images.

## `GET /health`

`HealthCheckController` is a plain `@RestController`. It does not use Spring Boot's actuator health. `application.properties` sets `endpoints.health.enabled=false`, so the actuator endpoint does not claim `/health`.

The response always has HTTP status **200**, with this body shape:

```json
{
  "health": [
    {"service": "queue-master",          "status": "OK",  "date": "2026-12-01T10:00:00.000+00:00"},
    {"service": "queue-master-rabbitmq", "status": "OK" | "err", "date": "..."}
  ]
}
```

How each entry is set:

- The `queue-master` entry is always `OK`.
- The `queue-master-rabbitmq` entry starts as `OK`. The controller then opens a channel through the autowired `RabbitTemplate` (defined in `ShippingConsumerConfiguration`) and reads the broker's `version` server property. If that throws an `AmqpException` (for example, broker unreachable), the status becomes `err`. Other exception types are not caught.
- Both entries share one timestamp. `HealthCheck.date` is serialized with the pattern `yyyy-MM-dd'T'HH:mm:ss.SSSXXX`.

Because the HTTP status is always 200, liveness checks that only look at the status code cannot detect a lost broker. Callers must inspect the `status` fields.

The integration test `ITHealthCheckController` starts the full Spring context and asserts that the `health` list has exactly two entries. It does not assert the status values, so it passes with or without a broker.

## Prometheus metrics

`PrometheusEndpointContextConfiguration` (annotated `@ManagementContextConfiguration`) wires Prometheus into the Spring Boot 1.4 actuator:

| Bean | Role |
|---|---|
| `collectorRegistry` | A dedicated `CollectorRegistry` instance, not the Prometheus default registry. |
| `prometheusMetricWriter` | `PrometheusMetricWriter`, marked `@ExportMetricWriter`, so Boot's metric exporters push actuator counters and gauges into the registry. |
| `prometheusEndpoint` | `PrometheusEndpoint` (actuator endpoint id `prometheus`, `sensitive=false`, `enabled=true`). Renders the registry in text format 0.0.4. |
| `prometheusMvcEndpoint` | `PrometheusMvcEndpoint`. Created only when the endpoint bean exists and `endpoints.prometheus.enabled` is not false. Exposes it over HTTP at the endpoint path (`/prometheus`). |

### Metric translation

`PrometheusMetricWriter` translates Spring Boot metrics as follows:

- `increment(Delta)` → a Prometheus `Counter`, incremented by the delta.
- `set(Metric)` → a Prometheus `Gauge`, set to the value.
- `reset(name)` → clears the counter.
- Metric names are sanitized by replacing every character outside `[a-zA-Z0-9_]` with `_`. For example, `counter.status.200.health` becomes `counter_status_200_health`. The help text is the sanitized name.
- Collectors are created lazily and cached in `ConcurrentHashMap`s by sanitized name, so each name is registered only once.

### Endpoint behaviour

- `PrometheusMvcEndpoint` answers `GET` with content type `text/plain; version=0.0.4`. Hypermedia links are disabled for it.
- If the delegate endpoint is disabled, the MVC endpoint returns **404** with `{"message": "This endpoint is disabled"}`.
- If writing the registry throws an `IOException`, `PrometheusEndpoint` prints the stack trace and returns whatever was written so far.

No application-specific metrics are recorded, for example message counts. Only Spring Boot actuator metrics are exported, such as request counters and gauges.

See also: [Architecture overview](../architecture/overview.md) and [Build, test, and release](build-test-release.md).

---
type: operations
title: Configuration and Observability
description: Runtime configuration of the carts service (port, MongoDB host, Zipkin settings) and its observability features — the custom /health endpoint, the Prometheus request-latency histogram and /metrics endpoint, and Sleuth/Zipkin tracing.
tags: [configuration, observability, prometheus, zipkin, health-check, metrics]
verified:
  - by: openwiki/0.9.0
    at: 2026-12-01T12:31:12.377Z
sources:
  - id: openwiki-source-ae4e589234101312279935be
    resource: repo://docker-compose-zipkin.yml
  - id: openwiki-source-48aa89f24cb28339e83a9967
    resource: repo://src/main/java/works/weave/socks/cart/controllers/HealthCheckController.java
  - id: openwiki-source-3cbc9cec652f7ed95786b94e
    resource: repo://src/main/java/works/weave/socks/cart/middleware/HTTPMonitoringInterceptor.java
  - id: openwiki-source-ece093ad10b91f3da0b7e34f
    resource: repo://src/main/resources/application.properties
generated: { by: "claude-code", at: "2026-12-01T12:31:12.377Z" }
---

# Configuration and Observability

## Runtime configuration

All settings are in `src/main/resources/application.properties`. Values in `${name:default}`
form can be overridden by a command-line argument (`--name=value`), a JVM system property,
or an environment variable (Spring's environment property source also matches the
upper-case form, e.g. `ZIPKIN_ENABLED`).

| Property | Value / default | Override |
|---|---|---|
| `server.port` | `8081` | `port` (Docker images pass `--port=80`) |
| `spring.data.mongodb.uri` | `mongodb://carts-db:27017/data` | `db` sets the host |
| `spring.zipkin.baseUrl` | `http://zipkin:9411/` | `zipkin_host` |
| `spring.zipkin.enabled` | `false` | `zipkin_enabled` |
| `spring.sleuth.sampler.percentage` | `1.0` (sample every request) | — |
| `spring.application.name` | `carts` | used as the metrics `service` label |
| `endpoints.health.enabled` | `false` | Actuator health disabled in favor of the custom controller |
| `endpoints.metrics.enabled` | `false` | Actuator metrics disabled |
| `endpoints.prometheus.id` | `metrics` | Prometheus endpoint served at `/metrics` |

MongoDB client tuning (10 s server-selection timeout) is code-configured; see
[MongoDB Persistence](../architecture/persistence.md).

## Health check

`HealthCheckController` serves `GET /health` and always responds HTTP 200 with:

```json
{"health": [
  {"service": "carts",    "status": "OK",  "date": "…"},
  {"service": "carts-db", "status": "OK" | "err", "date": "…"}
]}
```

The `carts-db` status becomes `err` when `mongoTemplate.executeCommand("{ buildInfo: 1 }")`
throws. Because the HTTP status is always 200, orchestrators that only check status codes
will not detect a database outage; consumers must inspect the body. Dates are formatted
`yyyy-MM-dd'T'HH:mm:ss.SSSXXX`.

## Prometheus metrics

`@EnablePrometheusEndpoint` on `CartApplication` exposes the Prometheus registry; with
`endpoints.prometheus.id=metrics` it is scraped at `/metrics`. The `simpleclient_hotspot`
dependency is present for JVM metrics.

`HTTPMonitoringInterceptor` (registered on `/**` by `WebMvcConfig`) records a histogram:

- name `http_request_duration_seconds`, labels `service`, `method`, `path`, `status_code`;
- `preHandle` stores `System.nanoTime()` on the request; `postHandle` computes elapsed
  seconds and observes the histogram;
- `path` is the **matched URL pattern** (e.g. `/carts/{customerId}`), not the raw URL,
  keeping label cardinality bounded. Patterns are collected lazily on first use from
  `RequestMappingHandlerMapping` plus a `RepositoryRestHandlerMapping` built for the Spring
  Data REST resources;
- requests that match no known pattern, and `/error`, are not recorded;
- `service` comes from `spring.application.name` (the code's fallback default is
  `orders`, a copy-paste remnant, but `carts` is set in properties).

Because recording happens in `postHandle`, requests whose handler throws an exception are
not observed.

## Distributed tracing

`spring-cloud-starter-zipkin` adds Spring Cloud Sleuth. Tracing is off by default
(`spring.zipkin.enabled=false`); when enabled, spans are sent to
`http://${zipkin_host}:9411/` with a 100 % sampling rate. `docker-compose-zipkin.yml` runs the
service with a Zipkin server and `ZIPKIN_ENABLED=true` (see
[Build, Packaging, and Release](build-and-deploy.md)).

Related: [REST API Endpoints](../api/rest-endpoints.md).

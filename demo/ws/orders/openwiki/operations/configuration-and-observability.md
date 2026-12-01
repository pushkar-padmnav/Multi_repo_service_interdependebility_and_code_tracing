---
type: operations
title: Configuration, deployment and observability
description: Runtime properties of the orders service, the /health and Prometheus /metrics endpoints, the request-latency histogram, Zipkin tracing, and how the Docker image is built and pushed.
tags: [operations, configuration, prometheus, zipkin, docker, health-check]
verified:
  - by: openwiki/0.9.0
    at: 2026-11-30T12:14:35.144Z
sources:
  - id: openwiki-source-ae4e589234101312279935be
    resource: repo://docker-compose-zipkin.yml
  - id: openwiki-source-98815858621324a9ccba465d
    resource: repo://docker/orders/Dockerfile
  - id: openwiki-source-c6de6b83c3a4b484051ea168
    resource: repo://scripts/build.sh
  - id: openwiki-source-6a88e1c03e1a7433cfd9418b
    resource: repo://scripts/push.sh
  - id: openwiki-source-6e835d11df638b7416bdeda2
    resource: repo://src/main/java/works/acme/lamps/orders/config/WebMvcConfig.java
  - id: openwiki-source-67e1f699fb19dab55680a916
    resource: repo://src/main/java/works/acme/lamps/orders/controllers/HealthCheckController.java
  - id: openwiki-source-b495b0e81f5f6f412dba1b8b
    resource: repo://src/main/java/works/acme/lamps/orders/middleware/HTTPMonitoringInterceptor.java
  - id: openwiki-source-ece093ad10b91f3da0b7e34f
    resource: repo://src/main/resources/application.properties
generated: { by: "claude-code", at: "2026-11-30T12:14:35.144Z" }
---

# Configuration, deployment and observability

## Runtime properties

All properties can be passed as Spring Boot command-line arguments (`--name=value`) or
environment/system properties.

| Property | Default | Effect |
| --- | --- | --- |
| `port` | `8082` | `server.port`. The Docker entrypoint passes `--port=80`. |
| `db` | `orders-db` | Mongo host in `mongodb://${db}:27017/data`. |
| `zipkin_enabled` | `false` | Enables Spring Cloud Sleuth's Zipkin reporter. |
| `zipkin_host` | `zipkin` | Zipkin base URL `http://${zipkin_host}:9411/`. |
| `http.timeout` | `5` | Seconds to wait on each downstream `Future.get` in the order flow. |
| `proxy.host`, `proxy.port` | empty | Optional HTTP proxy for outbound calls (both required). |
| `domain` | empty | DNS suffix appended to `billing` and `dispatch` hostnames. |
| `prometheus.metrics.path` | `/metrics` | Where the Prometheus servlet is mounted. |
| `spring.application.name` | `orders` | Used as the `service` label on metrics and as the Sleuth service name. |

Sleuth sampling is set to `1.0` (every request is sampled when Zipkin is enabled).
The actuator `health` and `metrics` endpoints are disabled so the custom endpoints below own
those paths.

See [Downstream service integration](../integrations/downstream-services.md) for how `domain`,
`proxy.*` and `http.timeout` influence outbound calls.

## Health endpoint

`GET /health` (`HealthCheckController`) always returns HTTP 200 with:

```json
{"health": [
  {"service": "orders",    "status": "OK",  "date": "..."},
  {"service": "orders-db", "status": "OK" | "err", "date": "..."}
]}
```

The database entry is set to `err` if `mongoTemplate.executeCommand("{ buildInfo: 1 }")`
throws. Because the HTTP status stays 200, orchestrators that only check status codes will not
see a database outage; consumers must inspect the body. With the 10 s Mongo server-selection
timeout, an unreachable database can make this call slow.

## Prometheus metrics

- `PrometheusAutoConfiguration` (active when the Prometheus Spring Boot client is on the
  classpath) registers a `SpringBootMetricsCollector`, initialises JVM `DefaultExports`, and
  mounts `MetricsServlet` at `prometheus.metrics.path`.
- `HTTPMonitoringInterceptor`, mapped to `/**` by `WebMvcConfig`, records a histogram
  **`http_request_duration_seconds`** with labels `service`, `method`, `path`, `status_code`.
  - `preHandle` stores `System.nanoTime()` on the request; `postHandle` computes the elapsed
    seconds.
  - `path` is the matched **URL pattern**, not the raw URI, which keeps label cardinality bounded.
    Patterns are collected lazily on first use from both the MVC `RequestMappingHandlerMapping`
    and a locally constructed `RepositoryRestHandlerMapping` (so Spring Data REST routes like
    `/orders/{id}` are included).
  - Requests whose path matches no known pattern, and `/error` dispatches, are not recorded.
  - Because it uses `postHandle`, requests whose handler throws (e.g. a failed order) are not
    observed — `postHandle` is skipped when a handler raises an exception.

## Tracing

`spring-cloud-starter-zipkin` adds Sleuth tracing; spans are reported to Zipkin only when
`zipkin_enabled=true`. `docker-compose-zipkin.yml` runs `orders`, `orders-db` (Mongo) and
`zipkin`, but it sets an environment variable named `ZIPKIN=zipkin`, which does **not** match
the `zipkin_enabled`/`zipkin_host` properties — as written the compose file does not turn
reporting on.

## Build, image and release

- `scripts/build.sh` (requires `GROUP` and `COMMIT`) runs `mvn -DskipTests package` inside a
  `maven:3.2-jdk-8` container, copies `docker/` and the jar into `target/docker/orders`, and builds
  `${GROUP}/orders:${COMMIT}`.
- `docker/orders/Dockerfile` (and `Dockerfile.github`, which copies from `target/` directly) is
  based on `acmedemo/msd-java:jre-latest`, runs as `${SERVICE_USER}`, and starts
  `java.sh -jar ./app.jar --port=80`.
- `scripts/push.sh` pushes `master-<first 8 chars of COMMIT>` for non-PR builds on `master`, and
  the git tag plus `latest` for tagged builds (Travis variables). `docker push` is retried in an
  unbounded loop until it succeeds.
- The compose file runs containers read-only with all capabilities dropped (orders keeps only
  `NET_BIND_SERVICE` so it can bind port 80) and maps host `8082` to container `80`.

Related: [Service architecture overview](../architecture/service-overview.md).

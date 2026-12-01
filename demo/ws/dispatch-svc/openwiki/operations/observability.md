---
type: operations
title: Metrics and Tracing
description: Prometheus /metrics export (JVM, Spring Boot public metrics, request_duration_seconds histogram), how the HTTP interceptor labels routes, and how Sleuth/Zipkin tracing is enabled.
tags: [observability, prometheus, metrics, zipkin, tracing]
verified:
  - by: openwiki/0.9.0
    at: 2026-11-30T12:14:35.306Z
sources:
  - id: openwiki-source-ae4e589234101312279935be
    resource: repo://docker-compose-zipkin.yml
  - id: openwiki-source-ee7264e8f01be718d398439e
    resource: repo://src/main/java/works/acme/lamps/dispatch/configuration/PrometheusAutoConfiguration.java
  - id: openwiki-source-a7171db372f278568db1af0d
    resource: repo://src/main/java/works/acme/lamps/dispatch/configuration/WebMvcConfig.java
  - id: openwiki-source-82591d1b8377ff6d9de5a65a
    resource: repo://src/main/java/works/acme/lamps/dispatch/middleware/HTTPMonitoringInterceptor.java
  - id: openwiki-source-ece093ad10b91f3da0b7e34f
    resource: repo://src/main/resources/application.properties
generated: { by: "claude-code", at: "2026-11-30T12:14:35.306Z" }
---

# Metrics and Tracing

## Prometheus `/metrics`

`PrometheusAutoConfiguration` (active when the Prometheus Spring Boot client is on
the classpath) registers:

1. **`SpringBootMetricsCollector`** — wraps all Actuator `PublicMetrics` beans and
   registers them in the default Prometheus registry (skipped if another bean of
   that type exists).
2. **`prometheusMetricsServletRegistrationBean`** — calls
   `DefaultExports.initialize()` (JVM/hotspot metrics: memory, GC, threads,
   class loading, process) and mounts Prometheus' `MetricsServlet` at
   `${prometheus.metrics.path:/metrics}`.

Actuator's own metrics endpoint is turned off (`endpoints.metrics.enabled=false`)
so the Prometheus text-format servlet answers `/metrics`. Override the path with
the `prometheus.metrics.path` property.

## Request latency histogram

`HTTPMonitoringInterceptor` is a Spring MVC `HandlerInterceptor`, registered for
every path (`/**`) by `WebMvcConfig` through a `MappedInterceptor` bean.

Metric: **`request_duration_seconds`** (histogram, default buckets) with labels:

| Label | Source |
| --- | --- |
| `service` | `spring.application.name` (`dispatch`; code default would be `orders`) |
| `method` | HTTP method |
| `route` | The matched URL **pattern**, e.g. `/dispatch/{id}` — not the raw path, keeping cardinality bounded |
| `status_code` | Response status at `postHandle` time |

Lifecycle:

- `preHandle` stores `System.nanoTime()` in a request attribute.
- `postHandle` computes elapsed seconds, resolves the route pattern, and observes
  the histogram only if a pattern matched.
- `afterCompletion` does nothing.

Route resolution builds a cached set of `PatternsRequestCondition`s on first use
from both the MVC `RequestMappingHandlerMapping` and a freshly constructed Spring
Data REST `RepositoryRestHandlerMapping`; the first matching pattern wins.
Requests to `/error` and requests that match no known pattern are **not
recorded**.

Caveats:

- Because sampling happens in `postHandle`, requests whose handler throws an
  exception (Spring skips `postHandle` in that case) are not measured.
- The status code is read before the response is committed; it reflects the
  status set by the handler (e.g. 201 from `@ResponseStatus`).
- The pattern cache is initialised lazily without synchronisation; concurrent
  first requests may build it twice, which is harmless but redundant.

## Distributed tracing (Sleuth + Zipkin)

`spring-cloud-starter-zipkin` adds Sleuth tracing to incoming HTTP requests and
the Zipkin reporter. Configuration in `application.properties`:

- `spring.zipkin.enabled=${zipkin_enabled:false}` — reporting is **off** by default.
- `spring.zipkin.baseUrl=http://${zipkin_host:zipkin}:9411/`
- `spring.sleuth.sampler.percentage=1.0` — every trace is sampled when on.

`docker-compose-zipkin.yml` enables it by setting `ZIPKIN_ENABLED=true` and
`ZIPKIN_HOST=zipkin` on the dispatch container and runs an `openzipkin/zipkin`
container on port 9411. See [Build, Container Image, and Release](build-and-release.md).

## Health

Liveness/dependency health is a separate custom endpoint, `GET /health`; see
[HTTP API](../api/http-endpoints.md).

## Related

- [Service Overview and Runtime Configuration](../architecture/service-overview.md)

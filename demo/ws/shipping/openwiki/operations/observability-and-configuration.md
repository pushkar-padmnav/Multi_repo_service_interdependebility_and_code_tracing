---
type: operations
title: Observability and Runtime Configuration
description: Prometheus metrics (the /metrics servlet, JVM default exports, and the request_duration_seconds histogram recorded by HTTPMonitoringInterceptor), optional Zipkin tracing via Spring Cloud Sleuth, logging, and every application.properties setting with how to override it.
tags: [observability, prometheus, metrics, zipkin, tracing, configuration, logging]
verified:
  - by: openwiki/0.9.0
    at: 2026-12-01T12:26:31.466Z
sources:
  - id: openwiki-source-ae4e589234101312279935be
    resource: repo://docker-compose-zipkin.yml
  - id: openwiki-source-01cd4508abe0fa950338024f
    resource: repo://src/main/java/works/weave/socks/shipping/configuration/PrometheusAutoConfiguration.java
  - id: openwiki-source-234765dd1c0b7bc72e817484
    resource: repo://src/main/java/works/weave/socks/shipping/configuration/WebMvcConfig.java
  - id: openwiki-source-ca83686788cb0bb1ce0b2765
    resource: repo://src/main/java/works/weave/socks/shipping/middleware/HTTPMonitoringInterceptor.java
  - id: openwiki-source-ece093ad10b91f3da0b7e34f
    resource: repo://src/main/resources/application.properties
  - id: openwiki-source-84c9fa38fd46be4a764f4300
    resource: repo://src/main/resources/log4j.properties
generated: { by: "claude-code", at: "2026-12-01T12:26:31.466Z" }
---

# Observability and Runtime Configuration

The shipping service follows the Sock Shop conventions for observability: Prometheus metrics on `/metrics`, a per-request latency histogram labelled by route, a custom `/health` endpoint, and optional Zipkin tracing. Everything is configured through `src/main/resources/application.properties` plus a few hard-coded values.

## Configuration reference

| Property | Value | Meaning / override |
|---|---|---|
| `server.port` | `${port:8080}` | HTTP port; set with `--port=...` (the Docker image passes `--port=80`). |
| `spring.rabbitmq.host` | `rabbitmq` | Broker host used by `RabbitMqConfiguration` (credentials are hard-coded; see [RabbitMQ Shipping Task Queue](../integrations/rabbitmq-shipping-queue.md)). |
| `endpoints.health.enabled` | `false` | Disables the actuator health endpoint so `ShippingController` owns `/health`. |
| `endpoints.metrics.enabled` | `false` | Disables the actuator JSON metrics endpoint so `/metrics` is free for the Prometheus servlet. |
| `spring.zipkin.baseUrl` | `http://${zipkin_host:zipkin}:9411/` | Zipkin collector address. |
| `spring.zipkin.enabled` | `${zipkin_enabled:false}` | Tracing export is **off by default**. |
| `spring.sleuth.sampler.percentage` | `1.0` | When enabled, every request is sampled. |
| `spring.application.name` | `shipping` | Used as the `service` label on latency metrics. |
| `prometheus.metrics.path` | *(unset, default `/metrics`)* | Path of the Prometheus servlet. |

Placeholders such as `zipkin_host` and `zipkin_enabled` can be supplied as environment variables; `docker-compose-zipkin.yml` sets `ZIPKIN_HOST=zipkin` and `ZIPKIN_ENABLED=true` (Spring's system-environment property source matches the upper-case form) and runs an `openzipkin/zipkin` container on port 9411. That compose file does not start RabbitMQ, so `/health` will report `shipping-rabbitmq` as `err` in that setup.

## Prometheus metrics

`PrometheusAutoConfiguration` (active only when `SpringBootMetricsCollector` is on the classpath, from `io.prometheus:simpleclient_spring_boot` 0.0.21) registers two beans, each skipped if the application already defines one:

1. `springBootMetricsCollector` — bridges Spring Boot actuator `PublicMetrics` into the Prometheus default registry.
2. `prometheusMetricsServletRegistrationBean` — calls `DefaultExports.initialize()` (JVM GC, memory, thread, and process metrics from `simpleclient_hotspot`) and mounts the Prometheus `MetricsServlet` at `prometheus.metrics.path` (default `/metrics`).

### Request latency histogram

`HTTPMonitoringInterceptor` (in `middleware/`) is registered for every path (`/**`) by `WebMvcConfig` via a `MappedInterceptor`. It defines a static Prometheus `Histogram`:

- name `request_duration_seconds`, labels `service`, `method`, `route`, `status_code`.

Lifecycle per request:

1. `preHandle` stores `System.nanoTime()` in the request attribute `startTime`.
2. `postHandle` computes elapsed seconds, resolves the **matched URL pattern** (e.g. `/shipping/{id}` rather than the literal path, keeping label cardinality bounded), and records an observation labelled with `spring.application.name`, the HTTP method, that pattern, and the response status.

Important edge cases:

- Requests whose path matches no handler pattern, and requests on the `/error` servlet path, are **not recorded**.
- Observation happens in `postHandle`, which Spring MVC skips when the handler throws, so failed requests that raise exceptions are not timed. `afterCompletion` is empty.
- Route patterns are collected lazily on the first request and cached: all `RequestMappingHandlerMapping` patterns plus those of a Spring Data REST `RepositoryRestHandlerMapping` built from the autowired `ResourceMappings`, `JpaHelper`, and `RepositoryRestConfiguration`. This service defines no repositories, so in practice only controller routes contribute; the Spring Data REST dependency (`spring-boot-starter-data-rest`) must stay on the classpath for those beans to autowire.
- If `spring.application.name` were removed, the `service` label would fall back to `orders` (the default copied from the orders service).

## Tracing

`spring-cloud-starter-zipkin` 1.1.0.RELEASE brings in Spring Cloud Sleuth. With `spring.zipkin.enabled=true`, HTTP spans are reported to `spring.zipkin.baseUrl` at a 100% sample rate. No code in the repository creates custom spans.

## Logging

`log4j.properties` sets the root logger to `WARN` with a console appender and raises `org.springframework` to `INFO`. Note that the controller itself writes its queue messages with `System.out.println`, not a logger.

See also [Shipping HTTP API and Entities](../architecture/shipping-http-api.md) and [Build, Test, and Release Pipeline](build-test-release.md).

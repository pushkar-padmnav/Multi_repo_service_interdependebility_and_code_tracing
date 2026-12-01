---
type: operations
title: Configuration and Observability
description: Runtime properties of the orders service (port, Mongo host, downstream domain, HTTP proxy, call timeout, Zipkin) and how Prometheus metrics and request-latency histograms are produced.
tags: [configuration, observability, prometheus, zipkin, proxy]
verified:
  - by: openwiki/0.9.0
    at: 2026-12-01T12:29:11.012Z
sources:
  - id: openwiki-source-ae4e589234101312279935be
    resource: repo://docker-compose-zipkin.yml
  - id: openwiki-source-e52c3897595af95702344b34
    resource: repo://src/main/java/works/weave/socks/orders/config/OrdersConfigurationProperties.java
  - id: openwiki-source-953d10c53896aa16bfe63608
    resource: repo://src/main/java/works/weave/socks/orders/config/PrometheusAutoConfiguration.java
  - id: openwiki-source-22d6ae162c5563b2e5a35135
    resource: repo://src/main/java/works/weave/socks/orders/config/RestProxyTemplate.java
  - id: openwiki-source-dfb6440231cead2103e4852d
    resource: repo://src/main/java/works/weave/socks/orders/config/WebMvcConfig.java
  - id: openwiki-source-789d6af3fdc1228c0fa220a5
    resource: repo://src/main/java/works/weave/socks/orders/middleware/HTTPMonitoringInterceptor.java
  - id: openwiki-source-ece093ad10b91f3da0b7e34f
    resource: repo://src/main/resources/application.properties
generated: { by: "claude-code", at: "2026-12-01T12:29:11.012Z" }
---

# Configuration and Observability

All settings are ordinary Spring properties, so they can be passed as `--name=value` command-line arguments, system properties or environment variables.

## Runtime properties

| Property | Default | Effect |
|---|---|---|
| `port` | `8082` | `server.port`. Docker images pass `--port=80`. |
| `db` | `orders-db` | Mongo host in `mongodb://${db}:27017/data`. |
| `domain` | empty | Suffix for downstream hosts: payment is `http://payment[.domain]/paymentAuth`, shipping is `http://shipping[.domain]/shipping`. |
| `http.timeout` | `5` | Seconds to wait on each downstream `Future` in `POST /orders`. |
| `proxy.host`, `proxy.port` | empty | If **both** are set, all outbound calls go through this HTTP proxy. |
| `zipkin_host` | `zipkin` | Zipkin base URL host (`http://${zipkin_host}:9411/`). |
| `zipkin_enabled` | `false` | Enables Spring Cloud Sleuth/Zipkin reporting. Sampling is set to 100% (`spring.sleuth.sampler.percentage=1.0`). |
| `prometheus.metrics.path` | `/metrics` | Path of the Prometheus scrape servlet. |
| `spring.application.name` | `orders` | Used as the `service` label on latency metrics. |

### Downstream URI construction

`OrdersConfigurationProperties` (bound with `@ConfigurationProperties`, registered by `OrdersConfiguration` only if no other bean of that type exists) composes URIs from a fixed host name, an optional `.domain` suffix that is omitted when `domain` is empty, and a fixed path. There is no way to change the payment/shipping host names or ports other than via DNS and `domain`.

### HTTP proxy

`RestProxyTemplate` owns the single `RestTemplate` bean. At `@PostConstruct` it does nothing unless both `proxy.host` and `proxy.port` are non-empty; otherwise it installs a `SimpleClientHttpRequestFactory` with an HTTP `Proxy`. A non-numeric port is only logged, leaving the port at `-1`, which then makes `InetSocketAddress` reject it — so a malformed `proxy.port` breaks startup rather than silently disabling the proxy.

### Tracing caveat

`docker-compose-zipkin.yml` runs orders, Mongo and Zipkin together and sets `ZIPKIN=zipkin` on the orders container, but the application reads `zipkin_host`/`zipkin_enabled`, not `ZIPKIN`. With the shipped properties, reporting stays disabled unless `zipkin_enabled=true` is supplied as well.

## Metrics

- `PrometheusAutoConfiguration` (active when the Prometheus Spring Boot client is on the classpath) registers a `SpringBootMetricsCollector` over Spring Boot's public metrics, initialises JVM hotspot default exports, and mounts the Prometheus `MetricsServlet` at `prometheus.metrics.path` (default `/metrics`). The Spring Boot actuator metrics endpoint is disabled to avoid a clash.
- `WebMvcConfig` maps `HTTPMonitoringInterceptor` on `/**`. It records the histogram `http_request_duration_seconds` with labels `service`, `method`, `path`, `status_code`.

### Latency histogram behaviour

- Start time is stored on the request in `preHandle`; the observation happens in `postHandle`.
- `path` is the matched **URL pattern**, not the raw URL, to keep label cardinality low. Patterns are collected lazily once from both the MVC `RequestMappingHandlerMapping` and a freshly built `RepositoryRestHandlerMapping`, so Spring Data REST routes such as `/orders/{id}` are recognised.
- Requests that match no known pattern, or are forwarded to `/error`, are not recorded.
- Because Spring MVC skips `postHandle` when a handler throws, requests that fail with an exception (e.g. a declined payment in `POST /orders`) are not observed by this histogram.

Related: [Architecture Overview](../architecture/overview.md), [Build and Release](build-and-release.md).

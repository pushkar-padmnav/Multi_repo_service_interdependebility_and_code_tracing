---
type: operations
title: Configuration and Observability
description: Runtime configuration of the baskets service (application.properties placeholders for port, MongoDB host and Zipkin), plus its observability surfaces — Prometheus request-latency histogram, Zipkin tracing via Sleuth, and the custom /health endpoint.
tags: [configuration, observability, prometheus, zipkin, health, metrics]
verified:
  - by: openwiki/0.9.0
    at: 2026-11-30T12:14:35.584Z
sources:
  - id: openwiki-source-aa7cac7a119594c70e1fa638
    resource: repo://src/main/java/works/acme/lamps/basket/BasketApplication.java
  - id: openwiki-source-2227c9141e1733dd341ed369
    resource: repo://src/main/java/works/acme/lamps/basket/configuration/WebMvcConfig.java
  - id: openwiki-source-6e6d78d1076324046510b70a
    resource: repo://src/main/java/works/acme/lamps/basket/controllers/HealthCheckController.java
  - id: openwiki-source-ae3bc9cd152394b5ef7aa401
    resource: repo://src/main/java/works/acme/lamps/basket/middleware/HTTPMonitoringInterceptor.java
  - id: openwiki-source-ece093ad10b91f3da0b7e34f
    resource: repo://src/main/resources/application.properties
generated: { by: "claude-code", at: "2026-11-30T12:14:35.584Z" }
---

# Configuration and Observability

## Configuration properties

All configuration lives in `src/main/resources/application.properties`, using
short placeholders with defaults so values can be overridden by command-line
arguments (`--port=80`) or environment variables:

| Property | Value | Override key | Default |
|---|---|---|---|
| `server.port` | `${port:8081}` | `port` | `8081` (Docker images pass `--port=80`) |
| `spring.data.mongodb.uri` | `mongodb://${db:baskets-db}:27017/data` | `db` | host `baskets-db` |
| `spring.zipkin.baseUrl` | `http://${zipkin_host:zipkin}:9411/` | `zipkin_host` | host `zipkin` |
| `spring.zipkin.enabled` | `${zipkin_enabled:false}` | `zipkin_enabled` | `false` |
| `spring.sleuth.sampler.percentage` | `1.0` | — | sample every request |
| `spring.application.name` | `baskets` | — | used as metric/trace service name |
| `endpoints.health.enabled` | `false` | — | actuator health off |
| `endpoints.metrics.enabled` | `false` | — | actuator metrics off |
| `endpoints.prometheus.id` | `metrics` | — | Prometheus endpoint served under the `metrics` id |

Only the Mongo host is configurable; port `27017` and database `data` are
fixed in the URI. `docker-compose-zipkin.yml` sets `ZIPKIN_HOST`/`ZIPKIN_ENABLED`
as upper-case environment variables, relying on Spring's system-environment
property source to resolve them for the lower-case placeholders.

Mongo client behaviour is tuned in code: `MongoConfiguration` sets a 10 s
server-selection timeout. See [MongoDB Persistence and Entities](../architecture/persistence.md).

## Prometheus metrics

`BasketApplication` carries `@EnablePrometheusEndpoint` (from
`io.prometheus:simpleclient_spring_boot`), and
`endpoints.prometheus.id=metrics` exposes it under the `metrics` id in place
of the disabled actuator metrics endpoint. `simpleclient_hotspot` supplies JVM
collectors.

### HTTP latency histogram

`WebMvcConfig` registers `HTTPMonitoringInterceptor` as a `MappedInterceptor`
on `/**`. It records one histogram:

```
http_request_duration_seconds{service, method, path, status_code}
```

- `preHandle` stores `System.nanoTime()` in a request attribute.
- `postHandle` computes elapsed seconds and observes it with the labels
  `spring.application.name` (fallback default in code is `orders`, a
  copy-paste remnant; the properties set `baskets`), the HTTP method, the
  **matched URL pattern** (e.g. `/baskets/{customerId}`, not the concrete
  path, keeping label cardinality bounded) and the response status.
- The pattern set is built lazily on first use from both the MVC
  `RequestMappingHandlerMapping` and a `RepositoryRestHandlerMapping` (to cover
  Spring Data REST `/items` routes).
- Requests whose path matches no known pattern, and requests to `/error`, are
  not recorded.
- Because the observation happens in `postHandle`, requests whose handler
  throws (for example the `FoundItem` "Cannot find item" error) are **not**
  recorded; `afterCompletion` is a no-op.

## Distributed tracing

`spring-cloud-starter-zipkin` brings Sleuth and the Zipkin reporter. Tracing
export is disabled by default (`zipkin_enabled=false`); when enabled, every
request is sampled (`percentage=1.0`) and spans are sent to
`http://<zipkin_host>:9411/`. The compose file wires this up with a local
Zipkin container — see [Build, Packaging and Release](build-and-deploy.md).

## Health check

`HealthCheckController` replaces actuator health at `GET /health`:

```json
{"health":[
  {"service":"baskets","status":"OK","date":"..."},
  {"service":"baskets-db","status":"OK","date":"..."}
]}
```

The DB entry turns to `"err"` when `mongoTemplate.executeCommand("{ buildInfo: 1 }")`
throws (subject to the 10 s server-selection timeout). The response code is
always 200, so orchestrators probing HTTP status alone will not detect a DB
outage. Dates use the pattern `yyyy-MM-dd'T'HH:mm:ss.SSSXXX`.

`UnitHealthCheckController` uses a Mockito-mocked `MongoTemplate` and only
asserts that two health entries are returned; the `err` path is not tested.

## Related pages

- [Build, Packaging and Release](build-and-deploy.md)
- [MongoDB Persistence and Entities](../architecture/persistence.md)
- [REST API Endpoints](../api/rest-endpoints.md)

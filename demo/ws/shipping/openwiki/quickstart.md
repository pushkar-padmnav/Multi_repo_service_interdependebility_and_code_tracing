---
type: quickstart
title: Shipping Service Quickstart
description: Orientation for the deprecated Sock Shop shipping microservice — what it does, how the code is laid out, how to build, test, run and check it, and where to look in this wiki for each task.
tags: [quickstart, overview, spring-boot, microservices-demo]
verified:
  - by: openwiki/0.9.0
    at: 2026-12-01T12:26:31.466Z
sources:
  - id: openwiki-source-2355f81d7cf522f8dbdaabd4
    resource: repo://pom.xml
  - id: openwiki-source-23775c3de52f3ab95a13cb8b
    resource: repo://README.md
  - id: openwiki-source-836dee111fa6a654faa81094
    resource: repo://src/main/java/works/weave/socks/shipping/controllers/ShippingController.java
  - id: openwiki-source-adf9351c03da5b43b5a13696
    resource: repo://src/main/java/works/weave/socks/shipping/ShippingServiceApplication.java
generated: { by: "claude-code", at: "2026-12-01T12:26:31.466Z" }
---

# Shipping Service Quickstart

`shipping` is the shipping microservice of the Weaveworks *microservices-demo* (Sock Shop). The README marks it **DEPRECATED**. It is a Spring Boot 1.4 / Java 8 application whose single job is to accept shipment requests over HTTP and enqueue them on RabbitMQ for a downstream worker. It keeps no database or in-memory store.

## Mental model

```
client ──POST /shipping (JSON Shipment)──▶ ShippingController ──convertAndSend──▶ RabbitMQ queue "shipping-task"
                                                │                                    (consumed elsewhere)
                                                └──▶ 201 + echoed Shipment (even if the broker is down)
Prometheus ──GET /metrics──▶ MetricsServlet       ops ──GET /health──▶ app + broker status
```

## Code map

| Path | Role |
|---|---|
| `ShippingServiceApplication.java` | `@SpringBootApplication` entry point (`main`). |
| `controllers/ShippingController.java` | All HTTP endpoints: `/shipping`, `/shipping/{id}`, `/health`. |
| `entities/Shipment.java`, `entities/HealthCheck.java` | JSON payload POJOs. |
| `configuration/RabbitMqConfiguration.java` | Broker connection, queue/exchange/binding, JSON converter. |
| `configuration/PrometheusAutoConfiguration.java`, `configuration/WebMvcConfig.java`, `middleware/HTTPMonitoringInterceptor.java` | Metrics endpoint and request-latency histogram. |
| `src/main/resources/application.properties` | Port, broker host, Zipkin, actuator toggles. |
| `src/test/java/...` | `UnitPojo` (unit) and `ITShippingController` (integration). |
| `docker/`, `scripts/`, `test/`, `.travis.yml`, `.github/workflows/` | Image, build/push scripts, Dockerized test runners, CI. |

All Java sources are under `src/main/java/works/weave/socks/shipping/`.

## Build, run, check

```bash
mvn -DskipTests package                 # target/shipping.jar
mvn test                                # Unit* tests
mvn integration-test                    # + IT* tests (RabbitMQ is mocked)
mvn spring-boot:run                     # serves on :8080 (override with --port=...)
curl http://localhost:8080/health       # {"health":[{"service":"shipping-rabbitmq",...},{"service":"shipping",...}]}
curl -X POST -H 'Content-Type: application/json' -d '{"name":"order-1"}' http://localhost:8080/shipping
GROUP=weaveworksdemos COMMIT=test ./scripts/build.sh   # build Docker image
```

Without a reachable host named `rabbitmq`, the app still starts and accepts shipments, but `/health` reports `shipping-rabbitmq` as `err` and posted shipments are dropped. The Docker image listens on port 80.

## Where to go next

| Task | Page |
|---|---|
| Change or call an endpoint; understand `Shipment` identity or health JSON | [Shipping HTTP API and Entities](architecture/shipping-http-api.md) |
| Change broker host, queue names, message format, or outage handling | [RabbitMQ Shipping Task Queue](integrations/rabbitmq-shipping-queue.md) |
| Metrics, tracing, logging, or any `application.properties` knob | [Observability and Runtime Configuration](operations/observability-and-configuration.md) |
| Add tests, fix CI, build or publish Docker images | [Build, Test, and Release Pipeline](operations/build-test-release.md) |

## Gotchas

- Test classes must be named `Unit*` or `IT*` to run at all.
- Adding a class to the `entities` package breaks `UnitPojo` until `EXPECTED_CLASS_COUNT` is updated.
- `POST /shipping` returns 201 even when the publish fails; do not treat it as a delivery guarantee.
- RabbitMQ credentials (`guest`/`guest`) are hard-coded.

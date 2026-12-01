---
type: operations
title: Build, Packaging and Release
description: How fulfil-worker is built with Maven, packaged into Docker images, tagged and pushed by the CI scripts, and configured at runtime.
tags: [build, maven, docker, ci, travis, release, configuration]
verified:
  - by: openwiki/0.9.0
    at: 2026-11-30T12:14:35.284Z
sources:
  - id: openwiki-source-85a7d2be522fed7f44c64f87
    resource: repo://docker/fulfil-worker/Dockerfile
  - id: openwiki-source-bb1ebe868e35e9e500714501
    resource: repo://Dockerfile
  - id: openwiki-source-2355f81d7cf522f8dbdaabd4
    resource: repo://pom.xml
  - id: openwiki-source-c6de6b83c3a4b484051ea168
    resource: repo://scripts/build.sh
  - id: openwiki-source-6a88e1c03e1a7433cfd9418b
    resource: repo://scripts/push.sh
  - id: openwiki-source-ece093ad10b91f3da0b7e34f
    resource: repo://src/main/resources/application.properties
generated: { by: "claude-code", at: "2026-11-30T12:14:35.284Z" }
---

# Build, Packaging and Release

## Maven build

`pom.xml` defines artifact `works.acme.microservices-demo:fulfil-worker`, inheriting from `spring-boot-starter-parent` **1.4.0.RELEASE** on Java 1.8. `finalName` is `fulfil-worker`, so `mvn package` produces `target/fulfil-worker.jar` as a Spring Boot executable jar (via `spring-boot-maven-plugin`).

Main dependencies: `spring-boot-starter-amqp` (RabbitMQ), `spring-boot-starter-data-rest` + HAL browser (web stack), `spring-boot-starter-actuator`, `docker-java` 3.0.0, and Prometheus `simpleclient` / `simpleclient_common` pinned to the floating version `RELEASE` — builds are therefore not fully reproducible for those two artifacts.

Plugins also configure surefire/failsafe test splits, JaCoCo and Coveralls; see [Test Strategy](../testing/test-strategy.md).

## Docker images

There are two Dockerfiles:

| File | Base | Notes |
|---|---|---|
| `docker/fulfil-worker/Dockerfile` | `acmedemo/msd-java:jre-latest` | **The image CI builds.** Runs `/usr/local/bin/java.sh -jar ./app.jar --port=80`. |
| `Dockerfile` (repo root) | `java:openjdk-8-alpine` | Standalone variant: creates non-root user `myuser` (uid 10001), grants `cap_net_bind_service` to the java binary so it can bind port 80 as non-root, runs `java -Djava.security.egd=file:/dev/urandom -jar ./app.jar --port=80`. Not used by the scripts. |

Both copy `*.jar` from their build context as `app.jar`, so the jar must be copied next to the Dockerfile first.

## `scripts/build.sh`

Requires `GROUP` and `COMMIT` environment variables (exits 1 otherwise). It:

1. Runs `mvn -DskipTests package` inside a `maven:3.2-jdk-8` container, mounting the repo and `~/.m2` (uses `sudo docker` on non-macOS hosts).
2. Copies `target/*.jar` into `docker/<repo-dir-name>/` — this relies on the checkout directory being named `fulfil-worker`.
3. Builds every `docker/*/` directory as image `${GROUP}/<dir>:${COMMIT}`.

## `scripts/push.sh`

Also requires `GROUP` and `COMMIT`, and reads Travis variables:

- On `TRAVIS_BRANCH=master` and not a pull request: tags and pushes `${GROUP}/fulfil-worker:master-<first 8 chars of COMMIT>`.
- When `TRAVIS_TAG` is set: pushes `${GROUP}/fulfil-worker:${TRAVIS_TAG}` and `:latest`.

`docker push` is retried in an unbounded loop until it succeeds, so a persistent registry failure hangs the job rather than failing it.

## Runtime configuration

`src/main/resources/application.properties`:

| Property | Value | Effect |
|---|---|---|
| `server.port` | `${port:8080}` | HTTP port; the images pass `--port=80`, local runs default to 8080 |
| `spring.rabbitmq.host` | `rabbitmq` | Broker hostname used by the custom connection factory (expects a `rabbitmq` host on the container network) |
| `endpoints.health.enabled` | `false` | Disables actuator's `/health` so the custom controller owns that path |

Override with standard Spring Boot mechanisms (e.g. `--spring.rabbitmq.host=...`). RabbitMQ credentials are hardcoded to `guest`/`guest`; see [Dispatch Queue Consumer](../architecture/dispatch-queue-consumer.md).

`log4j.properties` sets the root logger to `WARN` on a console appender and `org.springframework` to `INFO`. Note Spring Boot 1.4 logs through Logback by default, so this file only takes effect if log4j is on the classpath; `DispatchTaskHandler` writes directly to stdout regardless.

Run locally with `java -jar target/fulfil-worker.jar` and a reachable RabbitMQ. Health and metrics endpoints are described in [Health Check and Prometheus Metrics](health-and-metrics.md).

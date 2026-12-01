---
type: operations
title: Build, Container Image, and Release
description: How the dispatch jar is built inside a Maven container, packaged into the acmedemo/dispatch Docker image, tagged and pushed by CI, and run with the hardened docker-compose Zipkin stack.
tags: [build, docker, release, ci, deployment]
verified:
  - by: openwiki/0.9.0
    at: 2026-11-30T12:14:35.306Z
sources:
  - id: openwiki-source-ae4e589234101312279935be
    resource: repo://docker-compose-zipkin.yml
  - id: openwiki-source-7ecf5c1a762585a1198c2d40
    resource: repo://docker/dispatch/Dockerfile
  - id: openwiki-source-2355f81d7cf522f8dbdaabd4
    resource: repo://pom.xml
  - id: openwiki-source-c6de6b83c3a4b484051ea168
    resource: repo://scripts/build.sh
  - id: openwiki-source-6a88e1c03e1a7433cfd9418b
    resource: repo://scripts/push.sh
generated: { by: "claude-code", at: "2026-11-30T12:14:35.306Z" }
---

# Build, Container Image, and Release

## Maven artifact

`pom.xml` (groupId `works.acme.microservices-demo`, artifactId `dispatch`) inherits
from `spring-boot-starter-parent` 1.4.0 and sets `<finalName>dispatch</finalName>`,
so `mvn package` produces `target/dispatch.jar` as an executable Spring Boot jar
(via `spring-boot-maven-plugin`). Dependencies resolve from Maven Central and the
`spring-releases` repository.

## `scripts/build.sh` — build jar and images

Requires environment variables `GROUP` (image namespace) and `COMMIT` (image tag);
it exits with an error if either is missing. Steps:

1. Run `mvn -DskipTests package` inside the `maven:3.2-jdk-8` container, mounting
   the repo and `~/.m2` (uses `sudo docker` on Linux, plain `docker` on macOS).
2. Copy `target/*.jar` into `docker/$(basename <repo dir>)`. **The checkout
   directory must be named `dispatch`** for this to land in `docker/dispatch/`;
   from a directory with another name (e.g. `dispatch-svc`) the copy target does
   not exist.
3. For every directory under `docker/`, build an image tagged
   `${GROUP}/<dirname>:${COMMIT}`, passing `BUILD_VERSION` (fixed at
   `0.0.2-SNAPSHOT`), `BUILD_DATE`, and `COMMIT` as build args.

## Runtime image (`docker/dispatch/Dockerfile`)

- Base: `acmedemo/msd-java:jre-latest`, which supplies `SERVICE_USER`/`SERVICE_GROUP`
  and the `/usr/local/bin/java.sh` launcher.
- Copies the jar to `/usr/src/app/app.jar`, chowns it, and runs as the
  unprivileged service user.
- Adds label-schema metadata (build date, version, VCS ref).
- Entrypoint: `java.sh -jar ./app.jar --port=80`, so inside the container the
  service listens on port **80** (overriding the 8080 default).

## `scripts/push.sh` — CI publishing

Also requires `GROUP` and `COMMIT`. Tagging policy, keyed off Travis variables:

| Condition | Tags pushed |
| --- | --- |
| `TRAVIS_BRANCH == master` and not a PR | `master-<first 8 chars of COMMIT>` |
| `TRAVIS_TAG` set | `<TRAVIS_TAG>` and `latest` |

Each image is retagged from `${COMMIT}` when needed and pushed with a loop that
**retries indefinitely** until `docker push` succeeds — a persistent registry
failure hangs the job rather than failing it.

## Local stack: `docker-compose-zipkin.yml`

Runs `acmedemo/dispatch` alongside `openzipkin/zipkin`:

- `dispatch` publishes host `8080` → container `80`; Zipkin exposes `9411`.
- Tracing is switched on with `ZIPKIN_HOST=zipkin` and `ZIPKIN_ENABLED=true`,
  which feed the `zipkin_host`/`zipkin_enabled` placeholders in
  `application.properties` (see [Metrics and Tracing](observability.md)).
- Both containers are hardened: `cap_drop: all` (dispatch re-adds only
  `NET_BIND_SERVICE` to bind port 80), `read_only: true` root filesystem, and a
  `noexec,nosuid` tmpfs at `/tmp`.
- No RabbitMQ service is defined; the dispatch container expects a reachable
  host named `rabbitmq`, otherwise shipments are accepted but dropped (see
  [RabbitMQ](../integrations/rabbitmq-messaging.md)).

## Related

- Test and coverage jobs that run in CI: [Testing Strategy](../testing/test-strategy.md)

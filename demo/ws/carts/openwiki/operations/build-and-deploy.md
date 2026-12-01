---
type: operations
title: Build, Packaging, and Release
description: How the carts jar and Docker image are built (Maven inside a Docker container), how images are tagged and pushed by scripts/push.sh, Travis CI, and GitHub Actions, and how to run the service locally with Zipkin.
tags: [build, maven, docker, ci, release, github-actions, travis]
verified:
  - by: openwiki/0.9.0
    at: 2026-12-01T12:31:12.377Z
sources:
  - id: openwiki-source-351da25ea7acacd549aafec8
    resource: repo://.github/workflows/main.yaml
  - id: openwiki-source-5733839de54e3cc774d6e83d
    resource: repo://.travis.yml
  - id: openwiki-source-65bc6095dcb9c309e09a60aa
    resource: repo://docker/carts/Dockerfile
  - id: openwiki-source-bb1ebe868e35e9e500714501
    resource: repo://Dockerfile
  - id: openwiki-source-2355f81d7cf522f8dbdaabd4
    resource: repo://pom.xml
  - id: openwiki-source-c6de6b83c3a4b484051ea168
    resource: repo://scripts/build.sh
  - id: openwiki-source-6a88e1c03e1a7433cfd9418b
    resource: repo://scripts/push.sh
generated: { by: "claude-code", at: "2026-12-01T12:31:12.377Z" }
---

# Build, Packaging, and Release

The service is a single Maven module (`works.weave.microservices-demo:carts`) that builds
a Spring Boot fat jar named `carts.jar` (`<finalName>carts</finalName>`). The README marks
the project deprecated, but the build pipeline is still intact.

## Local build and run

| Task | Command |
|---|---|
| Build jar | `mvn -DskipTests package` |
| Run | `mvn spring-boot:run` (listens on 8081, expects Mongo at `carts-db:27017`) |
| Docker image | `GROUP=weaveworksdemos COMMIT=test ./scripts/build.sh` |
| Push | `GROUP=weaveworksdemos COMMIT=test ./scripts/push.sh` |

`mvn test` runs only `Unit*` classes (surefire); `mvn integration-test`/`verify` runs `IT*`
classes (failsafe). JaCoCo's agent is prepared on every build and the Coveralls plugin is
available for reporting. See [Testing Strategy](../testing/testing-strategy.md).

## `scripts/build.sh`

1. Requires `GROUP` and `COMMIT` env vars and exits 1 if either is missing.
2. Runs Maven inside `maven:3.6-jdk-11` with the repo and `~/.m2` mounted:
   `mvn -q -DskipTests package`. On Linux it uses `sudo docker`; on macOS plain `docker`.
3. Copies `target/*.jar` into `docker/carts/`.
4. For every directory under `docker/`, builds image `${GROUP}/<dir>:${COMMIT}` passing
   `BUILD_VERSION` (hard-coded `0.0.2-SNAPSHOT`), `BUILD_DATE` and `COMMIT` build args.

## Dockerfiles

| File | Base | Notes |
|---|---|---|
| `docker/carts/Dockerfile` (used by scripts and CI) | `weaveworksdemos/msd-java:jre-latest` | Copies `*.jar` as `app.jar`, chowns it and runs as `${SERVICE_USER}`; adds label-schema labels from the build args; entrypoint `/usr/local/bin/java.sh -jar ./app.jar --port=80`. |
| `Dockerfile` (repo root) | `java:openjdk-8-alpine` | Simpler image copying `target/*.jar`; runs `java -Djava.security.egd=file:/dev/urandom -jar ./app.jar --port=80`. |

Both images listen on **port 80** inside the container, overriding the 8081 default.

## Publishing

### `scripts/push.sh` (Travis)

- On `master` and not a PR (`TRAVIS_BRANCH`/`TRAVIS_PULL_REQUEST`), tags every image as
  `master-<first 8 chars of COMMIT>` and pushes.
- On a git tag (`TRAVIS_TAG`), pushes both `<tag>` and `latest`.
- `docker push` is retried in an unbounded loop until it exits 0.

### Travis CI (`.travis.yml`)

Builds with `oraclejdk11` and Docker, runs `./scripts/build.sh`, then after success logs in
and runs `push.sh` — skipped when `DOCKER_PASS` is absent (external PRs).

### GitHub Actions (`.github/workflows/main.yaml`)

On every push/PR: set up JDK 1.8, run `./scripts/build.sh` with `GROUP=weaveworksdemos`,
`COMMIT=${{ github.sha }}`. When the ref is `master` or a `v*` tag, `docker/build-push-
action@v1` builds `docker/carts/Dockerfile` and pushes `weaveworksdemos/carts` tagged with
the ref and the SHA, using `DOCKER_USER`/`DOCKER_PASS` secrets.

Neither pipeline runs the Python test harness; tests are run manually via `test/test.sh`.

## Compose with tracing

`docker-compose-zipkin.yml` runs `weaveworksdemos/carts` (host port 8081 → container 80)
alongside `openzipkin/zipkin` on 9411, both read-only with all capabilities dropped except
what each needs. It sets `ZIPKIN_HOST=zipkin` and `ZIPKIN_ENABLED=true`, which Spring's
system-environment property source resolves for the `zipkin_host`/`zipkin_enabled`
placeholders — see [Configuration and Observability](observability-and-configuration.md).
It does not start a MongoDB container.

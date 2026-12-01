---
type: operations
title: Build and Release
description: How the orders jar and Docker image are built, how Travis CI and GitHub Actions run tests and publish images, and how image tags are chosen.
tags: [build, ci, docker, release, travis, github-actions]
verified:
  - by: openwiki/0.9.0
    at: 2026-12-01T12:29:11.012Z
sources:
  - id: openwiki-source-351da25ea7acacd549aafec8
    resource: repo://.github/workflows/main.yaml
  - id: openwiki-source-5733839de54e3cc774d6e83d
    resource: repo://.travis.yml
  - id: openwiki-source-98815858621324a9ccba465d
    resource: repo://docker/orders/Dockerfile
  - id: openwiki-source-61862a742fe4241ad216bbe9
    resource: repo://docker/orders/Dockerfile.github
  - id: openwiki-source-2355f81d7cf522f8dbdaabd4
    resource: repo://pom.xml
  - id: openwiki-source-c6de6b83c3a4b484051ea168
    resource: repo://scripts/build.sh
  - id: openwiki-source-6a88e1c03e1a7433cfd9418b
    resource: repo://scripts/push.sh
generated: { by: "claude-code", at: "2026-12-01T12:29:11.012Z" }
---

# Build and Release

## Building locally

- **Jar:** `mvn -DskipTests package` produces `target/orders.jar` (the POM sets `finalName` to `orders` and uses `spring-boot-maven-plugin` for an executable fat jar).
- **Run:** `mvn spring-boot:run` serves on port 8082 by default (`server.port=${port:8082}`).
- **Docker image:** `GROUP=weaveworksdemos COMMIT=test ./scripts/build.sh`.

### What `scripts/build.sh` does

1. Fails fast unless both `GROUP` and `COMMIT` are set.
2. Runs Maven inside a `maven:3.2-jdk-8` container (mounting `~/.m2` and the repo) with `mvn -DskipTests package`. On Linux it uses `sudo docker`; on macOS plain `docker`.
3. Copies `docker/` to `target/docker/` and the built jar into `target/docker/orders/`.
4. Builds `${GROUP}/orders:${COMMIT}` from that staging directory.

### Runtime image

Both `docker/orders/Dockerfile` (used by `build.sh`, jar copied from the staging dir) and `docker/orders/Dockerfile.github` (used by GitHub Actions, jar copied from `target/`) start from `weaveworksdemos/msd-java:jre-latest`, chown the jar to `${SERVICE_USER}`, run as that non-root user, and launch `java.sh -jar ./app.jar --port=80`. Containers therefore listen on **port 80**, not the 8082 development default.

## CI pipelines

Two CI definitions exist.

### Travis CI (`.travis.yml`)

Script: `build.sh` → `test/test.sh unit.py` → `component.py` → build the `weaveworksdemos/json-server` mock image → `container.py --tag $TAG`. After success it submits coverage (`coveralls.py`) and, only when `DOCKER_PASS` is available (i.e. not an external PR), logs in and runs `scripts/push.sh`.

### GitHub Actions (`.github/workflows/main.yaml`)

On every push/PR: set up JDK 1.8 with a Maven cache, `mvn -B -DskipTests package`, `mvn -q test`, `mvn integration-test`, build the service image (`Dockerfile.github`, not pushed) and the json-server mock image, run `./test/test.sh container.py`, submit Coveralls, then **push to Docker Hub only for `refs/tags/v*` or `master`**, tagging with ref and SHA.

## Tagging and pushing (`scripts/push.sh`)

Requires `GROUP` and `COMMIT`. For every directory in `docker/*/` (just `orders`) it tags `${GROUP}/<name>:${COMMIT}` with the target tag and pushes:

- On `master` (non-PR) builds: tag `master-<first 8 chars of COMMIT>`.
- On tagged builds (`TRAVIS_TAG`): push both the tag and `latest`.

The `push` helper retries `docker push` in a loop **until it succeeds**, with no retry limit — a persistent registry failure hangs the job rather than failing it.

See [Test Strategy](../testing/test-strategy.md) for what each test stage covers and [Configuration and Observability](configuration-and-observability.md) for runtime settings.

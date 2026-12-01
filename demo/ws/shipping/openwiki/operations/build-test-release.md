---
type: operations
title: Build, Test, and Release Pipeline
description: How the shipping service is built with Maven, how unit and integration tests are split between surefire and failsafe, how coverage is reported, and how Docker images are built and pushed by scripts, Travis CI, and GitHub Actions.
tags: [build, maven, testing, ci, docker, release]
verified:
  - by: openwiki/0.9.0
    at: 2026-12-01T12:26:31.466Z
sources:
  - id: openwiki-source-ee3ea3bd39689f7e4f5dc7c6
    resource: repo://.github/workflows/main.yml
  - id: openwiki-source-5733839de54e3cc774d6e83d
    resource: repo://.travis.yml
  - id: openwiki-source-792f3589983ab27d268a9086
    resource: repo://docker/shipping/Dockerfile
  - id: openwiki-source-2355f81d7cf522f8dbdaabd4
    resource: repo://pom.xml
  - id: openwiki-source-c6de6b83c3a4b484051ea168
    resource: repo://scripts/build.sh
  - id: openwiki-source-6a88e1c03e1a7433cfd9418b
    resource: repo://scripts/push.sh
  - id: openwiki-source-c6ccf39295c08a311331aedd
    resource: repo://test/component.py
  - id: openwiki-source-24dce26ecc22d66bb4d356ca
    resource: repo://test/coveralls.py
  - id: openwiki-source-fc9a7636d2bb0d1810b13cf4
    resource: repo://test/test.sh
  - id: openwiki-source-4e0e1bd1a9776842b23f2e9c
    resource: repo://test/unit.py
  - id: openwiki-source-2e8e7fa05a441ed4a60c2942
    resource: repo://test/util/Docker.py
generated: { by: "claude-code", at: "2026-12-01T12:26:31.466Z" }
---

# Build, Test, and Release Pipeline

The service is a single-module Maven project (`pom.xml`, artifact `works.weave.microservices-demo:shipping`) built on the **Spring Boot 1.4.0.RELEASE** parent with `java.version` 1.8. `finalName` is `shipping`, so `mvn package` produces `target/shipping.jar`, an executable Spring Boot fat jar via `spring-boot-maven-plugin`.

## Test suites

Tests are separated purely by **class-name prefix**:

| Prefix | Plugin | Maven phase | Current classes |
|---|---|---|---|
| `Unit*` | `maven-surefire-plugin` 2.19.1 (includes `**/Unit*.java`, excludes `**/IT*.java`) | `test` | `UnitPojo` — OpenPojo validation and `Shipment` equality |
| `IT*` | `maven-failsafe-plugin` 2.18.1 (includes `**/IT*.java`, excludes `**/Unit*.java`; bound to `integration-test` and `verify`) | `integration-test` / `verify` | `ITShippingController` — full Spring context with mocked `RabbitTemplate` |

A test class not matching either prefix is **never run**. The integration test mocks RabbitMQ, so neither suite needs a running broker. Test behavior is described in [Shipping HTTP API and Entities](../architecture/shipping-http-api.md).

Coverage: `jacoco-maven-plugin` runs `prepare-agent` on every build; `coveralls-maven-plugin` uploads the report when invoked as `verify jacoco:report coveralls:report` with a `repoToken`.

Common local commands:

```bash
mvn -DskipTests package   # build the jar
mvn test                  # Unit* tests
mvn integration-test      # Unit* then IT* tests
mvn spring-boot:run       # run locally on :8080
```

## Dockerized test harness (`test/`)

The Python files in `test/` are thin `unittest` wrappers that shell out to Docker via `util.Docker.execute` (which raises `RuntimeError` with stderr on non-zero exit):

- `unit.py` → `mvn test` in `maven:3.2-jdk-8`, mounting `~/.m2` and the repo.
- `component.py` → `mvn integration-test` in the same image.
- `coveralls.py` → `mvn verify jacoco:report coveralls:report` with Travis/Coveralls env vars.

`test/test.sh <file.py>` builds a `test-container` image (Python 3.6 + Docker 1.8.3 client, `test/Dockerfile`) if missing and runs it with the host Docker socket mounted. Note the final line, `sh -c export PYTHONPATH=... ; python test/"$@"`: the unquoted `;` ends the `docker run` command in the host shell, so in practice `python test/<file>.py` executes on the **host**, not inside `test-container`. `util/Api.py` and `util/Dredd.py` (API contract testing against a `weaveworksdemos/openapi` image) are present but not used by any current test script.

## Docker image

`docker/shipping/Dockerfile` starts from `weaveworksdemos/msd-java:jre-latest`, copies the jar to `/usr/src/app/app.jar`, runs as the base image's non-root `SERVICE_USER`, adds label-schema labels from `BUILD_DATE`, `BUILD_VERSION`, `COMMIT` build args, and starts with `java.sh -jar ./app.jar --port=80`. The container therefore listens on **port 80**, while a plain `mvn spring-boot:run` uses the default 8080 (`server.port=${port:8080}`).

### scripts/build.sh

Requires `GROUP` and `COMMIT` env vars (exits 1 otherwise). It runs `mvn -DskipTests package` inside `maven:3.2-jdk-8`, copies `target/*.jar` into `docker/<repo-dir-name>/`, then builds every `docker/*/` directory as `${GROUP}/<dir>:${COMMIT}`. It uses `sudo docker` on non-macOS hosts. Note the copy target is derived from the checkout directory's name, so the checkout must be named `shipping` to match `docker/shipping/`.

### scripts/push.sh

Also requires `GROUP` and `COMMIT`. Its `push()` helper **retries `docker push` indefinitely** until it succeeds. Tagging rules (Travis variables):

- On `master` and not a PR: tag and push `master-<first 8 chars of COMMIT>`.
- When `TRAVIS_TAG` is set: push `<TRAVIS_TAG>` and `latest`.

## CI

Two CI definitions exist side by side:

- **Travis** (`.travis.yml`): runs `build.sh`, then `test.sh unit.py` and `test.sh component.py`; after success it uploads coverage with `test.sh coveralls.py`, skips pushing when `DOCKER_PASS` is absent (external PRs), otherwise logs in and runs `push.sh`.
- **GitHub Actions** (`.github/workflows/main.yml`, job `test`): on all branch/tag pushes and PRs, sets up JDK 1.8 with a cached `~/.m2`, runs `mvn -B -DskipTests package`, `mvn -q test`, `mvn integration-test`, submits Coveralls, and — only for `refs/tags/v*` or `refs/heads/master` — builds `docker/shipping/Dockerfile` from `target/` and pushes `${GROUP}/${REPO}` (`weaveworksdemos/shipping`) tagged with ref and SHA.

See also [Shipping Service Quickstart](../quickstart.md) and [Observability and Runtime Configuration](observability-and-configuration.md) for runtime settings.

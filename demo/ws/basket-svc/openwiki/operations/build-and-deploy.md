---
type: operations
title: Build, Packaging and Release
description: How the baskets service is compiled with Maven, packaged into Docker images by scripts/build.sh, and tagged and pushed by scripts/push.sh, including required environment variables and the two Dockerfiles.
tags: [build, maven, docker, release, ci, scripts]
verified:
  - by: openwiki/0.9.0
    at: 2026-11-30T12:14:35.584Z
sources:
  - id: openwiki-source-ae4e589234101312279935be
    resource: repo://docker-compose-zipkin.yml
  - id: openwiki-source-0df4bbc3ff2113d5c234d113
    resource: repo://docker/baskets/Dockerfile
  - id: openwiki-source-2355f81d7cf522f8dbdaabd4
    resource: repo://pom.xml
  - id: openwiki-source-c6de6b83c3a4b484051ea168
    resource: repo://scripts/build.sh
  - id: openwiki-source-6a88e1c03e1a7433cfd9418b
    resource: repo://scripts/push.sh
generated: { by: "claude-code", at: "2026-11-30T12:14:35.584Z" }
---

# Build, Packaging and Release

## Maven

`pom.xml` builds the jar `target/baskets.jar` (`<finalName>baskets</finalName>`)
with the Spring Boot Maven plugin on top of `spring-boot-starter-parent`
2.0.4.RELEASE, targeting Java 1.8. Notable plugins:

| Plugin | Purpose |
|---|---|
| `spring-boot-maven-plugin` | Repackages an executable fat jar |
| `maven-surefire-plugin` 2.19.1 | Runs only `**/Unit*.java` in `mvn test` |
| `maven-failsafe-plugin` 2.18.1 | Runs only `**/IT*.java` in `integration-test`/`verify` |
| `jacoco-maven-plugin` | Attaches the coverage agent (`prepare-agent`) |
| `coveralls-maven-plugin` | Uploads coverage (driven by `test/coveralls.py`) |

The test class naming convention is therefore load-bearing: a test not named
`Unit*` or `IT*` will not run. See [Testing Strategy](../testing/test-strategy.md).

Builds run inside the `maven:3.6-jdk-11` container with the host `~/.m2`
mounted as the cache, so no local JDK or Maven is needed.

## `scripts/build.sh`

Requires `GROUP` (Docker Hub org/namespace) and `COMMIT` (image tag) — it
exits with status 1 if either is unset. It then:

1. runs `mvn -q -DskipTests package` in the Maven container,
2. copies `target/*.jar` into `docker/baskets/`,
3. for every directory under `docker/`, builds image
   `${GROUP}/<dirname>:${COMMIT}` with build args `BUILD_VERSION`
   (hard-coded `0.0.2-SNAPSHOT`), `BUILD_DATE` and `COMMIT`.

On Linux it prefixes Docker commands with `sudo`; on macOS it does not.

## `scripts/push.sh`

Also requires `GROUP` and `COMMIT`. Tagging rules, driven by Travis CI
variables:

| Condition | Tags pushed |
|---|---|
| `TRAVIS_BRANCH=master` and `TRAVIS_PULL_REQUEST=false` | `master-<first 8 chars of COMMIT>` |
| `TRAVIS_TAG` set | `${TRAVIS_TAG}` and `latest` |

Each image is retagged from `${REPO}:${COMMIT}` and pushed; `push()` retries
`docker push` in an unbounded loop until it succeeds.

## Docker images

- **`docker/baskets/Dockerfile`** (used by `build.sh`) is based on
  `acmedemo/msd-java:jre-latest`, runs as `${SERVICE_USER}`, adds
  label-schema labels from the build args, and starts the app with
  `/usr/local/bin/java.sh -jar ./app.jar --port=80`.
- **Root `Dockerfile`** is a simpler alternative based on
  `java:openjdk-8-alpine` that copies `target/*.jar` and runs
  `java -Djava.security.egd=file:/dev/urandom -jar ./app.jar --port=80`.

Both override the default port 8081 to listen on 80.

## Local run with Zipkin

`docker-compose-zipkin.yml` starts `acmedemo/baskets` (host port 8081 → 80)
alongside `openzipkin/zipkin` (9411), with `ZIPKIN_ENABLED=true` and
`ZIPKIN_HOST=zipkin`. Containers run read-only with all capabilities dropped
except those needed, and a `noexec` tmpfs on `/tmp`. The compose file does not
start MongoDB; a reachable `baskets-db` host (or `--db=` override) is still
required. See [Configuration and Observability](configuration-and-observability.md).

## Related pages

- [Configuration and Observability](configuration-and-observability.md)
- [Testing Strategy](../testing/test-strategy.md)

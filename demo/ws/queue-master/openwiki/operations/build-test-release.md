---
type: operations guide
title: Build, test, and release
description: How queue-master is compiled with Maven inside Docker, how unit (Unit*) and integration (IT*) tests are split and run, and how CI builds and publishes the weaveworksdemos/queue-master image.
tags: [build, testing, ci, docker, maven, release]
verified:
  - by: openwiki/0.9.0
    at: 2026-12-01T12:29:48.485Z
sources:
  - id: openwiki-source-ee3ea3bd39689f7e4f5dc7c6
    resource: repo://.github/workflows/main.yml
  - id: openwiki-source-d33510cfe9f20b4f0635943a
    resource: repo://docker/queue-master/Dockerfile
  - id: openwiki-source-2355f81d7cf522f8dbdaabd4
    resource: repo://pom.xml
  - id: openwiki-source-c6de6b83c3a4b484051ea168
    resource: repo://scripts/build.sh
  - id: openwiki-source-6a88e1c03e1a7433cfd9418b
    resource: repo://scripts/push.sh
  - id: openwiki-source-c6ccf39295c08a311331aedd
    resource: repo://test/component.py
  - id: openwiki-source-4e0e1bd1a9776842b23f2e9c
    resource: repo://test/unit.py
generated: { by: "claude-code", at: "2026-12-01T12:29:48.485Z" }
---

# Build, test, and release

All build and test steps run Maven inside the `maven:3.2-jdk-8` Docker image, so you only need Docker and Bash on the host. The scripts expect the environment variables `GROUP` (for example `weaveworksdemos`) and `COMMIT`.

## Maven build

`pom.xml` produces `target/queue-master.jar` with `spring-boot-maven-plugin`. The test plugins split tests by **class-name prefix**:

| Plugin | Includes | Excludes | Phase |
|---|---|---|---|
| `maven-surefire-plugin` 2.19.1 | `**/Unit*.java` | `**/IT*.java` | `test` |
| `maven-failsafe-plugin` 2.18.1 | `**/IT*.java` | `**/Unit*.java` | `integration-test` / `verify` |

The prefix decides whether a test runs at all. A test class named anything other than `Unit*` or `IT*` is silently skipped. `jacoco-maven-plugin` attaches its agent for coverage. `coveralls-maven-plugin` uploads reports when CI calls it explicitly.

### Existing tests

- `UnitPojo` (surefire) checks the `Shipment` payload's structure and its id-based equality. See [Shipping task consumer](../messaging/shipping-task-consumer.md).
- `ITHealthCheckController` (failsafe) starts the full Spring context with `@SpringBootTest` and asserts that `/health` returns two entries. See [Health and metrics endpoints](../operations/health-and-metrics.md).

## Scripts

### `scripts/build.sh`

1. Fails if `GROUP` or `COMMIT` is unset.
2. Runs `mvn -DskipTests package` in `maven:3.2-jdk-8`, mounting `~/.m2` and the repository. On Linux it calls `sudo docker`; on macOS it calls plain `docker`.
3. Copies `target/*.jar` into `docker/<basename of repo dir>/`. The clone directory must therefore be named `queue-master` for the jar to land in `docker/queue-master/`.
4. Builds every `docker/*/` directory as `${GROUP}/<dir>:${COMMIT}`.

The image comes from `docker/queue-master/Dockerfile`: it is based on `weaveworksdemos/msd-java:jre-latest` and runs `java.sh -jar ./app.jar --port=80`. The root `Dockerfile` (`java:openjdk-8-alpine`, with a non-root `myuser` user and `cap_net_bind_service` so it can bind to port 80) is an alternative image. The scripts do not use it.

### `scripts/push.sh` (Travis)

- On `master`, for non-PR builds, tags and pushes `${GROUP}/queue-master:master-<first 8 chars of COMMIT>`.
- When `TRAVIS_TAG` is set, pushes both `<tag>` and `latest`.
- Retries `docker push` until it succeeds.

## Test harness (`test/`)

`./test/test.sh <file.py>` builds a `test-container` image if one does not exist yet. That image is `test/Dockerfile`: Python 3.6 with a Docker 1.8.3 client and `requests`. `test.sh` mounts the host Docker socket and the repository, then runs the named Python test:

| Script | What it runs |
|---|---|
| `unit.py` | `mvn test` in `maven:3.2-jdk-8` (surefire → `Unit*`) |
| `component.py` | `mvn integration-test` (failsafe → `IT*`) |
| `coveralls.py` | `mvn verify jacoco:report coveralls:report` with Travis env vars and `COVERALLS_TOKEN` |

Each Python test calls `test/util/Docker.py`'s `execute`, which raises `RuntimeError` with stderr when the command exits non-zero, so a Maven failure fails the test. `test/util/Api.py` and `test/util/Dredd.py` are shared demo helpers that no test here uses.

Quirk: in `test.sh` the final line `sh -c export PYTHONPATH=... ; python test/"$@"` has an unquoted `;`, so the host shell splits it. In practice `python test/<file>` may run on the host rather than inside `test-container`. Check this before relying on the container's Python environment.

## CI pipelines

**GitHub Actions** (`.github/workflows/main.yml`, triggered on pushes and PRs to any branch) runs these steps on JDK 8:

1. `./scripts/build.sh`
2. `./test/test.sh unit.py`
3. `./test/test.sh component.py`
4. Coveralls upload: only when the PR head repository is this repository.
5. Docker Hub push of `weaveworksdemos/queue-master` from `docker/queue-master/`: only for `refs/heads/master` or tags starting with `v`. Images are tagged by ref and by SHA.

**Travis** (`.travis.yml`) runs the same build, unit and component steps. After a successful build it runs `coveralls.py` and `scripts/push.sh`, and skips the push when `DOCKER_PASS` is missing (builds from external PRs).

## Running locally

```bash
GROUP=weaveworksdemos COMMIT=test ./scripts/build.sh
./test/test.sh unit.py
./test/test.sh component.py
```

To run the jar directly: `java -jar target/queue-master.jar --port=8080`. Without a reachable `rabbitmq` host, the listener cannot connect, and `/health` reports the RabbitMQ entry as `err`.

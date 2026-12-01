---
type: testing
title: Test Strategy
description: How fulfil-worker's Java unit and integration tests are split by naming convention, what they cover, and how the Python/Docker harness in test/ runs them in CI with coverage reporting.
tags: [testing, maven, surefire, failsafe, jacoco, coveralls, docker]
verified:
  - by: openwiki/0.9.0
    at: 2026-11-30T12:14:35.284Z
sources:
  - id: openwiki-source-2355f81d7cf522f8dbdaabd4
    resource: repo://pom.xml
  - id: openwiki-source-7e0f69a1e3108910dccc4536
    resource: repo://src/test/java/works/acme/lamps/dispatch/entities/UnitPojo.java
  - id: openwiki-source-782e8242ffd93b236a200ea3
    resource: repo://src/test/java/works/acme/lamps/fulfilworker/controllers/ITHealthCheckController.java
  - id: openwiki-source-c6ccf39295c08a311331aedd
    resource: repo://test/component.py
  - id: openwiki-source-24dce26ecc22d66bb4d356ca
    resource: repo://test/coveralls.py
  - id: openwiki-source-1b85da12fdbe40dbfd2c2804
    resource: repo://test/Dockerfile
  - id: openwiki-source-fc9a7636d2bb0d1810b13cf4
    resource: repo://test/test.sh
  - id: openwiki-source-4e0e1bd1a9776842b23f2e9c
    resource: repo://test/unit.py
  - id: openwiki-source-2e8e7fa05a441ed4a60c2942
    resource: repo://test/util/Docker.py
generated: { by: "claude-code", at: "2026-11-30T12:14:35.284Z" }
---

# Test Strategy

## Naming convention drives the split

`pom.xml` separates tests purely by class-name prefix:

| Phase | Plugin | Includes | Excludes |
|---|---|---|---|
| `mvn test` | `maven-surefire-plugin` 2.19.1 | `**/Unit*.java` | `**/IT*.java` |
| `mvn integration-test` / `verify` | `maven-failsafe-plugin` 2.18.1 | `**/IT*.java` | `**/Unit*.java` |

A test class whose name starts with neither prefix (e.g. `FooTest`) is **not run by either plugin**. JaCoCo's `prepare-agent` is bound for coverage collection, and `coveralls-maven-plugin` uploads reports.

## Java tests

### `UnitPojo` (unit)

`src/test/java/works/acme/lamps/dispatch/entities/UnitPojo.java` uses OpenPojo against the `works.acme.lamps.dispatch.entities` package (filtering out classes containing `Unit`):

- `ensureExpectedPojoCount` asserts exactly **1** POJO class (`Shipment`). Adding or removing an entity in that package fails this test until `EXPECTED_CLASS_COUNT` is updated — an intentional tripwire.
- `testPojoStructureAndBehavior` requires getters and setters for every field, no non-final statics, no field shadowing, and no public non-static-final fields.
- `testEquals` / `testHashcode` pin `Shipment`'s id-only equality semantics.

### `ITHealthCheckController` (integration)

`src/test/java/.../controllers/ITHealthCheckController.java` boots the full application with `@SpringBootTest` and calls `HealthCheckController.getHealth()` directly, asserting two entries. Booting the context also starts the RabbitMQ listener container; the test does not assert the broker status, so it can pass without a broker as long as context startup succeeds. See [Health Check and Prometheus Metrics](../operations/health-and-metrics.md).

Nothing tests message consumption, `DispatchTaskHandler`, `DockerSpawner`, or the Prometheus metric writer.

## Python/Docker CI harness (`test/`)

`test/test.sh <script.py>` is the entrypoint used by CI:

1. Builds a `test-container` image from `test/Dockerfile` (Python 3.6 alpine + Docker 1.8.3 client + `requests`) if absent.
2. Runs it with the repo mounted at the same path, forwarding `COVERALLS_TOKEN` and Travis variables, and executes `python test/<script>` with `test/` on `PYTHONPATH`. It mounts `/var/run/docker.lamp` rather than the conventional `/var/run/docker.sock`, so the inner Docker client may not reach the host daemon unless that path exists.

Each script is a single `unittest` case that runs Maven inside `maven:3.2-jdk-8` via `util.Docker.execute` (which raises `RuntimeError` with stderr on non-zero exit):

| Script | Maven goals |
|---|---|
| `test/unit.py` | `mvn test` (Unit*) |
| `test/component.py` | `mvn integration-test` (IT*) |
| `test/coveralls.py` | `mvn verify jacoco:report coveralls:report` with Coveralls/Travis parameters from env |

`coveralls.py` concatenates `os.getenv(...)` results, so it fails with a `TypeError` if any of `COVERALLS_TOKEN`, `TRAVIS_JOB_ID`, `TRAVIS_BRANCH`, `TRAVIS_PULL_REQUEST`, `TRAVIS` is unset.

`test/util/Api.py` and `test/util/Dredd.py` (an OpenAPI/Dredd runner linking a Mongo container) are shared helpers not used by any script in this repository.

## Running locally

- Unit tests: `mvn test`
- Integration tests: `mvn verify` (best with a reachable RabbitMQ at `spring.rabbitmq.host`)
- Through the harness: `test/test.sh unit.py`

Release packaging skips tests (`-DskipTests`); see [Build, Packaging and Release](../operations/build-and-release.md).

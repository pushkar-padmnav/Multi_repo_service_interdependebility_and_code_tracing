---
type: testing
title: Testing Strategy
description: How dispatch tests are organised — Unit* tests via Surefire, IT* Spring Boot tests via Failsafe with a mocked RabbitTemplate, the Python/Docker CI harness, and JaCoCo/Coveralls coverage.
tags: [testing, junit, maven, coverage, ci]
verified:
  - by: openwiki/0.9.0
    at: 2026-11-30T12:14:35.306Z
sources:
  - id: openwiki-source-2355f81d7cf522f8dbdaabd4
    resource: repo://pom.xml
  - id: openwiki-source-f4db8bd600e007d4459707e7
    resource: repo://src/test/java/works/acme/lamps/dispatch/controllers/ITDispatchController.java
  - id: openwiki-source-7e0f69a1e3108910dccc4536
    resource: repo://src/test/java/works/acme/lamps/dispatch/entities/UnitPojo.java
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
generated: { by: "claude-code", at: "2026-11-30T12:14:35.306Z" }
---

# Testing Strategy

## Naming convention drives which Maven phase runs a test

`pom.xml` splits tests by class-name prefix:

| Prefix | Plugin | Maven goal | Example |
| --- | --- | --- | --- |
| `Unit*` | `maven-surefire-plugin` 2.19.1 | `mvn test` | `UnitPojo` |
| `IT*` | `maven-failsafe-plugin` 2.18.1 | `mvn integration-test` / `verify` | `ITDispatchController` |

A new test class that does not start with `Unit` or `IT` will **not** run.
`jacoco-maven-plugin` attaches its agent (`prepare-agent`) to collect coverage.

## Unit tests — `UnitPojo`

Located in the `entities` package; uses OpenPojo to validate every class in
`works.acme.lamps.dispatch.entities` (excluding names containing `Unit`):

- `ensureExpectedPojoCount` — asserts exactly **2** entity classes. Adding or
  removing an entity requires bumping `EXPECTED_CLASS_COUNT`.
- `testPojoStructureAndBehavior` — getters/setters exist and work, static fields
  are final, no field shadowing, no public non-static-final fields.
- `testEquals` / `testHashcode` — `Shipment` equality and hash code depend only on `id`.
- `testString` — `toString` / construction smoke checks.

## Integration tests — `ITDispatchController`

`@RunWith(SpringRunner)` + `@SpringBootTest` boots the full application context
but replaces `RabbitTemplate` with a Mockito `@MockBean`, so **no RabbitMQ broker
is needed**. Tests call controller methods directly (not over HTTP):

- `getShipment`, `getShipmentById` — placeholder GETs return non-null.
- `newShipment` — `postDispatch` calls `convertAndSend` exactly once and returns
  an equal shipment.
- `getHealthCheck` — `/health` returns two entries.
- `doNotCrashWhenNoQueue` — `convertAndSend` throws `AmqpException`; the
  controller still returns the shipment.

These encode the controller contract described in [HTTP API](../api/http-endpoints.md).

## Running tests

Locally with Maven (JDK 8):

```bash
mvn test               # Unit* only
mvn verify             # Unit* + IT*
```

### CI harness (`test/`)

`test/test.sh <script.py>` builds (once) a `test-container` image from
`test/Dockerfile` (Python 3.6 + Docker 1.8.3 client + `requests`), then runs
`python test/<script.py>` inside it with the repo mounted and Travis/Coveralls
environment variables forwarded. Each script uses `util.Docker.execute`, which
shells out and raises `RuntimeError` with stderr on a non-zero exit, to launch
`maven:3.2-jdk-8`:

| Script | Maven command |
| --- | --- |
| `unit.py` | `mvn test` |
| `component.py` | `mvn integration-test` |
| `coveralls.py` | `mvn verify jacoco:report coveralls:report` with `COVERALLS_TOKEN` and Travis job metadata |

`coveralls.py` reads `COVERALLS_TOKEN`, `TRAVIS_JOB_ID`, `TRAVIS_BRANCH`,
`TRAVIS_PULL_REQUEST`, and `TRAVIS` from the environment; if any is unset the
string concatenation fails before Maven starts.

`test/util/Api.py` and `test/util/Dredd.py` (API contract testing against an
`acmedemo/openapi` image with Mongo links) are shared helpers not used by this
repository's scripts.

## Gaps

- No test exercises real HTTP routing, JSON (de)serialisation, the metrics
  interceptor, or a real broker.
- The Docker build script skips tests (`-DskipTests`), so tests run only in the
  separate CI jobs; see [Build, Container Image, and Release](../operations/build-and-release.md).

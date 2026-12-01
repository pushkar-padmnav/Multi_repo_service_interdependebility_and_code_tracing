---
type: testing
title: Testing Strategy
description: How the baskets service is tested — JUnit unit tests with in-memory DAO fakes, embedded-Mongo repository integration tests split by Unit*/IT* naming, and the Python/Docker harness that runs Maven, coverage, and Dredd contract tests against a running container.
tags: [testing, junit, integration-tests, dredd, docker, coverage]
verified:
  - by: openwiki/0.9.0
    at: 2026-11-30T12:14:35.584Z
sources:
  - id: openwiki-source-3b8966d4cef96738b47d7809
    resource: repo://api-spec/hooks.js
  - id: openwiki-source-2355f81d7cf522f8dbdaabd4
    resource: repo://pom.xml
  - id: openwiki-source-a691d80871d310d3c826adf6
    resource: repo://src/test/java/works/acme/lamps/basket/controllers/UnitBasketsController.java
  - id: openwiki-source-54e0fa30ab96be67f5bfd2a7
    resource: repo://src/test/java/works/acme/lamps/basket/controllers/UnitItemsController.java
  - id: openwiki-source-c6ccf39295c08a311331aedd
    resource: repo://test/component.py
  - id: openwiki-source-6a3773a6831b1c3d005f24fa
    resource: repo://test/container.py
  - id: openwiki-source-24dce26ecc22d66bb4d356ca
    resource: repo://test/coveralls.py
  - id: openwiki-source-fc9a7636d2bb0d1810b13cf4
    resource: repo://test/test.sh
  - id: openwiki-source-2e8e7fa05a441ed4a60c2942
    resource: repo://test/util/Docker.py
  - id: openwiki-source-e3ecbf5943d51162691b18d1
    resource: repo://test/util/Dredd.py
generated: { by: "claude-code", at: "2026-11-30T12:14:35.584Z" }
---

# Testing Strategy

Tests come in three tiers, all driven through Docker so no local JDK is needed.

| Tier | Where | Runner | What it exercises |
|---|---|---|---|
| Unit | `src/test/java/**/Unit*.java` | Surefire (`mvn test`) | Domain classes and controllers against in-memory fakes |
| Integration | `src/test/java/**/IT*.java` | Failsafe (`mvn integration-test`/`verify`) | Spring Data repositories against embedded MongoDB |
| Container / contract | `test/container.py` + `api-spec/` | Python + Dredd | The built Docker image against the Swagger spec |

## Naming is the selector

`pom.xml` configures Surefire to include only `**/Unit*.java` and Failsafe to
include only `**/IT*.java`. A test class with any other name (for example
`BasketResourceTest`) is silently skipped by both. Follow the prefix
convention when adding tests.

## Unit tests

- **Domain tests** (`UnitBasketResource`, `UnitBasketContentsResource`,
  `UnitItemResource`, `UnitFoundItem`, `UnitFirstResultOrDefault`) construct
  objects directly with `BasketDAO.Fake`, `ItemDAO.Fake` or
  `Resource.BasketFake`. They pin behaviours such as implicit basket creation,
  destroy-on-missing leaving the store empty, and merge appending items. See
  [Resource and Contents Abstractions](../architecture/resource-abstraction.md).
- **Controller tests** (`UnitBasketsController`, `UnitItemsController`) use
  `SpringJUnit4ClassRunner` with a nested `@Configuration` that declares the
  real controllers plus `BasketDAO.Fake` and `ItemDAO.Fake` beans. They call
  controller methods directly (no MockMvc), so they verify business behaviour —
  add, increment-on-duplicate, remove, set quantity, merge, delete — but not
  HTTP routing, status codes or JSON serialization. Tests within a class share
  one Spring context and therefore one fake store; each test uses a distinct
  `customerId` to avoid interference.
- `UnitHealthCheckController` injects a Mockito mock `MongoTemplate` and checks
  that two health entries are returned.

The fakes diverge from Mongo (no id assignment, `save` returning the previous
map value, by-reference storage); see
[MongoDB Persistence and Entities](../architecture/persistence.md#dao-layer-and-fakes).

## Integration tests

`ITBasketRepository` and `ITItemRepository` boot Spring with
`@EnableAutoConfiguration` and autowire the real repositories. The
`de.flapdoodle.embed.mongo` test dependency starts an embedded MongoDB, so no
external database is required. Each test clears the collection in `@Before`.

## Python/Docker harness (`test/`)

`test/test.sh <script.py> [args]` builds a `test-container` image (Python 3.6
with a Docker client) if missing, then runs `python test/<script>` inside it
with the repository mounted and CI variables (`COVERALLS_TOKEN`,
`TRAVIS_*`, `TAG`, `COMMIT`) passed through.

| Script | Action |
|---|---|
| `unit.py` | `mvn -q test` in `maven:3.6-jdk-11` (unit tier) |
| `component.py` | `mvn integration-test` (unit + integration tiers) |
| `coveralls.py` | `mvn verify jacoco:report coveralls:report` with Travis/Coveralls parameters |
| `container.py` | Contract test of the built image (below) |

`util/Docker.execute` returns stdout but does not check the process exit
code, so `unit.py`, `component.py` and `coveralls.py` report success even when
Maven fails; read the printed output, or run Maven directly, to know the real
result.

### Container contract test

`container.py` requires the `COMMIT` environment variable and:

1. starts a `mongo` container with hostname `baskets-db`,
2. starts `acmedemo/baskets:${COMMIT}` linked to it,
3. polls `http://<container-ip>:80/baskets/` for up to ~30 s,
4. runs the `acmedemo/openapi:snapshot` Dredd image against
   `api-spec/baskets.json` with `api-spec/hooks.js`, passing
   `MONGO_ENDPOINT=mongodb://baskets-db:27017/data`,
5. passes only if Dredd's output contains `0 failing` and `0 errors`.

The `--tag` argument is parsed but the image under test is always selected by
`COMMIT`.

### Dredd hooks and fixtures

`api-spec/hooks.js` connects to Mongo before the run and, **before every
transaction**, drops the database and reinserts fixed fixtures: baskets
(including one for customer `579f21ae98684924944651bf` referencing item
documents), an item `819e1fbf-8b7e-4f6d-811f-693534916a8b`, and
customer/address/card documents shared with the wider demo. It sets the POST
item body explicitly and skips the PATCH transaction (whose documented `200`
differs from the implemented `202`). See [REST API Endpoints](../api/rest-endpoints.md).

## Running tests locally

```bash
mvn test                       # unit tier
mvn verify                     # unit + integration (embedded Mongo)
GROUP=acmedemo COMMIT=dev scripts/build.sh
COMMIT=dev test/test.sh container.py   # contract test against the built image
```

## Related pages

- [Build, Packaging and Release](../operations/build-and-deploy.md)
- [REST API Endpoints](../api/rest-endpoints.md)

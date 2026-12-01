---
type: testing
title: Testing Strategy
description: The carts service's test layers — Java Unit* tests with in-memory DAO fakes, IT* repository tests on embedded MongoDB, and the Dockerized Python harness that runs Maven, container-level Dredd contract tests against api-spec/carts.json, and Coveralls reporting.
tags: [testing, junit, integration-tests, dredd, contract-testing, docker]
verified:
  - by: openwiki/0.9.0
    at: 2026-12-01T12:31:12.377Z
sources:
  - id: openwiki-source-3b8966d4cef96738b47d7809
    resource: repo://api-spec/hooks.js
  - id: openwiki-source-2355f81d7cf522f8dbdaabd4
    resource: repo://pom.xml
  - id: openwiki-source-148e0fbfcc7fdc980249df1f
    resource: repo://src/test/java/works/weave/socks/cart/controllers/UnitCartsController.java
  - id: openwiki-source-bad94d0f810fbb504a322fbd
    resource: repo://src/test/java/works/weave/socks/cart/controllers/UnitHealthCheckController.java
  - id: openwiki-source-dffaf181ab7f5b6293cd6980
    resource: repo://src/test/java/works/weave/socks/cart/controllers/UnitItemsController.java
  - id: openwiki-source-e672010a041cf560f0c16f7c
    resource: repo://src/test/java/works/weave/socks/cart/repositories/ITCartRepository.java
  - id: openwiki-source-6a3773a6831b1c3d005f24fa
    resource: repo://test/container.py
  - id: openwiki-source-fc9a7636d2bb0d1810b13cf4
    resource: repo://test/test.sh
  - id: openwiki-source-e3ecbf5943d51162691b18d1
    resource: repo://test/util/Dredd.py
generated: { by: "claude-code", at: "2026-12-01T12:31:12.377Z" }
---

# Testing Strategy

Tests are split by **class-name prefix**, which the Maven plugins use to decide what runs
when (`pom.xml`):

| Layer | Naming | Runner | Backing store | Command |
|---|---|---|---|---|
| Unit | `Unit*.java` | surefire (`mvn test`) | `CartDAO.Fake` / `ItemDAO.Fake`, Mockito | `mvn test` |
| Integration | `IT*.java` | failsafe (`integration-test`, `verify`) | Embedded MongoDB (flapdoodle) | `mvn integration-test` |
| Container / contract | `test/container.py` | Python `unittest` + Dredd | Real `mongo` container | `COMMIT=<tag> ./test/test.sh container.py` |

## Unit tests (`src/test/java/**/Unit*.java`)

- **Resource layer** — `UnitCartResource`, `UnitCartContentsResource`, `UnitItemResource`,
  `UnitFoundItem`, `UnitFirstResultOrDefault` construct resources directly over the DAO
  fakes. They pin lazy cart creation, destroy-on-empty, item add/delete by `itemId`,
  quantity merge, and merge producing the union of two carts' lines. See
  [Cart and Item Resource Model](../domain/cart-and-item-resources.md).
- **Controllers** — `UnitCartsController` and `UnitItemsController` use
  `SpringJUnit4ClassRunner` with a nested `@Configuration` that registers real
  `CartsController`/`ItemsController` beans and the `Fake` DAOs, so controller logic runs
  without HTTP or MongoDB. They cover get/delete/merge of carts, add, add-twice
  (quantity becomes 2), remove, and `PATCH`-style quantity update.
- **Health** — `UnitHealthCheckController` supplies a Mockito-mocked `MongoTemplate` and
  checks the response contains two health entries.

Because `CartDAO.Fake` keys carts by `customerId`, unit tests cannot observe behaviors
that depend on multiple carts per customer or on DBRef resolution.

## Integration tests (`IT*.java`)

`ITCartRepository` and `ITItemRepository` use `SpringRunner` with
`@EnableAutoConfiguration`; with `de.flapdoodle.embed.mongo` on the test classpath, Spring
Boot starts an embedded MongoDB. Each test wipes the repository in `@Before`, then checks
save/count and `findByCustomerId`. See [MongoDB Persistence](../architecture/persistence.md).

## Dockerized Python harness (`test/`)

`test/test.sh <script>` builds (once) a `test-container` image from `test/Dockerfile`
(Python 3.6 + Docker client + `requests`) and runs `python test/<script>` inside it with
the host Docker socket mounted and the repo mounted at the same path. CI variables
(`COMMIT`, `TAG`, `TRAVIS_*`, `COVERALLS_TOKEN`) are passed through.

| Script | What it does |
|---|---|
| `unit.py` | Runs `mvn -q test` in `maven:3.6-jdk-11` |
| `component.py` | Runs `mvn integration-test` in `maven:3.6-jdk-11` |
| `coveralls.py` | Runs `mvn verify jacoco:report coveralls:report` with Travis/Coveralls parameters |
| `container.py` | Starts `mongo` (host `carts-db`) and `weaveworksdemos/carts:$COMMIT`, waits up to ~30 s for `/carts/` to respond, then runs Dredd |

Helpers in `test/util/`: `Docker.py` (shelling out to `docker`), `Api.py`
(`noResponse` readiness probe), `Dredd.py` (runs the `weaveworksdemos/openapi:snapshot`
image).

### Dredd contract test

`Dredd.test_against_endpoint("carts", "http://carts/", …)` mounts `api-spec/` and
validates the running container against `api-spec/carts.json` using `api-spec/hooks.js`.
`container.py` passes when the output contains `0 failing` and `0 errors`.

`hooks.js`:

- connects to Mongo via `MONGO_ENDPOINT` (default `mongodb://localhost:32769/data`);
- **before every transaction** drops the database and re-inserts fixture documents for
  `customer`, `card`, `address`, `cart` (two carts, one referencing items via DBRef) and
  `item`;
- sets a JSON body for `POST /carts/{customerId}/items`;
- skips the `PATCH /carts/{customerId}/items` transaction (the spec's 200 response does not
  match the controller's 202).

Neither GitHub Actions nor Travis invokes this harness (see
[Build, Packaging, and Release](../operations/build-and-deploy.md)); it is run manually.
The contract covered is described in [REST API Endpoints](../api/rest-endpoints.md).

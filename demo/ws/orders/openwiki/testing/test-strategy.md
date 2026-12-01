---
type: testing
title: Test Strategy
description: The layers of testing for the orders service — OpenPojo unit tests, the Maven surefire/failsafe split, the Dockerised Python harness, Flask mocks of user/cart/payment/shipping, and Dredd contract tests against the OpenAPI spec.
tags: [testing, dredd, openpojo, docker, maven, mocks]
verified:
  - by: openwiki/0.9.0
    at: 2026-12-01T12:29:11.012Z
sources:
  - id: openwiki-source-3b8966d4cef96738b47d7809
    resource: repo://api-spec/hooks.js
  - id: openwiki-source-2355f81d7cf522f8dbdaabd4
    resource: repo://pom.xml
  - id: openwiki-source-2f6b942d9dc1f38b4a27695d
    resource: repo://src/test/java/works/weave/socks/orders/entities/UnitPojo.java
  - id: openwiki-source-6a3773a6831b1c3d005f24fa
    resource: repo://test/container.py
  - id: openwiki-source-4078a031798332d0893769cb
    resource: repo://test/json-server/server.py
  - id: openwiki-source-fc9a7636d2bb0d1810b13cf4
    resource: repo://test/test.sh
  - id: openwiki-source-e3ecbf5943d51162691b18d1
    resource: repo://test/util/Dredd.py
generated: { by: "claude-code", at: "2026-12-01T12:29:11.012Z" }
---

# Test Strategy

Testing is layered from cheap JVM checks to a full container-level contract test. There are **no Java tests of `OrdersController` business logic**; order-creation behaviour is exercised only by the container/Dredd stage.

## 1. JVM tests (Maven)

- **Naming convention:** surefire runs only `**/Unit*.java`; failsafe runs only `**/IT*.java` during `integration-test`/`verify`. A test class must follow one of these prefixes to run at all.
- **Current contents:** the only test is `UnitPojo`. There are no `IT*` classes, so `mvn integration-test` currently adds no extra tests beyond the unit phase.
- **`UnitPojo`** uses OpenPojo to validate every class in `works.weave.socks.orders.entities` (excluding names containing `Unit`):
  - `ensureExpectedPojoCount` asserts there are exactly **8** entity classes — adding or removing an entity requires updating `EXPECTED_CLASS_COUNT`.
  - `testPojoStructureAndBehavior` requires getters and setters for every field, exercises them, forbids non-final statics, field shadowing, and public non-static-final fields.
- Coverage is collected by JaCoCo and reported to Coveralls (`verify jacoco:report coveralls:report`).
- `de.flapdoodle.embed.mongo` is declared as a test dependency but no test uses it.

## 2. Dockerised Python harness

`test/test.sh <file.py> [args]` builds (once) a `test-container` image (Python 3.6 + Docker 1.8 client) from `test/Dockerfile`, then runs the named Python file inside it with the host Docker socket and the repo mounted, forwarding `COMMIT` and Travis/Coveralls variables.

| Script | What it runs |
|---|---|
| `unit.py` | `mvn -q test` in a `maven:3.2-jdk-8` container |
| `component.py` | `mvn integration-test` in the same Maven container |
| `coveralls.py` | `mvn verify jacoco:report coveralls:report` with CI tokens |
| `container.py` | The end-to-end contract test below |

## 3. Container contract test (`test/container.py`)

`OrdersContainerTest.setUp`:

1. Starts three instances of the `weaveworksdemos/json-server` Flask mock (built from `test/json-server/`), named `users-orders-mock`, `payment` and `shipping`. Each serves `test/json-server/server.py` on port 80.
2. Starts a `mongo` container with host name `orders-db`.
3. Starts the image `weaveworksdemos/orders:$COMMIT` linked to Mongo and the three mocks — so the default `payment`/`shipping` host names and `orders-db` Mongo host resolve without configuration.

`test_api_validated` polls `http://<ip>:80/orders` for up to ~30 s, then runs Dredd (`weaveworksdemos/openapi:snapshot`) with `api-spec/orders.json` and `api-spec/hooks.js`, passing `MONGO_ENDPOINT=mongodb://orders-db:27017/data`. The test passes only if the output contains `0 failing` and `0 errors`. All containers are removed in `tearDown`.

### Mocks (`test/json-server/server.py`)

| Route | Response |
|---|---|
| `/customers/<id>`, `/cards/<id>`, `/addresses/<id>` | Fixed HAL (`application/hal+json`) customer/card/address with `_links.self` |
| `/carts/<id>/items` | JSON list with one item: quantity 10, unitPrice 1.99 |
| `POST /paymentAuth` | `{"authorised": true}` — payment always succeeds |
| `POST /shipping` | Echoes the request body |

Because payment always authorises, the decline path of order creation is not covered by any automated test.

### Dredd hooks (`api-spec/hooks.js`)

- `beforeAll` connects to `MONGO_ENDPOINT`; `beforeEach` drops the database and re-seeds customer/card/cart/address/item fixture collections; `afterAll` drops the database.
- Before `/orders > POST` it sets a JSON body whose `customer`, `address`, `card` and `items` URLs point at `users-orders-mock:80`.
- Before `/orders > GET` it sets `User-Agent`/`Accept` headers.

## Running locally

```bash
./test/test.sh unit.py
docker build -t weaveworksdemos/json-server ./test/json-server/
COMMIT=<image tag> ./test/test.sh container.py --tag <tag>
```

See [Build and Release](../operations/build-and-release.md) for CI ordering and [Order Creation Flow](../workflows/order-creation.md) for the behaviour under test.

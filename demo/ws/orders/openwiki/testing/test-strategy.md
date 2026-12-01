---
type: testing
title: Testing strategy
description: Test layers for the orders service — Maven Unit*/IT* conventions, the OpenPojo entity test, Docker-driven Python runners, and Dredd contract tests against api-spec/orders.json with Flask mocks for user, billing and dispatch.
tags: [testing, maven, dredd, contract-testing, docker, openpojo]
verified:
  - by: openwiki/0.9.0
    at: 2026-11-30T12:14:35.144Z
sources:
  - id: openwiki-source-3b8966d4cef96738b47d7809
    resource: repo://api-spec/hooks.js
  - id: openwiki-source-2355f81d7cf522f8dbdaabd4
    resource: repo://pom.xml
  - id: openwiki-source-6a3773a6831b1c3d005f24fa
    resource: repo://test/container.py
  - id: openwiki-source-24dce26ecc22d66bb4d356ca
    resource: repo://test/coveralls.py
  - id: openwiki-source-4078a031798332d0893769cb
    resource: repo://test/json-server/server.py
  - id: openwiki-source-fc9a7636d2bb0d1810b13cf4
    resource: repo://test/test.sh
  - id: openwiki-source-e3ecbf5943d51162691b18d1
    resource: repo://test/util/Dredd.py
generated: { by: "claude-code", at: "2026-11-30T12:14:35.144Z" }
---

# Testing strategy

Testing is layered; each layer is driven by a Python `unittest` file under `test/` that shells
out to Docker, so a local Docker daemon is the main prerequisite.

## Runner: `test/test.sh`

`test/test.sh <file.py> [args]` builds a `test-container` image (Python 3.6 + Docker client +
`requests`, from `test/Dockerfile`) if missing, then runs `python test/<file.py>` inside it
with the repository mounted at the same path and the Docker socket mounted so the tests can
start sibling containers. Travis/Coveralls variables (`COVERALLS_TOKEN`, `TRAVIS_*`, `COMMIT`)
are forwarded. On non-macOS hosts it uses `sudo docker`.

> The socket mount is written as `/var/run/docker.lamp`; the real Docker socket is
> `/var/run/docker.sock`, so this path likely needs correcting before the runner works.

## Layer 1 — Java unit tests (`test/unit.py`)

Runs `mvn -q test` in `maven:3.2-jdk-8`. Surefire is configured to include only
`**/Unit*.java` and exclude `**/IT*.java`, so test classes must follow the `Unit` prefix to
run.

The only Java test is `UnitPojo` (OpenPojo). It:

- asserts the `works.acme.lamps.orders.entities` package contains exactly **8** classes
  (excluding names containing `Unit`) — update `EXPECTED_CLASS_COUNT` when adding/removing an
  entity;
- validates every entity has getters and setters for all fields, getters/setters behave, static
  fields are final, no field shadowing, and no public non-static-final fields.

There are no unit tests for `OrdersController`, `AsyncGetService` or configuration classes.
`de.flapdoodle.embed.mongo` is declared as a test dependency but no test uses it.

## Layer 2 — integration phase (`test/component.py`)

Runs `mvn integration-test`. Failsafe includes only `**/IT*.java`; there are currently no
`IT*` classes, so this layer effectively re-runs the unit phase and packaging.

## Layer 3 — container contract test (`test/container.py`)

The end-to-end check of the built image (`acmedemo/orders:$COMMIT`; `COMMIT` must be set):

1. Starts three `acmedemo/json-server` containers named `users-orders-mock`, `billing` and
   `dispatch`, each serving `test/json-server/server.py` (Flask) on port 80.
2. Starts a `mongo` container with hostname `orders-db`.
3. Starts the orders container linked to all of them — container names `billing` and
   `dispatch` match the default URIs `http://billing/billingAuth` and
   `http://dispatch/dispatch`, so no `domain` override is needed.
4. Polls `http://<ip>:80/orders` for up to 30 s.
5. Runs Dredd (`acmedemo/openapi:snapshot`) against `api-spec/orders.json` with
   `api-spec/hooks.js`, and asserts the output contains `0 failing` and `0 errors`.

### Dredd hooks (`api-spec/hooks.js`)

- `beforeAll` connects to `MONGO_ENDPOINT` (the container test passes
  `mongodb://orders-db:27017/data`).
- `beforeEach` drops the database and reseeds `customer`, `card`, `basket`, `address` and `item`
  collections (fixtures shared with sibling services; the orders flow itself fetches data over
  HTTP from the mock).
- `before("/orders > POST")` replaces the request body with links into
  `users-orders-mock` (customer, address, card, basket items).
- `before("/orders > GET")` sets curl-like `User-Agent`/`Accept` headers.
- `afterAll` drops the database.

The mock's `/billingAuth` always authorises, so the contract test only exercises the happy path
of [order placement](../workflows/order-placement.md); billing declines, timeouts and invalid
requests are untested.

## Coverage (`test/coveralls.py`)

Runs `mvn verify jacoco:report coveralls:report` with Coveralls/Travis parameters. JaCoCo's
`prepare-agent` is bound in `pom.xml`.

## Quick reference

| Goal | Command |
| --- | --- |
| Java unit tests locally | `mvn test` |
| Unit tests in Docker | `test/test.sh unit.py` |
| Contract test of an image | `COMMIT=<tag> test/test.sh container.py` |

Related: [Order data model and persistence](../concepts/order-data-model.md),
[Quickstart](../quickstart.md).

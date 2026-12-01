---
type: testing
title: Testing Strategy
description: What the user service's tests cover — package unit tests with a fake DB backend, MongoDB tests against an mgo dbtest server, users model tests, coverage profiling — plus the container smoke test and the Swagger/Dredd contract test run by make dockertest.
tags: [testing, go-test, mongodb, dredd, coverage, ci]
verified:
  - by: openwiki/0.9.0
    at: 2026-12-01T12:26:31.481Z
sources:
  - id: openwiki-source-fe65b5d2e55aacd8ffc41b7c
    resource: repo://api/endpoints_test.go
  - id: openwiki-source-fe44584001737b13eb67bd43
    resource: repo://api/middlewares_test.go
  - id: openwiki-source-85ab9080a3ac21fb8cff1ec0
    resource: repo://api/service_test.go
  - id: openwiki-source-8947ae42349f28e17025f442
    resource: repo://db/db_test.go
  - id: openwiki-source-2225763710bca53388e835f4
    resource: repo://db/mongodb/mongodb_test.go
  - id: openwiki-source-012f2c78e3b1446dfc35803f
    resource: repo://Makefile
  - id: openwiki-source-6b0f40232acd4ef3e83bb908
    resource: repo://scripts/testcontainer.sh
generated: { by: "claude-code", at: "2026-12-01T12:26:31.481Z" }
---

# Testing Strategy

Tests are standard `go test` packages plus two Docker-based integration checks.
CI runs all of them (see
[Configuration, Build and Deployment](../operations/configuration-and-deployment.md)).

## Running

| Command | What it does |
| --- | --- |
| `glide novendor \| xargs go test -v` | All unit tests (what CI runs directly). Needs a local `mongod` binary for `db/mongodb`. |
| `make test` | Same, inside the `Dockerfile-test` image (`mongo:3` + Go 1.7 + glide). |
| `make coverprofile` | Per-package `-covermode=count` profiles for root, `db`, `db/mongodb`, `api`, `users`, merged by `gover` into `cover.profile` (uploaded to Coveralls in CI). |
| `make dockertest` | Builds and runs the seeded DB and dev service, then the smoke test and OpenAPI contract test, then removes the containers. |

## Unit tests by package

### `users`

The most complete coverage: `New()` initialises empty slices, `Validate()`
reports the first missing required field in order (first name, last name,
username, password), `MaskCC`/`MaskCCs` keep only the last four characters, and
`AddLinks` builds `http://<domain>/addresses|cards/<id>` (tests set the
package-level `domain` directly).

### `db`

`db/db_test.go` defines a `fake` backend whose every method returns
`ErrFakeError`. Tests exercise the registry (`Init` with no selection, `Set`
with unknown/known names, `Register` overwriting duplicates) and verify that
each facade function forwards the backend's error. Tests mutate package
globals (`database`, `DBTypes`), so they depend on running in file order.

### `db/mongodb`

Uses `gopkg.in/mgo.v2/dbtest.DBServer` rooted at `/tmp`, which launches a real
throwaway `mongod`; `TestMain` creates the indexes and wipes/stops the server
afterwards. Covered behavior:

- `Init` with no host configured fails with `no reachable servers`;
- ObjectId wrapper helpers (`New`, `AddUserIDs`, `AddID`);
- `CreateUser` succeeds once and the second insert of the same username fails
  with a duplicate-key error (verifying the unique index);
- `GetUserByName` and `GetUser` round-trip, and an unknown name errors;
- `getURL` includes credentials and the `users` database;
- `Ping`.

Address/card creation, attribute loading and `Delete` have no direct tests
(`TestGetUserAttributes` is empty).

### `api`

Only `calculatePassHash` is meaningfully tested — against the salts and hashes
of the seeded demo accounts, which doubles as a check that the seed data
(`docker/user-db/scripts/customer-insert.js`) matches the hashing scheme.
`TestLogin`, `TestRegister`, `TestLoginMiddleWare` and the endpoint tests are
empty placeholders ("needs actual tests"); transport decoding and error mapping
are untested at unit level.

## Integration checks (`make dockertest`)

1. **Container smoke test** — `scripts/testcontainer.sh` waits 10s and requires
   `GET http://localhost:8084/customers` to return HTTP 200 from the dev
   container linked to the seeded test DB.
2. **Contract test** — the `weaveworksdemos/openapi` image (Dredd) replays
   `apispec/user.json` against `http://user-dev:8084/` with `apispec/hooks.js`.
   The hooks skip `GET /login` (it needs Basic Auth) and supply JSON bodies for
   `POST /register`, `/addresses` and `/cards`. Delete and health routes are not
   in the spec and so are not contract-tested. Example ids in the spec refer to
   the seeded fixtures. See [HTTP API](../api/http-api.md).

## Adding tests

- Service/endpoint tests can register the `fake` pattern (or a richer in-memory
  `db.Database`) via `db.Register` and set the selection before `db.Init()`,
  since the service always uses the global `db.DefaultDb`.
- MongoDB behavior tests should follow the `TestServer.Session()` pattern and
  rely on `TestMain` for cleanup.

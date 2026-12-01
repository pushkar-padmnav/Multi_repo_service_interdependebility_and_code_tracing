---
type: testing
title: Testing Strategy
description: How the user service is tested — package unit tests with a fake database, MongoDB integration tests against a throwaway mongod, the Dockerised test runner, a container smoke test and a Swagger contract test — and where coverage is thin.
tags: [testing, unit-tests, integration-tests, mongodb, contract-tests]
verified:
  - by: openwiki/0.9.0
    at: 2026-11-30T12:14:35.982Z
sources:
  - id: openwiki-source-fe65b5d2e55aacd8ffc41b7c
    resource: repo://api/endpoints_test.go
  - id: openwiki-source-fe44584001737b13eb67bd43
    resource: repo://api/middlewares_test.go
  - id: openwiki-source-85ab9080a3ac21fb8cff1ec0
    resource: repo://api/service_test.go
  - id: openwiki-source-dcdba712279d44513584a9f1
    resource: repo://apispec/hooks.js
  - id: openwiki-source-8947ae42349f28e17025f442
    resource: repo://db/db_test.go
  - id: openwiki-source-2225763710bca53388e835f4
    resource: repo://db/mongodb/mongodb_test.go
  - id: openwiki-source-3ee64d5a86d039f3af8b8267
    resource: repo://Dockerfile-test
  - id: openwiki-source-012f2c78e3b1446dfc35803f
    resource: repo://Makefile
  - id: openwiki-source-6b0f40232acd4ef3e83bb908
    resource: repo://scripts/testcontainer.sh
generated: { by: "claude-code", at: "2026-11-30T12:14:35.982Z" }
---

# Testing Strategy

Tests are standard `go test` packages plus Docker-driven end-to-end checks
orchestrated by the `Makefile` (see
[Configuration, Build and Deployment](../operations/build-and-deploy.md)).

## Running tests

- **`make test`** — builds `Dockerfile-test` (a `mongo:3` image with Go 1.7 and
  glide installed) and runs `glide novendor | xargs go test -v` inside it. The
  MongoDB tests need a local `mongod` binary, which is why this image is based
  on MongoDB rather than Go.
- **`make cover`** / **`make coverprofile`** — run tests locally with coverage;
  `coverprofile` produces per-package profiles and merges them with `gover`
  into `cover.profile`. These need `mongod` on the host `PATH` for
  `db/mongodb`.
- **`make dockertest`** — the end-to-end path (below).

## Unit and integration tests by package

### `users`

Pure unit tests: `New` initialises empty slices, `Validate` reports the first
missing field in order, `MaskCC`/`MaskCCs` keep only the last four characters,
and `AddLinks` produces `http://<domain>/addresses|cards/<id>` (tests set the
package-level `domain` directly). See
[Domain Model and HATEOAS Links](../concepts/domain-model-and-hateoas.md).

### `db`

`db/db_test.go` defines a `fake` `Database` whose methods mostly return
`ErrFakeError`, registers it, and checks that the facade forwards calls and
errors, that `Set` fails for unregistered names, that `Register` overwrites
duplicate names, and that `GetUserAttributes` adds links to returned addresses.
Tests share package globals (`database`, `DBTypes`, `DefaultDb`) and rely on
running in file order.

### `db/mongodb`

`TestMain` starts a disposable MongoDB using `mgo.v2/dbtest.DBServer` (data in
`/tmp`), ensures indexes, runs the tests, then wipes and stops the server.
Covered behaviour includes:

- `Init` against the unconfigured host fails with `no reachable servers`;
- wrapper ID handling (`New`, `AddUserIDs`, `AddID`);
- `CreateUser` succeeds once and a second insert of the same username fails
  with a duplicate-key error (the unique index);
- `GetUserByName` found / not found, `GetUser` by the created ID;
- `getURL` formatting with credentials, and `Ping`.

`TestGetUser` depends on `TestCreate` having populated the shared `TestUser`'s
ID, so these tests are order-dependent. `TestGetUserAttributes` is an empty
placeholder. See [Persistence Layer and MongoDB Backend](../architecture/persistence.md).

### `api`

Only `TestCalculatePassHash` makes assertions: it pins the salted SHA-1 hashes
that match the seeded demo users. `TestLogin`, `TestRegister`,
`TestLoginMiddleWare` and the endpoint tests in `endpoints_test.go` are empty
stubs (the file is marked "needs actual tests"). Endpoint shaping, decoders and
error encoding described in [HTTP API and Request Flow](../architecture/http-api.md)
are therefore untested at unit level.

## End-to-end checks (`make dockertest`)

1. `dockerruntest` builds the seeded `user-db` test image and the dev image,
   and starts them linked with the service on port 8084.
2. `scripts/testcontainer.sh` waits 10 s and fails unless
   `GET http://localhost:8084/customers` returns **200** — a smoke test that
   also proves the DB connection and seed data work.
3. An `acmedemo/openapi` container runs the Swagger spec
   `apispec/user.json` against `http://user-dev:8084/` with
   `apispec/hooks.js`, which skips `GET /login` (it requires Basic auth) and
   supplies JSON bodies for `POST /register`, `/addresses` and `/cards`.
4. `cleandocker` removes all containers.

`make mockservice` separately runs a json-server mock from `apispec/mock.json`
for consumers that want a fake user service.

## Adding tests

- Logic that only touches the `db` facade can be tested by registering a fake
  `Database` and setting `database` before `db.Init()` / `db.Set()`.
- MongoDB behaviour should go in `db/mongodb` using the shared `TestServer`
  session pattern (`TestMongo.Session = TestServer.Session()`, deferred close).
- The api package currently has no service or HTTP-level harness; a fake
  `Database` plus `httptest` against `MakeHTTPHandler` would be the natural seam.

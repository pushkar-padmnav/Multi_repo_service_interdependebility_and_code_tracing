---
type: operations
title: Configuration, Build and Deployment
description: Runtime flags and environment variables for the user service, the Docker images (dev, test, release, seeded user-db), docker-compose setups, Makefile targets, and the CI pipelines that test and push images.
tags: [operations, configuration, docker, docker-compose, ci, makefile]
verified:
  - by: openwiki/0.9.0
    at: 2026-12-01T12:26:31.481Z
sources:
  - id: openwiki-source-351da25ea7acacd549aafec8
    resource: repo://.github/workflows/main.yaml
  - id: openwiki-source-312f0ef83610d66e15668538
    resource: repo://db/db.go
  - id: openwiki-source-9e8f951d31b9f7b2d96c1e15
    resource: repo://db/mongodb/mongodb.go
  - id: openwiki-source-b79fbbd921df689b4bbdc82f
    resource: repo://docker-compose.yml
  - id: openwiki-source-a520034d6fed69fc44366fe1
    resource: repo://docker/user/Dockerfile-release
  - id: openwiki-source-bb1ebe868e35e9e500714501
    resource: repo://Dockerfile
  - id: openwiki-source-012f2c78e3b1446dfc35803f
    resource: repo://Makefile
  - id: openwiki-source-6a88e1c03e1a7433cfd9418b
    resource: repo://scripts/push.sh
generated: { by: "claude-code", at: "2026-12-01T12:26:31.481Z" }
---

# Configuration, Build and Deployment

The project is a GOPATH-era Go service (import path
`github.com/microservices-demo/user`) whose dependencies are pinned with
**glide** (`glide.yaml`/`glide.lock`, vendored into `vendor/`). Builds and CI
target Go 1.7. The README marks the repository as **DEPRECATED**.

## Runtime configuration

All configuration is via Go `flag`s, most defaulting to an environment
variable. Flags are declared in `init()` of several packages and parsed once in
`main`.

| Flag | Env default | Default | Declared in | Purpose |
| --- | --- | --- | --- | --- |
| `-port` | — | `8084` | `main.go` | HTTP listen port |
| `-zipkin` | `ZIPKIN` | empty (tracing disabled) | `main.go` | Zipkin collector URL, e.g. `http://zipkin:9411/api/v1/spans` |
| `-database` | `USER_DATABASE` | empty | `db/db.go` | Name of registered backend; only `mongodb` exists |
| `-mongo-host` | `MONGO_HOST` | empty | `db/mongodb/mongodb.go` | `host[:port]` of MongoDB |
| `-mongo-user` | `MONGO_USER` | empty | `db/mongodb/mongodb.go` | Optional MongoDB user |
| `-mongo-password` | `MONGO_PASS` | empty | `db/mongodb/mongodb.go` | Password for `-mongo-user` |
| `-link-domain` | `HATEAOS` | empty | `users/links.go` | Host used in HAL `_links` |

Consequences:

- If `-database` is empty, startup aborts with `No DB selected`; any other DB
  init failure is retried forever (see
  [Service Layering](../architecture/service-layering.md)).
- The MongoDB URL is `mongodb://[user:pass@]<host>/users`; credentials are added
  only when `-mongo-user` is set, and the connection uses a 5s dial timeout.
- The images set `USER_DATABASE=mongodb` and `HATEAOS=user`, so links render as
  `http://user/customers/...`.

## Docker images

| File | Purpose |
| --- | --- |
| `docker/user/Dockerfile-release` | Multi-stage production image: builds a static binary (`CGO_ENABLED=0`) on `golang:1.7-alpine`, copies it to `alpine:3.4`, runs as non-root `myuser` (uid 10001) with `CMD ["/user", "-port=8080"]`; sets `MONGO_HOST=user-db`. Exposes 8080. |
| `Dockerfile` (root) | Dev image: `go install` inside `golang:1.7-alpine`, listens on the default 8084, `MONGO_HOST=mytestdb:27017`. Used by `make dockerdev` and by docker-compose `build: .`. |
| `Dockerfile-test` | `mongo:3` base with Go 1.7 and glide installed, so unit tests that start a local `mongod` can run (`make test`). |
| `docker/user-db/Dockerfile` | `mongo:3` image pre-seeded at build time with the `users` database (see [Database and MongoDB](../persistence/database-and-mongodb.md)). |

## docker-compose

- `docker-compose.yml` runs `user` (built from the root dev Dockerfile) and
  `user-db`, with hardened containers (`read_only`, `cap_drop: all`). It
  publishes `8080:80` for `user`, but the dev image listens on 8084, so the
  published port does not reach the service as written; the README's
  `curl http://localhost:8080/health` therefore needs a port adjustment.
- `docker-compose-zipkin.yml` adds a Zipkin server (9411), sets
  `ZIPKIN=http://zipkin:9411/api/v1/spans`, publishes `8084:8084`, and runs a
  `zipkinseed` container that hits `/health`, `/customers`, one customer and
  `/cards` after 10s to generate traces.

## Makefile targets

- `deps` / `pre`: install glide and vendor dependencies.
- `test`: build `Dockerfile-test` and run `go test -v` over non-vendor packages
  inside it. `cover` / `coverprofile`: coverage per package, merged with
  `gover` into `cover.profile`.
- `dockerdev`, `dockertestdb`, `dockerruntest`: build and run the dev service
  linked to the seeded DB on port 8084.
- `dockertest`: run the container smoke test and the OpenAPI contract test, then
  `cleandocker` (see [Testing Strategy](../testing/test-strategy.md)).
- `docker` / `dockerlocal`: build the release image.
- `dockertravisbuild`: build `weaveworksdemos/user:$TAG` and
  `weaveworksdemos/user-db:$TAG` and, when `DOCKER_PASS` is set, log in and run
  `scripts/push.sh`.
- `mockservice`: run `clue/json-server` with `apispec/mock.json`.

The README's `make build` has no corresponding target.

## CI and image publishing

- **GitHub Actions** (`.github/workflows/main.yaml`) checks the repo out into a
  GOPATH layout, installs deps and MongoDB 3.6, runs unit tests, the coverage
  profile and `make dockertest`, submits to Coveralls, and pushes
  `weaveworksdemos/user` and the user-db image only for `v*` tags or `master`.
- **Travis** (`.travis.yml`, legacy) runs `make test`, `coverprofile`,
  `dockertest`, then `dockertravisbuild`.
- `scripts/push.sh` (requires `GROUP` and `COMMIT`) tags every image under
  `docker/*/` and pushes `master-<sha8>` on master builds, or `<tag>` and
  `latest` on tagged builds, retrying `docker push` until it succeeds.

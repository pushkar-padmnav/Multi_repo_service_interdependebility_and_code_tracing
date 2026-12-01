---
type: operations
title: Configuration, Build and Deployment
description: Runtime flags and environment variables for the user service, glide-based dependency management, the dev/test/release Dockerfiles, the seeded user-db image, docker-compose stacks, Makefile targets, and the CI image push script.
tags: [operations, configuration, docker, build, deployment, ci]
verified:
  - by: openwiki/0.9.0
    at: 2026-11-30T12:14:35.982Z
sources:
  - id: openwiki-source-ae4e589234101312279935be
    resource: repo://docker-compose-zipkin.yml
  - id: openwiki-source-b79fbbd921df689b4bbdc82f
    resource: repo://docker-compose.yml
  - id: openwiki-source-a520034d6fed69fc44366fe1
    resource: repo://docker/user/Dockerfile-release
  - id: openwiki-source-bb1ebe868e35e9e500714501
    resource: repo://Dockerfile
  - id: openwiki-source-86551eb0759f081e69f454e0
    resource: repo://glide.yaml
  - id: openwiki-source-29b4b6da030f0cb9e2e31279
    resource: repo://main.go
  - id: openwiki-source-012f2c78e3b1446dfc35803f
    resource: repo://Makefile
  - id: openwiki-source-6a88e1c03e1a7433cfd9418b
    resource: repo://scripts/push.sh
generated: { by: "claude-code", at: "2026-11-30T12:14:35.982Z" }
---

# Configuration, Build and Deployment

## Runtime configuration

All configuration is via Go flags whose defaults come from environment
variables. Flags are declared in `init()` functions across packages and parsed
once in `main`.

| Flag | Env default | Declared in | Purpose |
| --- | --- | --- | --- |
| `-port` | `8084` (literal) | `main.go` | HTTP listen port |
| `-zipkin` | `ZIPKIN` | `main.go` | Zipkin collector URL; empty disables tracing |
| `-database` | `USER_DATABASE` | `db/db.go` | Registered backend name; must be `mongodb` |
| `-mongo-host` | `MONGO_HOST` | `db/mongodb/mongodb.go` | `host[:port]` |
| `-mongo-user` | `MONGO_USER` | `db/mongodb/mongodb.go` | optional credentials |
| `-mongo-password` | `MONGO_PASS` | `db/mongodb/mongodb.go` | |
| `-link-domain` | `HATEAOS` | `users/links.go` | host used in HATEOAS links |

If `USER_DATABASE`/`-database` is unset the service exits at startup; if MongoDB
is unreachable it keeps retrying and does not open its port (see
[Service Architecture and Startup](../architecture/overview.md)).

## Dependencies

Dependencies are pinned with **glide** (`glide.yaml`, `glide.lock`) into
`vendor/`: go-kit v0.4.0, gorilla/mux, opentracing-go, zipkin-go-opentracing,
Prometheus client, mgo.v2, and `github.com/acmecorp/common/middleware` for HTTP
instrumentation. `make deps` installs glide and runs `glide install`;
`make rm-deps` deletes `vendor/`. All Dockerfiles use the Go 1.7 toolchain.

## Images

| File | Image / use | Notes |
| --- | --- | --- |
| `Dockerfile` | dev image (`make dockerdev`, and the compose `build`) | `golang:1.7-alpine`, `go install`, entrypoint `user`, port 8084; sets `USER_DATABASE=mongodb`, `HATEAOS=user`, `MONGO_HOST=mytestdb:27017` |
| `Dockerfile-test` | test image (`make test`) | `mongo:3` base with Go installed, so MongoDB-backed tests can run inside |
| `docker/user/Dockerfile-release` | release image `acmedemo/user` (`make docker`) | multi-stage: static `CGO_ENABLED=0` build, then `alpine:3.4`; runs as non-root `myuser` (uid 10001); `CMD /user -port=8080`; `MONGO_HOST=user-db`, `USER_DATABASE=mongodb`, `HATEAOS=user` |
| `docker/user-db/Dockerfile` | `acmedemo/user-db` | `mongo:3` pre-seeded with demo data at build time (see [Persistence Layer and MongoDB Backend](../architecture/persistence.md)) |

Note that the release image listens on **8080** while the dev image and the
binary default listen on **8084**.

## Compose stacks

- `docker-compose.yml` builds `user` from the root (dev) `Dockerfile` plus
  `user-db`, with dropped capabilities and read-only root filesystems. It maps
  host `8080` to container port `80`, which does not match the port the dev
  image listens on (8084), so the service is not reachable through that mapping
  without adjusting it.
- `docker-compose-zipkin.yml` adds a Zipkin server (`9411`), sets
  `ZIPKIN=http://zipkin:9411/api/v1/spans`, maps `8084:8084`, and includes a
  `zipkinseed` container that issues a few GETs after 10 s to generate traces.
  See [Logging, Metrics and Tracing](observability.md).

## Makefile targets

| Target | Effect |
| --- | --- |
| `docker` (default) / `dockerlocal` | build the release image |
| `test` | build `Dockerfile-test` and run `go test -v` over non-vendor packages in it |
| `cover`, `coverprofile` | coverage locally (`coverprofile` merges per-package profiles with `gover` into `cover.profile`) |
| `dockerdev`, `dockertestdb`, `dockerruntest` | build dev and seeded DB images and run them linked, exposing 8084 |
| `dockertest` | `dockerruntest` + container smoke test + OpenAPI contract test, then cleanup |
| `mockservice` | json-server mock from `apispec/mock.json` |
| `dockertravisbuild` | build `user` and `user-db` images tagged `$TRAVIS_COMMIT`; push if `DOCKER_PASS` is set |
| `cleandocker`, `clean` | remove containers / build output and `vendor/` |

Testing targets are described in [Testing Strategy](../testing/testing-strategy.md).

## Publishing (`scripts/push.sh`)

Requires `GROUP` and `COMMIT`. For every directory under `docker/` (`user`,
`user-db`) it tags `$GROUP/<dir>:$COMMIT` and pushes, retrying a failed
`docker push` indefinitely:

- on `master` (non-PR) builds: tag `master-<first 8 chars of COMMIT>`;
- on a Git tag: push both the tag and `latest`.

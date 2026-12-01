---
type: operations
title: Build, Deployment, and Observability
description: Runtime flags and defaults, Docker images and compose setups (including Zipkin), build scripts, CI pipelines and image publishing, and the logging, Prometheus metrics, tracing and health-check facilities of the catalogue service.
tags: [operations, docker, ci, configuration, observability, prometheus, zipkin]
verified:
  - by: openwiki/0.9.0
    at: 2026-12-01T12:32:57.290Z
sources:
  - id: openwiki-source-ee3ea3bd39689f7e4f5dc7c6
    resource: repo://.github/workflows/main.yml
  - id: openwiki-source-28c75502134f6cf8f836bf77
    resource: repo://cloudbuild.yaml
  - id: openwiki-source-05fe2555aec9a2f415ca48cb
    resource: repo://cmd/cataloguesvc/main.go
  - id: openwiki-source-ae4e589234101312279935be
    resource: repo://docker-compose-zipkin.yml
  - id: openwiki-source-b79fbbd921df689b4bbdc82f
    resource: repo://docker-compose.yml
  - id: openwiki-source-b613f541631d0581255419e6
    resource: repo://docker/catalogue/Dockerfile
  - id: openwiki-source-012f2c78e3b1446dfc35803f
    resource: repo://Makefile
  - id: openwiki-source-23775c3de52f3ab95a13cb8b
    resource: repo://README.md
  - id: openwiki-source-c6de6b83c3a4b484051ea168
    resource: repo://scripts/build.sh
generated: { by: "claude-code", at: "2026-12-01T12:32:57.290Z" }
---

# Build, Deployment, and Observability

## Runtime configuration

The binary (`cmd/cataloguesvc`) is configured only through command-line flags;
the one environment variable read is `ZIPKIN`, used as the default for
`-zipkin`.

| Flag | Default | Purpose |
| --- | --- | --- |
| `-port` | `80` | HTTP listen port (binds `:<port>`). |
| `-images` | `./images/` | Directory served under `/catalogue/images/`. |
| `-DSN` | `catalogue_user:default_password@tcp(catalogue-db:3306)/socksdb` | MySQL data source name. |
| `-zipkin` | `$ZIPKIN` | Zipkin collector URL; empty disables tracing. |

On startup `main.go` prints image-directory diagnostics to stderr (the raw and
absolute `-images` path, the working directory, and a file listing) to help
debug missing images in containers. A failed initial DB ping is logged but does
not prevent startup — the service will start and answer `/health` with a
`catalogue-db` status of `err` until MySQL is reachable.

The default DSN hard-codes demo credentials that match the `catalogue-db` seed
script (see [Catalogue Database and Query Behavior](../data/catalogue-database.md)).
Override `-DSN` for any non-demo deployment.

## Container images

### `weaveworksdemos/catalogue` (`docker/catalogue/Dockerfile`)

A two-stage build:

1. `golang:1.7` stage copies the source to
   `/go/src/github.com/microservices-demo/catalogue`, installs `gvt`, runs
   `gvt restore` (dependencies are pinned in `vendor/manifest`), and builds a
   static binary (`CGO_ENABLED=0`) to `/app`.
2. `alpine:3.4` runtime stage creates an unprivileged `myuser` (UID/GID 10001),
   copies `/app` and `images/` to `/images/`, `chown`s them, and runs as that
   user.

The image's command is `/app -port=8080` and it `EXPOSE`s 8080. Because the
working directory is `/`, the default `-images` value resolves to `/images/`.
Label-schema labels record `BUILD_DATE`, `BUILD_VERSION`, and `COMMIT` build args.

### `weaveworksdemos/catalogue-db` (`docker/catalogue-db/Dockerfile`)

`mysql:5.7` with `dump.sql` copied into `/docker-entrypoint-initdb.d/`. It needs
`MYSQL_DATABASE=socksdb` and either `MYSQL_ROOT_PASSWORD` or
`MYSQL_ALLOW_EMPTY_PASSWORD` at run time.

## Local deployment with Docker Compose

`docker-compose.yml` defines `catalogue` and `catalogue-db`. The `catalogue`
service is hardened: `cap_drop: all` (adding back only `NET_BIND_SERVICE` so it
can bind port 80), `read_only: true`, and `restart: always`. The service finds
the database through the `catalogue-db` hostname used in the default DSN.

`docker-compose-zipkin.yml` adds:

- `ZIPKIN=http://zipkin:9411/api/v1/spans` on the catalogue container;
- an `openzipkin/zipkin` container published on port 9411;
- a one-shot `zipkinseed` Alpine container that sleeps 10 s, then `wget`s
  `/health`, `/catalogue`, `/catalogue/size`, and `/tags` to generate traces.

### Port mismatch to be aware of

The compose files publish `8080:80` and the seed/test clients call the
container on port 80, but the image's `CMD` starts the binary with
`-port=8080`. With the current Dockerfile the server listens on 8080 inside the
container, so those port-80 mappings do not reach it. When running the image,
either publish container port 8080 or override the command (e.g. `-port=80`).

## Build scripts and Makefile

- `scripts/build.sh` (requires `GROUP` and `COMMIT` env vars) copies `docker/`,
  `images/`, `cmd/`, the root `*.go` files and `vendor/manifest` into a
  temporary `build/` directory, builds `${GROUP}/catalogue:${COMMIT}` and
  `${GROUP}/catalogue-db:${COMMIT}`, then deletes `build/`. `BUILD_VERSION` is
  fixed at `0.0.2-SNAPSHOT`.
- `make test` (the default target) runs `build.sh` with
  `GROUP=weaveworksdemos COMMIT=test`, then the unit and container test suites
  (see [Testing Strategy](../testing/testing-strategy.md)).
- `make release` builds `weaveworksdemos/catalogue` from the Dockerfile.
- `make dockertravisbuild` and the README's `scripts/push.sh` refer to a `build`
  target, `Dockerfile-release`, and `scripts/push.sh` that do not exist in the
  repository; they are leftovers from older tooling.

## CI and publishing

Three pipeline definitions exist; the README still says Travis, but the project
is marked deprecated.

- **GitHub Actions** (`.github/workflows/main.yml`): on every push and PR,
  checks out into a GOPATH layout, sets up Go 1.7.5, restores deps with `gvt`,
  runs `build.sh`, `test.sh unit.py`, `test.sh container.py`, and uploads
  coverage to Coveralls with `goveralls`. On `master` or `v*` tags it pushes
  both images with `docker/build-push-action@v1` (tagged with ref and SHA). Both
  push steps use `repository: ${GROUP}/${REPO}` (i.e. `weaveworksdemos/catalogue`),
  so the `catalogue-db` push targets the same repository as the service image.
- **Travis** (`.travis.yml`): the equivalent legacy pipeline on Go 1.7,
  passing `--tag $TRAVIS_TAG` to the container tests, plus Coveralls and Slack
  notification.
- **Google Cloud Build** (`cloudbuild.yaml`): builds only the service image and
  pushes it to `gcr.io/sock-shop-releases/catalogue` tagged
  `$BRANCH_NAME-$SHORT_SHA`, `$COMMIT_SHA`, and `latest`, using `latest` as a
  layer cache.

## Observability

### Logging

All logs go to stderr in logfmt with `ts` (UTC) and `caller` fields. The
logging middleware emits one line per service call with method, arguments,
result size, error and duration; the service layer additionally logs raw
database errors before mapping them to sentinel errors. See
[Service Architecture and Request Flow](../architecture/service-layers.md).

### Metrics

- `http_request_duration_seconds` — a Prometheus histogram (default buckets)
  labelled `method`, `path`, `status_code`, `isWS`, recorded for every request by
  weaveworks `middleware.Instrument` using the mux router for route names.
- `/metrics` exposes it along with the Go client's default process/runtime
  collectors.

### Tracing

With `-zipkin`/`ZIPKIN` set, the service creates a Zipkin HTTP collector and an
OpenTracing tracer named `catalogue`; every endpoint gets a server span named
after its route, joined to upstream traces from HTTP headers. To build the
recorder's host address it discovers its outbound IP by "dialing" UDP
`8.8.8.8:80` (no packets are sent), and exits if that fails. The recorded port
is formatted from the flag pointer rather than its value, so the span host port
is not meaningful. Without Zipkin a no-op tracer is used.

### Health

`GET /health` reports `catalogue` and `catalogue-db` statuses with timestamps.
It always returns HTTP 200; the DB entry is `err` when a ping fails, so probes
should check the body.

### Latency demo hook

`catalogueService.List` contains `time.Sleep(0 * time.Millisecond)` with the
comment `DEMO: Change 0 to 850`, a deliberate knob for injecting latency when
demonstrating monitoring.

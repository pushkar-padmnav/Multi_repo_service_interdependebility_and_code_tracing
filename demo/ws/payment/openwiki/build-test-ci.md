---
type: "Workflow"
title: "Build, Test and CI"
description: "How the payment service's dependencies are restored, how Docker images are built and pushed, what the Go unit/component tests and Python container/Dredd tests cover, and how Travis and GitHub Actions run them."
tags: [build, testing, ci, docker, dredd]
verified:
  - by: openwiki/0.9.0
    at: 2026-12-01T12:26:30.975Z
sources:
  - id: openwiki-source-ee3ea3bd39689f7e4f5dc7c6
    resource: repo://.github/workflows/main.yml
  - id: openwiki-source-07e133cad8f4a8a6859304ef
    resource: repo://component_test.go
  - id: openwiki-source-012f2c78e3b1446dfc35803f
    resource: repo://Makefile
  - id: openwiki-source-c6de6b83c3a4b484051ea168
    resource: repo://scripts/build.sh
  - id: openwiki-source-6a88e1c03e1a7433cfd9418b
    resource: repo://scripts/push.sh
  - id: openwiki-source-6a3773a6831b1c3d005f24fa
    resource: repo://test/container.py
  - id: openwiki-source-4e0e1bd1a9776842b23f2e9c
    resource: repo://test/unit.py
  - id: openwiki-source-a6a658e4f51f4c56f3608625
    resource: repo://test/util/Api.py
  - id: openwiki-source-e3ecbf5943d51162691b18d1
    resource: repo://test/util/Dredd.py
generated: { by: "claude-code", at: "2026-12-01T12:26:30.975Z" }
---

# Build, Test and CI

The service is built for an old Go toolchain (Go 1.7) inside a `$GOPATH` layout (`$GOPATH/src/github.com/microservices-demo/payment`). Almost every step runs in Docker.

## Dependencies

Dependencies are pinned in `vendor/manifest` (a [gvt](https://github.com/FiloSottile/gvt) manifest listing import path, repository and revision). Only the manifest is committed; vendored sources are restored with:

```
go get -u github.com/FiloSottile/gvt
gvt restore
```

## Docker build (`scripts/build.sh`)

Requires `GROUP` and `COMMIT` environment variables (exits otherwise). It uses `sudo docker` on Linux and `docker` on macOS. Steps:

1. Copies `cmd/`, the root `*.go` files and `vendor/manifest` into `docker/payment/`.
2. Builds `${GROUP}/payment-dev` from `docker/payment/Dockerfile`.
3. Copies the compiled `/app` out of a temporary `payment` container.
4. Builds the release image `${GROUP}/payment:${COMMIT}` from `docker/payment/Dockerfile-release`.

The `docker/payment/` Dockerfiles are referenced by the scripts, `Makefile` and `docker-compose.yml` but are not tracked in this repository snapshot.

## Tests

`make test` (default Makefile target) runs the full sequence:

```
GROUP=weaveworksdemos COMMIT=$(COMMIT) ./scripts/build.sh
./test/test.sh unit.py
./test/test.sh container.py --tag $(COMMIT)
```

The README suggests `COMMIT=test make test`.

### Test runner (`test/test.sh`)

Builds a `test-container` image (from `test/Dockerfile`: `python:3.6-alpine` with a Docker 1.8.3 client and `requests`) if absent, then runs `python test/<script>` inside it with the Docker socket and the code directory mounted, and Travis/`GOPATH` variables passed through.

### Go tests (`test/unit.py`)

Runs `go test -v -covermode=count -coverprofile=coverage.out` in a `golang:1.7` container with `$GOPATH` mounted at `/go/`. This executes:

- `service_test.go` — unit tests of `NewAuthorisationService(...).Authorise`: amount under the limit is authorised with `"Payment authorised"`; amount over the limit is declined with `"Payment declined: amount exceeds %.2f"`; zero and negative amounts return an error.
- `component_test.go` — `TestComponent` calls `WireUp` with a decline limit of `99.99`, starts an `httptest.Server`, POSTs `{"amount": 9.99}` to `/paymentAuth` and asserts `authorised == true`. This exercises the full transport/endpoint/service stack in-process.

The generated `coverage.out` is later uploaded to Coveralls with `goveralls`.

### Container API test (`test/container.py`)

`PaymentContainerTest`:

1. Starts `weaveworksdemos/payment-dev:<tag>` (tag from `--tag`, default `latest`) running `/app -port=8080` with a random container name.
2. Polls `http://<ip>:8080/payments/` up to 30 times, one second apart, until any HTTP response is received (a 404 counts — `util/Api.noResponse` only treats connection errors as "no response").
3. Runs Dredd via `util/Dredd.py`: the `weaveworksdemos/openapi` image is linked to the service container, with `api-spec/` mounted at `/tmp/specs/`, validating `payment.json` using `hooks.js` (which injects a `{"amount": 10.00}` JSON body for `POST /paymentAuth`).
4. Passes if the output contains `0 failing` and `0 errors`, then force-removes the container.

`util/Docker.py` wraps `docker` CLI calls via `subprocess` (run, inspect IP, wait for `running` state, `rm -f`). See [HTTP API](http-api.md) for the contract Dredd checks.

## CI pipelines

Two pipeline definitions exist:

- **Travis** (`.travis.yml`): Go 1.7 with Docker; restores deps with gvt, runs `make test`, then (only when `DOCKER_PASS` is set, so not for external PRs) logs in to Docker Hub, runs `scripts/push.sh` and uploads coverage to Coveralls.
- **GitHub Actions** (`.github/workflows/main.yml`): on every push/PR, checks out into a GOPATH layout, sets up Go 1.7, restores deps, runs `scripts/build.sh`, `test/test.sh unit.py`, `test/test.sh container.py --tag $COMMIT` (with `COMMIT` = commit SHA), submits Coveralls, and on `master` or `v*` tags pushes `weaveworksdemos/payment` using `docker/build-push-action@v1` with ref and SHA tags.

## Publishing (`scripts/push.sh`)

Requires `GROUP` and `COMMIT`. For every `./docker/*/` directory it tags `${GROUP}/<dir>:${COMMIT}` and pushes, retrying `docker push` until it succeeds:

- on Travis `master` (non-PR) builds: tag `master-<first 8 chars of COMMIT>`;
- on Travis tag builds: the tag name and `latest`.

Related: [Quickstart](quickstart.md), [HTTP API](http-api.md).

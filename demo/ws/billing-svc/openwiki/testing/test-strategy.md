---
type: testing
title: Testing Strategy
description: The billing service's test layers — Go unit tests for authorisation rules, an in-process HTTP component test, and Dockerised Python harnesses that run go test and Dredd OpenAPI contract tests against a running container — and how make test drives them.
tags: [testing, go-test, dredd, docker, contract-testing, ci]
verified:
  - by: openwiki/0.9.0
    at: 2026-11-30T12:14:36.163Z
sources:
  - id: openwiki-source-3b8966d4cef96738b47d7809
    resource: repo://api-spec/hooks.js
  - id: openwiki-source-07e133cad8f4a8a6859304ef
    resource: repo://component_test.go
  - id: openwiki-source-012f2c78e3b1446dfc35803f
    resource: repo://Makefile
  - id: openwiki-source-582b7d514f988de607620090
    resource: repo://service_test.go
  - id: openwiki-source-6a3773a6831b1c3d005f24fa
    resource: repo://test/container.py
  - id: openwiki-source-fc9a7636d2bb0d1810b13cf4
    resource: repo://test/test.sh
  - id: openwiki-source-4e0e1bd1a9776842b23f2e9c
    resource: repo://test/unit.py
  - id: openwiki-source-2e8e7fa05a441ed4a60c2942
    resource: repo://test/util/Docker.py
  - id: openwiki-source-e3ecbf5943d51162691b18d1
    resource: repo://test/util/Dredd.py
generated: { by: "claude-code", at: "2026-11-30T12:14:36.163Z" }
---

# Testing Strategy

Testing is layered from pure domain logic up to a contract check against a running container image.

| Layer | Where | What it proves |
| --- | --- | --- |
| Unit | `service_test.go` | Authorisation decision rules on the bare service. |
| Component | `component_test.go` | The full `WireUp` handler stack over real HTTP. |
| Go suite in Docker | `test/unit.py` | `go test` with coverage in a pinned `golang:1.7` container. |
| Contract | `test/container.py` + `api-spec/` | The built `-dev` image satisfies the Swagger spec via Dredd. |

## Go tests

Run locally from the repository root with `go test ./...` (the code must resolve as `github.com/microservices-demo/billing`, with dependencies available on `GOPATH`/vendor).

**`service_test.go`** calls `NewAuthorisationService` directly:

- `TestAuthorise` – threshold 100, amount 10 → `{true, "Billing authorised"}`.
- `TestFailOverCertainAmount` – threshold 10, amount 100 → declined with the `"Billing declined: amount exceeds 10.00"` message.
- `TestFailIfAmountIsZero` / `TestFailIfAmountNegative` – a non-nil error is returned. They check only that `err` is a non-nil `error` (via a type assertion that fails on `nil`), not which error.

<!-- openwiki: broken internal link [/openwiki/architecture/request-pipeline.md] link "/openwiki/architecture/request-pipeline.md" is root-absolute, which no real consumer resolves against the repository root (not a coding agent reading the page, not GitHub's Markdown renderer, not a local viewer); use a path relative to this file instead. Fix the href or restore the target, then delete this comment. -->
**`component_test.go`** (`TestComponent`) builds the real handler with `WireUp(ctx, 99.99, opentracing.GlobalTracer(), "test")`, serves it with `httptest.NewServer`, POSTs `{"amount": 9.99}` to `/billingAuth`, and asserts `authorised == true`. It covers decoding, endpoint, tracing, circuit-breaker and instrumentation wiring described in [HTTP Request Pipeline](/openwiki/architecture/request-pipeline.md), but does not check error paths, `/health`, or `/metrics`. Because `HTTPLatency` is registered at package init, all tests share one Prometheus registration.

<!-- openwiki: broken internal link [/openwiki/concepts/billing-authorisation.md] link "/openwiki/concepts/billing-authorisation.md" is root-absolute, which no real consumer resolves against the repository root (not a coding agent reading the page, not GitHub's Markdown renderer, not a local viewer); use a path relative to this file instead. Fix the href or restore the target, then delete this comment. -->
The rule set under test is documented in [Billing Authorisation Rules](/openwiki/concepts/billing-authorisation.md).

## Dockerised Python harness

`make test` (the default target) runs:

<!-- openwiki: broken internal link [/openwiki/operations/runtime-and-deployment.md] link "/openwiki/operations/runtime-and-deployment.md" is root-absolute, which no real consumer resolves against the repository root (not a coding agent reading the page, not GitHub's Markdown renderer, not a local viewer); use a path relative to this file instead. Fix the href or restore the target, then delete this comment. -->
1. `GROUP=acmedemo COMMIT=$(COMMIT) ./scripts/build.sh` – builds `acmedemo/billing-dev` and the release image (see [Runtime Configuration and Deployment](/openwiki/operations/runtime-and-deployment.md));
2. `./test/test.sh unit.py`;
3. `./test/test.sh container.py --tag $(COMMIT)`.

`test/test.sh` builds a `test-container` image from `test/Dockerfile` (Python 3.6 Alpine, a Docker 1.8.3 client, and `requests`) if absent, then runs `python test/<args>` inside it with the repository mounted at the same path, `PYTHONPATH` extended to `test/`, and Travis/`TAG`/`GOPATH` variables passed through. It mounts `/var/run/docker.lamp` into the container for Docker access — not the conventional `/var/run/docker.sock` — so nested `docker` commands rely on that host path existing.

### `unit.py`

Runs `go test -v -covermode=count -coverprofile=coverage.out` inside `golang:1.7`, mounting `$GOPATH` at `/go/` and the repository at `/go/src/github.com/microservices-demo/billing`. It requires `GOPATH` in the environment and only prints the output: `Docker.execute` never inspects the exit status, so a failing `go test` does not fail this Python test.

### `container.py`

`BillingContainerTest` starts `acmedemo/billing-dev:<tag>` as `/app -port=8080` under a random container name, resolves its bridge IP, then:

1. polls `http://<ip>:8080/billings/` up to 30 times, one second apart — any HTTP response counts as "up" (the path itself is not a registered route, so a 404 suffices);
2. runs Dredd via `util.Dredd` and asserts the output contains `0 failing` and `0 errors`;
3. force-removes the container in `tearDown`.

`util.Dredd` runs the `acmedemo/openapi` image, mounting `./api-spec/` (relative to the current working directory, so tests must run from the repo root) at `/tmp/specs/`, linking the service container, and passing `billing.json` plus `hooks.js`. The hook for `/billingAuth > POST` sets `Content-Type: application/json` and a body of `{"amount": 10.00}`, which falls under the default decline threshold of 105 and therefore yields a 200 with `authorised` present.

## Gaps worth knowing

- No automated test covers error responses (always HTTP 500), `/health` content, or the decline boundary at equality.
- The Swagger spec only requires `authorised`, so Dredd would not detect changes to `message`.

## Related pages

<!-- openwiki: broken internal link [/openwiki/concepts/billing-authorisation.md] link "/openwiki/concepts/billing-authorisation.md" is root-absolute, which no real consumer resolves against the repository root (not a coding agent reading the page, not GitHub's Markdown renderer, not a local viewer); use a path relative to this file instead. Fix the href or restore the target, then delete this comment. -->
- [Billing Authorisation Rules](/openwiki/concepts/billing-authorisation.md)
<!-- openwiki: broken internal link [/openwiki/operations/runtime-and-deployment.md] link "/openwiki/operations/runtime-and-deployment.md" is root-absolute, which no real consumer resolves against the repository root (not a coding agent reading the page, not GitHub's Markdown renderer, not a local viewer); use a path relative to this file instead. Fix the href or restore the target, then delete this comment. -->
- [Runtime Configuration and Deployment](/openwiki/operations/runtime-and-deployment.md)

---
type: quickstart
title: Billing Service Quickstart
description: Orientation for the stateless Go billing microservice that authorises order totals against a configurable decline threshold — what it does, how the repository is laid out, how to run and test it, and which wiki page to read for each task.
tags: [quickstart, overview, billing, go]
verified:
  - by: openwiki/0.9.0
    at: 2026-11-30T12:14:36.163Z
sources:
  - id: openwiki-source-b2f967f8b921648528725879
    resource: repo://cmd/billingsvc/main.go
  - id: openwiki-source-7c1503621226f87f62b74fe2
    resource: repo://service.go
  - id: openwiki-source-c6de065b5d86281b2c4d916b
    resource: repo://wiring.go
generated: { by: "claude-code", at: "2026-11-30T12:14:36.163Z" }
---

# Billing Service Quickstart

`billing-svc` is a small, stateless Go microservice built on go-kit. It exposes `POST /billingAuth`, which authorises an order total if it is greater than zero and no more than a decline threshold (default 105), plus `GET /health` and Prometheus `/metrics`. Requests are traced with OpenTracing (optionally exported to Zipkin) and timed with a Prometheus histogram. There is no database or external payment provider.

## Repository layout

| Path | Role |
| --- | --- |
| `service.go` | Domain `Service` interface, authorisation rules, health, `ErrInvalidBillingAmount`. |
| `logging.go` | Logging `Middleware` around the service. |
| `endpoints.go` | go-kit endpoints with tracing spans; request/response types. |
| `transport.go` | gorilla/mux routes, circuit breakers, JSON decode/encode, error encoding. |
| `wiring.go` | `WireUp`, which assembles everything into one `http.Handler`; Prometheus histogram. |
| `cmd/billingsvc/main.go` | Binary: flags, tracer selection, HTTP server, signal handling. |
| `service_test.go`, `component_test.go` | Go unit and component tests. |
| `api-spec/` | Swagger 2.0 spec and Dredd hooks for contract tests. |
| `test/` | Dockerised Python harness (`unit.py`, `container.py`, utilities). |
| `scripts/`, `Makefile`, `docker-compose*.yml` | Image build/push and local deployment. |

## Running it

```sh
go run ./cmd/billingsvc -port 8080 -decline 105          # tracing disabled unless ZIPKIN/-zipkin is set
curl -XPOST localhost:8080/billingAuth -d '{"amount": 42}'
# {"authorised":true,"message":"Billing authorised"}
```

Startup needs a network route for a UDP probe to `8.8.8.8:80`, or it exits. `go test ./...` runs the Go tests; `make test` runs the full Docker-based pipeline (needs `COMMIT` set).

## Where to go next

| Task | Read |
| --- | --- |
<!-- openwiki: broken internal link [/openwiki/concepts/billing-authorisation.md] link "/openwiki/concepts/billing-authorisation.md" is root-absolute, which no real consumer resolves against the repository root (not a coding agent reading the page, not GitHub's Markdown renderer, not a local viewer); use a path relative to this file instead. Fix the href or restore the target, then delete this comment. -->
| Change authorisation logic, thresholds, error semantics, or the API contract | [Billing Authorisation Rules](/openwiki/concepts/billing-authorisation.md) |
<!-- openwiki: broken internal link [/openwiki/architecture/request-pipeline.md] link "/openwiki/architecture/request-pipeline.md" is root-absolute, which no real consumer resolves against the repository root (not a coding agent reading the page, not GitHub's Markdown renderer, not a local viewer); use a path relative to this file instead. Fix the href or restore the target, then delete this comment. -->
| Add an endpoint, middleware, tracing, metrics, or understand error/circuit-breaker behavior | [HTTP Request Pipeline](/openwiki/architecture/request-pipeline.md) |
<!-- openwiki: broken internal link [/openwiki/operations/runtime-and-deployment.md] link "/openwiki/operations/runtime-and-deployment.md" is root-absolute, which no real consumer resolves against the repository root (not a coding agent reading the page, not GitHub's Markdown renderer, not a local viewer); use a path relative to this file instead. Fix the href or restore the target, then delete this comment. -->
| Configure flags/Zipkin, build images, deploy with compose, or change CI push tags | [Runtime Configuration and Deployment](/openwiki/operations/runtime-and-deployment.md) |
<!-- openwiki: broken internal link [/openwiki/testing/test-strategy.md] link "/openwiki/testing/test-strategy.md" is root-absolute, which no real consumer resolves against the repository root (not a coding agent reading the page, not GitHub's Markdown renderer, not a local viewer); use a path relative to this file instead. Fix the href or restore the target, then delete this comment. -->
| Add or debug tests, Dredd contract checks, or `make test` | [Testing Strategy](/openwiki/testing/test-strategy.md) |

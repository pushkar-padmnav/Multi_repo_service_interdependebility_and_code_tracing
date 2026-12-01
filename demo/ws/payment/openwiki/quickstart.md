---
type: "Overview"
title: "Payment Service Quickstart"
description: "Entry point for the deprecated microservices-demo payment service: what it does, repository layout, configuration flags, how to build, run and test it, and where to read further."
tags: [overview, quickstart, configuration, payment]
verified:
  - by: openwiki/0.9.0
    at: 2026-12-01T12:26:30.975Z
sources:
  - id: openwiki-source-dab9b52fbf5a99d2271d05bd
    resource: repo://cmd/paymentsvc/main.go
  - id: openwiki-source-ae4e589234101312279935be
    resource: repo://docker-compose-zipkin.yml
  - id: openwiki-source-b79fbbd921df689b4bbdc82f
    resource: repo://docker-compose.yml
  - id: openwiki-source-23775c3de52f3ab95a13cb8b
    resource: repo://README.md
  - id: openwiki-source-7c1503621226f87f62b74fe2
    resource: repo://service.go
generated: { by: "claude-code", at: "2026-12-01T12:26:30.975Z" }
---

# Payment Service Quickstart

This repository is the **payment** microservice from the Weaveworks *microservices-demo* (Sock Shop). The README marks it as **deprecated**. It is a small Go/go-kit HTTP service that "authorises" a payment purely by comparing the amount with a configurable threshold — there is no card processing, storage or downstream call.

## What it does

- `POST /paymentAuth` with `{"amount": <number>}` → `{"authorised": bool, "message": string}`. Amounts up to and including the decline limit are authorised; larger amounts are declined; zero/negative/missing amounts produce an HTTP 500 error.
- `GET /health` → static `OK` health report.
- `/metrics` → Prometheus metrics.
- Optional Zipkin tracing via OpenTracing.

## Repository map

| Path | Role |
|---|---|
| `service.go` | `Service` interface, `Authorisation`/`Health` types, threshold logic |
| `logging.go` | Logging middleware around the service |
| `endpoints.go` | go-kit endpoints with tracing spans |
| `transport.go` | HTTP routes, decoding/encoding, error encoding, circuit breakers |
| `wiring.go` | `WireUp` assembles everything plus Prometheus latency instrumentation |
| `cmd/paymentsvc/main.go` | Binary entrypoint: flags, Zipkin tracer, HTTP server, signal handling |
| `api-spec/` | Swagger 2.0 spec and Dredd hooks |
| `service_test.go`, `component_test.go` | Go unit and in-process component tests |
| `test/` | Python, Docker-based test harness (unit + container/Dredd) |
| `scripts/` | Docker image build and push scripts |
| `vendor/manifest` | gvt dependency pins |
| `.travis.yml`, `.github/workflows/main.yml` | CI pipelines |

## Configuration

| Flag | Default | Notes |
|---|---|---|
| `-port` | `8080` | HTTP listen port |
| `-decline` | `105` | Payments above this amount are declined |
| `-zipkin` | `$ZIPKIN` | Zipkin collector URL; empty → no-op tracer |

`docker-compose-zipkin.yml` sets `ZIPKIN=http://zipkin:9411/api/v1/spans` and runs an `openzipkin/zipkin` container alongside the service. Both compose files run the image read-only with all capabilities dropped except `NET_BIND_SERVICE`, mapping host port `8082` to container port `80`.

## Build, run, try

```bash
# dependencies (GOPATH layout: $GOPATH/src/github.com/microservices-demo/payment)
go get -u github.com/FiloSottile/gvt && gvt restore

# native build and run
cd cmd/paymentsvc && go build -o payment && ./payment -port 8080

# try it
curl http://localhost:8080/health
curl -H "Content-Type: application/json" -X POST -d '{"amount":40}' http://localhost:8080/paymentAuth
```

Docker Compose (`docker-compose build && docker-compose up`) relies on `docker/payment/Dockerfile`, which is not tracked in this snapshot; `scripts/build.sh` likewise expects it.

Full test suite (Docker required): `COMMIT=test make test`. For a quick local check, `go test ./...` from a correctly placed GOPATH checkout runs `service_test.go` and `component_test.go`.

## Where to go next

| Task | Page |
|---|---|
| Understand layering, request flow, tracing, metrics, startup | [Architecture and Request Flow](architecture.md) |
| Call the API, understand errors, update the Swagger spec | [HTTP API](http-api.md) |
| Build images, run/extend tests, understand CI and publishing | [Build, Test and CI](build-test-ci.md) |

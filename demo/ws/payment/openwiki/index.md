---
okf_version: "0.2"
---

# Files

- [Architecture and Request Flow](architecture.md) - How the payment service is layered with go-kit (service, logging middleware, traced endpoints, HTTP transport with circuit breakers, Prometheus-instrumented wiring) and how the binary starts up.
- [Build, Test and CI](build-test-ci.md) - How the payment service's dependencies are restored, how Docker images are built and pushed, what the Go unit/component tests and Python container/Dredd tests cover, and how Travis and GitHub Actions run them.
- [HTTP API](http-api.md) - Routes exposed by the payment service (POST /paymentAuth, GET /health, /metrics), their JSON request and response shapes, validation and error behaviour, and the Swagger spec and Dredd hooks used to contract-test them.
- [Payment Service Quickstart](quickstart.md) - Entry point for the deprecated microservices-demo payment service: what it does, repository layout, configuration flags, how to build, run and test it, and where to read further.

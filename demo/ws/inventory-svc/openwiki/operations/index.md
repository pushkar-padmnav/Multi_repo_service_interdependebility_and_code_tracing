# Files

- [Build, Packaging and Deployment](build-and-deploy.md) - How the inventory service and its seeded MySQL image are built (multi-stage Docker, gvt vendoring, build.sh, Makefile, Cloud Build) and run locally with docker-compose, including runtime flags, ports, and known inconsistencies.
- [Observability: Logging, Tracing, Metrics, Health](observability.md) - The inventory service's logfmt logging and per-method logging middleware, optional Zipkin tracing through OpenTracing, the Prometheus request-latency histogram at /metrics, and /health semantics.

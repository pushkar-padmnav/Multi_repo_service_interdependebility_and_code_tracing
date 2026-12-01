# Files

- [Configuration, Build and Deployment](configuration-and-deployment.md) - Runtime flags and environment variables for the user service, the Docker images (dev, test, release, seeded user-db), docker-compose setups, Makefile targets, and the CI pipelines that test and push images.
- [Observability: Logging, Metrics, Tracing, Health](observability.md) - How the user service emits logfmt logs, Prometheus metrics (per-method service metrics and an HTTP latency histogram on /metrics), OpenTracing spans exported to Zipkin, and what the /health endpoint reports.

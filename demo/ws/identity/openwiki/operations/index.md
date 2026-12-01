# Files

- [Configuration, Build and Deployment](build-and-deploy.md) - Runtime flags and environment variables for the user service, glide-based dependency management, the dev/test/release Dockerfiles, the seeded user-db image, docker-compose stacks, Makefile targets, and the CI image push script.
- [Logging, Metrics and Tracing](observability.md) - How the user service emits logfmt logs per service call, exposes Prometheus service and HTTP metrics on /metrics, and produces OpenTracing spans sent to Zipkin when configured.

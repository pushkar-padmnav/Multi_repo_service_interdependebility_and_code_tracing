# Files

- [Build, Packaging, and Release](build-and-deploy.md) - How the carts jar and Docker image are built (Maven inside a Docker container), how images are tagged and pushed by scripts/push.sh, Travis CI, and GitHub Actions, and how to run the service locally with Zipkin.
- [Configuration and Observability](observability-and-configuration.md) - Runtime configuration of the carts service (port, MongoDB host, Zipkin settings) and its observability features — the custom /health endpoint, the Prometheus request-latency histogram and /metrics endpoint, and Sleuth/Zipkin tracing.

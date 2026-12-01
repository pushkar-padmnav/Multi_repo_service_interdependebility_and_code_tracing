# Files

- [Build, Packaging and Release](build-and-deploy.md) - How the baskets service is compiled with Maven, packaged into Docker images by scripts/build.sh, and tagged and pushed by scripts/push.sh, including required environment variables and the two Dockerfiles.
- [Configuration and Observability](configuration-and-observability.md) - Runtime configuration of the baskets service (application.properties placeholders for port, MongoDB host and Zipkin), plus its observability surfaces — Prometheus request-latency histogram, Zipkin tracing via Sleuth, and the custom /health endpoint.

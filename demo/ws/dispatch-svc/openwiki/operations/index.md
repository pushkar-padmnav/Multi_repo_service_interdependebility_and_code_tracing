# Files

- [Build, Container Image, and Release](build-and-release.md) - How the dispatch jar is built inside a Maven container, packaged into the acmedemo/dispatch Docker image, tagged and pushed by CI, and run with the hardened docker-compose Zipkin stack.
- [Metrics and Tracing](observability.md) - Prometheus /metrics export (JVM, Spring Boot public metrics, request_duration_seconds histogram), how the HTTP interceptor labels routes, and how Sleuth/Zipkin tracing is enabled.

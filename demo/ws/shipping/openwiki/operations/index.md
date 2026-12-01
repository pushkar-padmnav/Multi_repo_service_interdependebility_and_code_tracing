# Files

- [Build, Test, and Release Pipeline](build-test-release.md) - How the shipping service is built with Maven, how unit and integration tests are split between surefire and failsafe, how coverage is reported, and how Docker images are built and pushed by scripts, Travis CI, and GitHub Actions.
- [Observability and Runtime Configuration](observability-and-configuration.md) - Prometheus metrics (the /metrics servlet, JVM default exports, and the request_duration_seconds histogram recorded by HTTPMonitoringInterceptor), optional Zipkin tracing via Spring Cloud Sleuth, logging, and every application.properties setting with how to override it.

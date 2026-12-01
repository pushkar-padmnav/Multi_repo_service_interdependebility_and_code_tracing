# Files

- [Build, test, and release](build-test-release.md) - How queue-master is compiled with Maven inside Docker, how unit (Unit*) and integration (IT*) tests are split and run, and how CI builds and publishes the weaveworksdemos/queue-master image.
- [Health and metrics endpoints](health-and-metrics.md) - The custom GET /health endpoint that reports app and RabbitMQ status, and the Prometheus actuator endpoint that exposes Spring Boot metrics via a CollectorRegistry-backed MetricWriter.

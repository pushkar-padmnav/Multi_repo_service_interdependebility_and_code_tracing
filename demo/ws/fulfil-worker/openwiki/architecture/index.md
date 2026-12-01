# Files

- [Dispatch Queue Consumer](dispatch-queue-consumer.md) - How fulfil-worker connects to RabbitMQ, declares the dispatch-task queue and exchange, converts JSON messages into Shipment objects, and hands them to DispatchTaskHandler.
- [Docker Worker Spawner](docker-worker-spawner.md) - DockerSpawner launches short-lived worker containers through the docker-java client on a fixed thread pool; it is wired into the dispatch handler but currently not invoked.

# queue-master notes

Builds: ONE service — Java 8 / Spring Boot 1.4.0 RabbitMQ worker (QueueMasterApplication), deprecated. Consumes shipments; only logs them. Small HTTP ops surface. Kind: worker.

## Identity / ports
- server.port ${port:8080}; image --port=80 (repo://src/main/resources/application.properties#L1-L3, repo://docker/queue-master/Dockerfile#L1-L6).
- Hostname: not stated. Lead: front-end test compose lists queue-master.
- Image weaveworksdemos/queue-master.

## Serves: only ops — GET /health, GET /prometheus. No business endpoints.

## Messaging
- consumes: RabbitMQ queue shipping-task (non-durable), bound to topic exchange shipping-task-exchange with routing key shipping-task; message type Shipment (works.weave.socks.shipping.entities.Shipment, JSON {id,name}) (repo://.../ShippingConsumerConfiguration.java#L33-L46, RabbitMqConfiguration.java#L40-L69).
- RabbitTemplate default queue shipping-task but never publishes (used for health probe only).

## Outbound: none at runtime. DockerSpawner (dormant) would use Docker daemon, image weaveworksdemos/worker:latest, network weavedemo_backoffice, `ping rabbitmq` — not active.
## Infra: RabbitMQ host `rabbitmq` guest/guest; Docker daemon (dormant).

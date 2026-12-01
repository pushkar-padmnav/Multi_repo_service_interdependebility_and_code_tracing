# shipping notes

Builds: ONE service — Java 8 / Spring Boot 1.4.0 shipping HTTP API that enqueues shipments on RabbitMQ (deprecated). Entry ShippingServiceApplication. No persistence.

## Identity / ports
- server.port ${port:8080} (repo://src/main/resources/application.properties#L1-L9); Docker image --port=80 (repo://docker/shipping/Dockerfile).
- Hostname: not stated for itself (no compose service name / swagger host in wiki). Leads: orders posts to http://shipping[.domain]/shipping; front-end's test compose lists shipping.
- Image weaveworksdemos/shipping.

## Serves (http)
GET /shipping (stub), GET /shipping/{id} (stub), POST /shipping (201, Shipment {id,name}).
Ops: GET /health, /metrics.

## Messaging
- publishes: RabbitMQ, convertAndSend("shipping-task", shipment) -> default exchange, routing key shipping-task -> queue shipping-task (non-durable), JSON Shipment via Jackson2JsonMessageConverter (repo://.../ShippingController.java#L42-L47, RabbitMqConfiguration.java#L38-L63).
- declares topic exchange shipping-task-exchange bound with key shipping-task (not used to publish).
- Wiki says consumer is expected to be queue-master (prose only).

## Outbound HTTP: none.
## Infra: RabbitMQ host spring.rabbitmq.host=rabbitmq, guest/guest, default port; Zipkin http://${zipkin_host:zipkin}:9411/ optional.

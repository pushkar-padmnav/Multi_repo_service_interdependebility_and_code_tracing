# orders notes

Builds: ONE service — Java 8 / Spring Boot 1.4.4 order service (deprecated). Orchestrates order creation; stores CustomerOrder in MongoDB.

## Identity / ports
- port default 8082 (repo://src/main/resources/application.properties#L1-L7).
- Docker images start with --port=80 (repo://docker/orders/Dockerfile, Dockerfile.github).
- Hostname: wiki does not state a compose/k8s name for orders itself. Leads: front-end's endpoints.js uses http://orders.
- Image weaveworksdemos/orders.

## Serves (http)
POST /orders (custom, 201/406); GET /orders, GET /orders/{id} (Spring Data REST, HAL); GET /orders/search/customerId?custId=;
framework default PUT/PATCH/DELETE /orders/{id} (wiki-only, no claim line).
Ops: GET /health, GET /metrics.

## Outbound
- POST http://payment[.domain]/paymentAuth — PaymentRequest{address, card, customer, amount} (repo://.../config/OrdersConfigurationProperties.java#L7-L75). url_source config (fixed host + `domain` property).
- POST http://shipping[.domain]/shipping — Shipment{id UUID, name customerId}.
- GET runtime URLs from request body: customer, address, card (Accept application/hal+json), items (application/json). Example body: http://user/customers/{id}, http://user/addresses/{id}, http://user/cards/{id}, http://cart/carts/{id}/items (workflows/order-creation#request). NOTE: example host for items is `cart`, not `carts`.
- Optional proxy.host/proxy.port HTTP proxy for all outbound.
- http.timeout 5 s.

## Infra
- MongoDB mongodb://${db:orders-db}:27017/data.
- Zipkin http://${zipkin_host:zipkin}:9411/ when zipkin_enabled.

## Messaging: none.

## Test leads
- Container test mocks named users-orders-mock, payment, shipping (json-server on port 80) and Mongo orders-db.

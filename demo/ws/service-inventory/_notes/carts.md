# carts notes

Builds: ONE service — Java 8 / Spring Boot 2.0.4 shopping-cart REST service over MongoDB (deprecated). Entry CartApplication.

## Identity / ports
- server.port default 8081 (`port` override) (repo://src/main/resources/application.properties#L1-L10).
- Both Dockerfiles start with --port=80 -> container listens 80 (repo://Dockerfile#L6-L6, repo://docker/carts/Dockerfile#L24-L24).
- docker-compose-zipkin.yml: host 8081 -> container 80 (build-and-deploy#compose-with-tracing), no claim line.
- Hostname: Swagger spec `host carts` (api/rest-endpoints#relation-to-the-swagger-spec); Dredd tests run against `http://carts/` (testing/testing-strategy.md). Lead: front-end calls http://carts/carts.
- Image weaveworksdemos/carts.

## Serves (http)
GET /carts/{customerId}; DELETE /carts/{customerId}; GET /carts/{customerId}/merge?sessionId=;
GET /carts/{customerId}/items; GET /carts/{customerId}/items/{itemId}; POST /carts/{customerId}/items (201);
PATCH /carts/{customerId}/items (202); DELETE /carts/{customerId}/items/{itemId} (202);
/items/** Spring Data REST (ItemRepository exported).
Ops: GET /health, GET /metrics.

## Outbound: none to services. Zipkin http://zipkin:9411/ (spring.zipkin.baseUrl, zipkin_host) when enabled -> infra.
## Infra: MongoDB mongodb://carts-db:27017/data (db property overrides host). Zipkin optional.
## Messaging: none.

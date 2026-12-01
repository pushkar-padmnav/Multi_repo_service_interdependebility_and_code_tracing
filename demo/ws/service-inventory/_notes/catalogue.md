# catalogue notes

Builds: ONE service — Go/go-kit read-only product catalogue REST API over MySQL `socksdb` (deprecated). Binary cmd/cataloguesvc. Also an `catalogue-db` seeded MySQL image (infra).

## Identity / ports
- `-port` flag default 80 (repo://cmd/cataloguesvc/main.go#L45-L51).
- Docker image CMD `/app -port=8080`, EXPOSE 8080 (repo://docker/catalogue/Dockerfile#L43-L44).
- docker-compose.yml defines services `catalogue` and `catalogue-db`, publishes `8080:80` (mismatch with 8080 listener) (repo://docker-compose.yml#L18-L19).
- Container tests address `http://catalogue/` on port 80 (testing-strategy.md).
- Hostname `catalogue` = compose service name in its own docker-compose.yml (build-deploy-observability#local-deployment-with-docker-compose).
- Images weaveworksdemos/catalogue, weaveworksdemos/catalogue-db, gcr.io/sock-shop-releases/catalogue.

## Serves (all GET, http)
/catalogue (tags,sort,page,size), /catalogue/size (tags), /catalogue/{id}, /tags, /catalogue/images/... (static)
Ops: /health (prefix), /metrics.

## Outbound
- None to other services. Zipkin collector via -zipkin / ZIPKIN env (compose-zipkin: http://zipkin:9411/api/v1/spans) -> infra tracing.
- UDP dial 8.8.8.8:80 for IP discovery (no packets) — not a call.

## Infra
- MySQL 5.7 socksdb at catalogue-db:3306 (default DSN).
- Zipkin optional.

## Messaging: none.

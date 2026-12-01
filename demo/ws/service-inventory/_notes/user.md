# user notes

Builds: ONE service — Go/go-kit customer accounts service (login, register, customers, addresses, cards) over MongoDB `users` DB (deprecated). Also user-db seeded mongo:3 image (infra).

## Identity / ports
- -port default 8084 (repo://main.go#L43-L48).
- Release image CMD -port=8080, EXPOSE 8080, env USER_DATABASE=mongodb, HATEAOS=user, MONGO_HOST=user-db (repo://docker/user/Dockerfile-release).
- docker-compose.yml: services `user` (dev image, listens 8084) + `user-db`; publishes 8080:80 -> mismatch (repo://docker-compose.yml#L1-L19).
- docker-compose-zipkin.yml publishes 8084:8084.
- Hostname `user`: compose service name, HATEAOS=user link domain, Swagger host user. Dredd test hits http://user-dev:8084/ (test container).
- Images weaveworksdemos/user, weaveworksdemos/user-db.

## Serves (http, HAL+JSON)
GET /login (Basic auth), POST /register, GET /customers, /customers/{id}, /customers/{id}/{attr} (addresses|cards), GET /cards, /cards/{id}, GET /addresses, /addresses/{id}, POST /customers, POST /addresses, POST /cards, DELETE /{entity}/{id}.
Ops: GET /health (prefix), /metrics.

## Outbound: none. HAL _links built as http://<link-domain>/<collection>/<id> (HATEAOS env) — emitted, not called.
## Infra: MongoDB mongodb://[user:pass@]<MONGO_HOST>/users (user-db in image); Zipkin via -zipkin/ZIPKIN.
## Messaging: none.

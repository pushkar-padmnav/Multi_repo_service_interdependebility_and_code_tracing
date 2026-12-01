# payment notes

Builds: ONE service — Go/go-kit payment (payment) authorisation HTTP service, binary cmd/paymentsvc (deprecated). No persistence, no downstream calls.

## Identity / ports
- -port default 8080 (repo://cmd/paymentsvc/main.go#L24-L72).
- docker-compose.yml / docker-compose-zipkin.yml map host 8082 -> container 80 (repo://docker-compose.yml, repo://docker-compose-zipkin.yml); Dockerfile not tracked, so container listen port unknown -> conflict (8080 default vs 80 mapping).
- Container test runs `/app -port=8080`.
- Hostname: Swagger spec host `payment` (http-api#contract-spec-and-dredd-hooks). Leads: orders builds http://payment[.domain]/paymentAuth; front-end test compose has payment -decline=999.
- Images weaveworksdemos/payment, weaveworksdemos/payment-dev.

## Serves
POST /paymentAuth {amount} -> {authorised, message} (repo://transport.go#L22-L45).
Ops: GET /health, /metrics.

## Outbound: none (repo://service.go#L31-L60). Zipkin via -zipkin/$ZIPKIN (compose: http://zipkin:9411/api/v1/spans) -> infra.
## Messaging: none.
## Notes: container test polls /payments/ (not a route; any 404 counts).

# front-end notes

Builds: ONE service — Node.js/Express process `server.js` serving static storefront (`public/`) + JSON API proxy (README marks deprecated). Kind: web-frontend (also a BFF API).

## Identity / ports
- Listen: `PORT` env, default 8079; Dockerfile sets PORT=8079, EXPOSE 8079 (overview#configuration; claim repo://server.js#L55-L58; repo://Dockerfile).
- Makefile `server` target runs container named `front-end`, NODE_ENV=development, PORT=8080, published 8080 on network `test_default` (build-and-deploy#makefile-workflow; repo://Makefile).
- Smoke test maps host 8080 -> container 8079 (repo://test/container.sh).
- e2e tests drive `http://front-end:8080/` (testing/test-suites#end-to-end-tests) -> hostname `front-end` (dev/test container name).
- Image: weaveworksdemos/front-end; `${GROUP}/front-end:${COMMIT}`.

## Serves (http)
GET /catalogue/images* (stream), GET /catalogue* (incl /catalogue/size, /catalogue/{id}), GET /tags,
GET /cart, DELETE /cart, DELETE /cart/{id}, POST /cart, POST /cart/update,
GET /customers/{id}, GET /customers, GET /addresses, GET /cards, GET /cards/{id}, GET /card, GET /address,
POST /addresses, POST /cards, POST /customers (test only), DELETE /customers/{id}, /addresses/{id}, /cards/{id} (test only),
GET /login, POST /register, GET /orders, GET /orders/*, POST /orders. Plus static files.
Ops: GET /metrics.

## Outbound (endpoints.js; hosts bare names; --domain=<suffix> appends .<suffix>)
- catalogue: catalogueUrl http://catalogue (+req.url) ; tagsUrl http://catalogue/tags ; GET catalogueUrl/catalogue/{id} for price lookup.
- carts: cartsUrl http://carts/carts: GET/POST/PATCH /{custId}/items, DELETE /{custId}, DELETE /{custId}/items/{id}, GET /{custId}/merge?sessionId=
- orders: ordersUrl http://orders: GET /orders/search/customerId?sort=date&custId=, POST /orders, GET /orders/* passthrough.
- user: customersUrl/addressUrl/cardsUrl/loginUrl/registerUrl under http://user/...: /customers, /customers/{id}, /customers/{id}/cards, /customers/{id}/addresses, /addresses, /cards, /cards/{id}, /login (GET w/ Basic auth), /register (POST), POST/DELETE test-only.
- runtime: HAL links _links.addresses / _links.cards from customer response.

## Infra
- Redis session store at host `session-db` when SESSION_REDIS set (repo://config.js).
- No messaging.

## Leads about other services (from test/docker-compose.yml)
- Stack: edge-router, catalogue + catalogue-db, carts + mongo (compose service carts-db), orders + mongo, shipping, queue-master, rabbitmq, payment (-decline=999), user + user-db; network test_default.
- test_helper connects mongodb://test_cart-db_1:27017.

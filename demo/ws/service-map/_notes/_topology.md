# Phase 1: topology

Searched all 8 wikis for compose, kubernetes, helm, ingress, gateway, edge-router, hostnames, `domain`, application names and image names.

- **No Kubernetes, Helm or ingress** is described in any wiki. Deployment knowledge comes from per-repo `docker-compose*.yml`, Dockerfiles and test harnesses.
- **The largest topology source** is front-end `test/docker-compose.yml` (front-end wiki, `testing/test-suites.md#running`). It lists edge-router, catalogue + catalogue-db, carts + mongo, orders + mongo, shipping, queue-master, rabbitmq, payment (`-decline=999`) and user + user-db on network `test_default`. The wiki gives the service names but not their images, so they are only corroboration and are not used as aliases.
- **Domain suffixes:** front-end has `--domain=<suffix>` (appends `.<suffix>` to every backend host; `architecture/overview.md`). orders has the property `domain` (suffix for payment and shipping only; `operations/configuration-and-observability.md`). Matching strips them.
- **Proxy between services:** orders can send all outbound HTTP through an optional proxy (`proxy.host` / `proxy.port`). This is not modelled as a node because no host is documented.
- **Infrastructure / external names:** `rabbitmq` (shipping and queue-master), `zipkin` (optional on most services), `edge-router` (front-end e2e compose only; its routing is not described and no repo builds it), `session-db` Redis (front-end), and the databases `catalogue-db`, `carts-db`, `orders-db` and `user-db`.
- **HAL link host:** user images set `HATEAOS=user`, so links are `http://user/...` (user `operations/configuration-and-deployment.md`).

## Aliases

None accepted. `_aliases.json` is `[]`.

- `cart` was rejected. It appears only (a) in the orders example URL `http://cart/carts/{id}/items`, (b) as carts's Java package `works.weave.socks.cart`, and (c) in front-end's Express sub-app name `api/cart`. carts's `spring.application.name` is `carts`, its image is `weaveworksdemos/carts` and its Swagger host is `carts`. No wiki ties the hostname `cart` to the image, build context or application name. Under the alias rule, a name that only appears in a URL is not an alias.
- orders, shipping and queue-master have no stated hostnames. orders and shipping match by service `name` / `spring.application.name` (`orders`, `shipping`), so no alias is needed. queue-master receives no HTTP calls.
- `test_cart-db_1` (the front-end e2e helper's Mongo host) is a stale container name. The wiki itself says it does not match the compose service `carts-db`. It is test-only and not an alias.

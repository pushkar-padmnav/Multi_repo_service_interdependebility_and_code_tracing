---
type: architecture
title: Backend service endpoints
description: How api/endpoints.js builds the downstream microservice URLs from short service hostnames plus an optional --domain suffix, and which front-end routes depend on each backend service.
tags: [architecture, configuration, service-discovery, microservices]
verified:
  - by: openwiki/0.9.0
    at: 2026-11-30T12:14:36.868Z
sources:
  - id: openwiki-source-657ca6e321bc4d2ab69023af
    resource: repo://api/endpoints.js
  - id: openwiki-source-c6ca9bf34f466f7e7e626c95
    resource: repo://server.js
  - id: openwiki-source-43c9a99ecb0153c3bb3fe752
    resource: repo://test/api/endpoints_test.js
  - id: openwiki-source-4d6616582260fb766ee84134
    resource: repo://test/docker-compose.yml
generated: { by: "claude-code", at: "2026-11-30T12:14:36.868Z" }
---

# Backend service endpoints

The front-end holds no business data of its own. Every API route proxies to one of
four backend microservices, and all their base URLs are defined in a single module,
`api/endpoints.js`, which each API sub-app `require`s.

## URL construction

At module load, `api/endpoints.js` scans `process.argv` for an argument of the form
`--domain=<suffix>`. If present, the suffix is prefixed with a dot and appended to
every hostname; otherwise hostnames are used bare. The exported URLs are:

| Export | Default value | Service |
| --- | --- | --- |
| `inventoryUrl` | `http://inventory` | inventory (catalogue) |
| `tagsUrl` | `http://inventory/tags` | inventory |
| `basketsUrl` | `http://baskets/baskets` | baskets |
| `ordersUrl` | `http://orders` | orders |
| `customersUrl` | `http://user/customers` | user |
| `addressUrl` | `http://user/addresses` | user |
| `cardsUrl` | `http://user/cards` | user |
| `loginUrl` | `http://user/login` | user |
| `registerUrl` | `http://user/register` | user |

So `node server.js --domain=shop.local` would call e.g.
`http://inventory.shop.local`. All calls use plain HTTP on the default port.

This design relies on **DNS-based service discovery**: in Docker Compose or
Kubernetes the service names `inventory`, `baskets`, `orders` and `user` resolve to
the right containers. `test/docker-compose.yml` defines exactly those hostnames
(alongside their databases, `rabbitmq`, `dispatch`, `fulfil-worker`, `billing` and
an `edge-router`). There is no environment-variable override for individual
services; changing a target requires DNS, `--domain`, or a code change.

`server.js` also parses `--domain` into a local variable and logs it, but that
value is not used for routing — only the copy in `api/endpoints.js` matters.

## Which routes use which service

| Service | Front-end routes | Page |
| --- | --- | --- |
| inventory | `/inventory*`, `/inventory/images*`, `/tags`; price lookup inside `POST /basket` and `POST /basket/update` | [catalogue and basket](../api/catalogue-and-basket.md) |
| baskets | `/basket*`; basket merge after login/register; `items` link in new orders | [catalogue and basket](../api/catalogue-and-basket.md) |
| orders | `/orders`, `/orders/*` | [orders and checkout](../api/orders-and-checkout.md) |
| user | `/login`, `/register`, `/customers*`, `/addresses*`, `/cards*`, `/card`, `/address`; customer lookup in `POST /orders` | [user accounts](../api/user-accounts-and-auth.md) |

The Redis session store is a separate dependency, configured in `config.js` with the
fixed host `session-db` (see [server composition](./server-composition.md)).

## Tests

`test/api/endpoints_test.js` asserts each exported URL equals its default value. It
runs without `--domain`, so it pins the bare-hostname defaults.

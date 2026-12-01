---
type: quickstart
title: Quickstart
description: Orientation for the storefront front-end, a Node.js/Express backend-for-frontend that serves a static jQuery shop and proxies JSON API calls to inventory, baskets, orders and user microservices, with run/test commands and a task-routing map.
tags: [quickstart, overview, navigation]
verified:
  - by: openwiki/0.9.0
    at: 2026-11-30T12:14:36.868Z
sources:
  - id: openwiki-source-657ca6e321bc4d2ab69023af
    resource: repo://api/endpoints.js
  - id: openwiki-source-168026e18e00f5649d04f47e
    resource: repo://config.js
  - id: openwiki-source-012f2c78e3b1446dfc35803f
    resource: repo://Makefile
  - id: openwiki-source-5b54a58d1b51cd490b0e7162
    resource: repo://package.json
  - id: openwiki-source-c6ca9bf34f466f7e7e626c95
    resource: repo://server.js
generated: { by: "claude-code", at: "2026-11-30T12:14:36.868Z" }
---

# Quickstart

## What this repository is

`microservices-demo-front-end` is the web front-end of a microservices demo shop
("AcmeLamps"). One Node.js process (`server.js`, Express 4):

- serves a static jQuery/Bootstrap storefront from `public/`;
- exposes a JSON API (`/inventory`, `/tags`, `/basket`, `/orders`, `/login`,
  `/register`, `/customers`, `/addresses`, `/cards`, …) that proxies to four
  backend services — **inventory**, **baskets**, **orders** and **user** — found by
  DNS hostname;
- keeps login state in an `express-session` (memory or Redis) plus a `logged_in`
  cookie;
- exposes Prometheus metrics at `/metrics`.

It has no database of its own.

```
browser (public/*.html + js/client.js)
   │  JSON over HTTP
   ▼
server.js ── rewriteSlash → metrics → static → session → body/cookie parsers
   │           → api/basket · api/inventory · api/orders · api/user → errorHandler
   ▼
http://inventory   http://baskets/baskets   http://orders   http://user/...
```

## Run and test

```sh
npm install && npm start          # listens on $PORT or 8079 (needs backend hostnames)
npm test                          # mocha unit tests with istanbul coverage
make up                           # compose backend stack + dev server on :8080
make e2e                          # CasperJS browser suites against the stack
make down
```

Key settings: `PORT`, `NODE_ENV` (`development` enables a `?custId=` override),
`SESSION_REDIS` (use Redis at `session-db`) and `--domain=<suffix>` for backend
hostnames.

## Where to look

| Task | Start here | Wiki page |
| --- | --- | --- |
| Understand request flow, middleware order, sessions, error handling | `server.js`, `helpers/index.js`, `config.js` | [Server composition](architecture/server-composition.md) |
| Change which backend a route calls / service URLs | `api/endpoints.js` | [Backend service endpoints](architecture/backend-service-endpoints.md) |
| Who is the current customer? anonymous baskets, login cookie | `helpers.getCustomerId` | [Customer identity and sessions](concepts/customer-identity-and-sessions.md) |
| Catalogue, tags, basket add/update/delete | `api/inventory`, `api/basket` | [Catalogue and basket API](api/catalogue-and-basket.md) |
| Login, registration, addresses, cards | `api/user` | [User accounts and authentication](api/user-accounts-and-auth.md) |
| Placing and viewing orders | `api/orders`, `public/basket.html` | [Orders and checkout](api/orders-and-checkout.md) |
| Pages, partials, browser-side JS | `public/`, `public/js/client.js` | [Static storefront UI](frontend/static-storefront-ui.md) |
| Prometheus instrumentation | `api/metrics` | [Prometheus metrics](operations/metrics.md) |
| Docker image, Makefile, CI, image publishing | `Dockerfile`, `Makefile`, `shippable.yml`, `scripts/` | [Build, run and deploy](operations/build-and-deploy.md) |
| Writing or running tests | `test/` | [Test strategy](testing/test-strategy.md) |

## Things that commonly surprise people

- Many proxy routes answer **200** regardless of the downstream status, and
  `GET /orders` answers **201**.
- Validation errors in basket routes come back as **500**, not 400.
- Anonymous baskets are keyed by session id and merged into the customer's basket
  on login/registration.
- In `development` mode `?custId=` lets a request act as any customer.
- Customer-creation and delete routes for customers/addresses/cards are marked
  test-only but are mounted without authentication.

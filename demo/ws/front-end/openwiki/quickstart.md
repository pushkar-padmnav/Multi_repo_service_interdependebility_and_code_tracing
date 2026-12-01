---
type: quickstart
title: Quickstart
description: Orientation for the Sock Shop front-end — what the Node.js/Express service does, how to run and test it, and which wiki page to read for each kind of task.
tags: [quickstart, overview, onboarding]
verified:
  - by: openwiki/0.9.0
    at: 2026-12-01T12:33:13.254Z
sources:
  - id: openwiki-source-012f2c78e3b1446dfc35803f
    resource: repo://Makefile
  - id: openwiki-source-5b54a58d1b51cd490b0e7162
    resource: repo://package.json
  - id: openwiki-source-c6ca9bf34f466f7e7e626c95
    resource: repo://server.js
generated: { by: "claude-code", at: "2026-12-01T12:33:13.254Z" }
---

# Quickstart

This repository is the **front-end** of the Sock Shop microservices demo
(the README marks it deprecated). A single Node.js/Express process
(`server.js`) serves a static jQuery storefront from `public/` and a small
HTTP API that proxies and orchestrates the `catalogue`, `carts`, `orders`
and `user` backend services. It stores no business data; only the HTTP
session lives in the front-end (in memory, or in Redis when `SESSION_REDIS`
is set).

## Run it

| Goal | Command |
|---|---|
| Install deps | `npm install` |
| Start locally | `npm start` (listens on `PORT`, default 8079) |
| Full local stack in Docker | `make up` (backend via docker-compose + front-end on port 8080) |
| Iterate on this checkout | `make dev`, then browse `http://localhost:8080` |
| Unit tests | `npm test` or `make test` |
| End-to-end tests | `make compose`, `make dev`, then `make e2e` |
| Tear down | `make down` |

Backends are addressed by hostname (`http://catalogue`, `http://carts/carts`,
`http://user/...`, `http://orders`), so outside the compose network the API
routes will fail unless those names resolve. `--domain=<suffix>` appends a
DNS suffix to every backend host.

## Where to look

| Task | Read | Key source |
|---|---|---|
| Understand middleware order, config, error handling | [Server architecture](architecture/overview.md) | `server.js`, `helpers/index.js`, `api/endpoints.js` |
| Login state, guest carts, cart merge, Redis sessions | [Sessions and customer identity](architecture/sessions-and-identity.md) | `config.js`, `helpers.getCustomerId`, `api/user` |
| Product listing, images, cart add/update/delete | [Catalogue and cart proxy API](api/catalogue-and-cart.md) | `api/catalogue`, `api/cart` |
| Login/register, addresses, cards, placing orders | [User, address, card and order API](api/user-and-orders.md) | `api/user`, `api/orders` |
| Change pages or browser behavior | [Static storefront](frontend/storefront.md) | `public/*.html`, `public/js/client.js` |
| Metrics and `/metrics` | [Prometheus metrics](operations/metrics.md) | `api/metrics` |
| Docker image, Makefile, CI, image publishing | [Build, containers and CI](operations/build-and-deploy.md) | `Dockerfile`, `Makefile`, `scripts/`, `.github/workflows/` |
| Writing or running tests | [Test suites](testing/test-suites.md) | `test/` |

## Things that surprise newcomers

- Most failures surface as HTTP 500, including validation errors.
- `NODE_ENV=development` lets `?custId=` impersonate any customer.
- Logout is client-side only (the `logged_in` cookie is removed).
- `GET /orders` answers 201 on success, and the storefront treats 201 from
  `POST /orders` as "order placed".

---
type: testing
title: Test suites
description: The front-end's unit tests (mocha, chai, chai-http, sinon under istanbul) and CasperJS end-to-end browser tests against a docker-compose Sock Shop stack, what they cover, and how to run them.
tags: [testing, mocha, casperjs, e2e, docker-compose]
verified:
  - by: openwiki/0.9.0
    at: 2026-12-01T12:33:13.254Z
sources:
  - id: openwiki-source-5b54a58d1b51cd490b0e7162
    resource: repo://package.json
  - id: openwiki-source-43c9a99ecb0153c3bb3fe752
    resource: repo://test/api/endpoints_test.js
  - id: openwiki-source-4d6616582260fb766ee84134
    resource: repo://test/docker-compose.yml
  - id: openwiki-source-14eff8ed0b4ea9b0e4618a28
    resource: repo://test/e2e/checkout_test.js
  - id: openwiki-source-f51a038973ecbe9464b3bee7
    resource: repo://test/e2e/runner.sh
  - id: openwiki-source-811ab394b4fae1e585262092
    resource: repo://test/e2e/test_helper.js
  - id: openwiki-source-bb9877269e5d9da268e5bffd
    resource: repo://test/helpers_test.js
generated: { by: "claude-code", at: "2026-12-01T12:33:13.254Z" }
---

# Test suites

There are two independent suites plus a container smoke test (covered in
[Build, containers and CI](../operations/build-and-deploy.md)).

## Unit tests

Run with `npm test` (or `make test`, which runs it inside the test image):

```
istanbul cover node_modules/.bin/_mocha -- test/*_test.js test/api/*_test.js
```

`npm run coverage` additionally emits Cobertura coverage and a JUnit XML
report in `results/`.

| File | Covers |
|---|---|
| `test/helpers_test.js` | `helpers/index.js`: `rewriteSlash` (301 for `/category.html/`, 400 for `//category.html/`), `errorHandler` (message, `err.status`, default 500), `respondSuccessBody` / `respondStatusBody` / `respondStatus`, and `simpleHttpRequest` with `request.get` stubbed by sinon (success → 200 with body; transport error → callback). |
| `test/api/endpoints_test.js` | The default backend URLs in `api/endpoints.js` (e.g. `http://catalogue`, `http://carts/carts`, `http://user/login`), i.e. with no `--domain`. |

Tests build a throwaway `express()` app per case and exercise helpers via
`chai-http`. The `getCustomerId` cases are declared as **pending** specs
with no body, and there are no unit tests for the route modules under
`api/cart`, `api/catalogue`, `api/orders`, `api/user` or `api/metrics`;
route behavior is only exercised end-to-end.

## End-to-end tests

CasperJS/PhantomJS scripts in `test/e2e/` drive a real browser against
`http://front-end:8080/`:

| Test | Scenario |
|---|---|
| `homepage_test.js` | Title "WeaveSocks", Login link, empty cart, not logged in. |
| `login_test.js` | Login modal appears and user `Eve_Berger` logs in. |
| `catalogue_test.js` | Catalogue page shows 6 products by default. |
| `cart_test.js` | Logged-in user adds an item; navbar shows "1 item(s) in cart". |
| `checkout_test.js` | Login → add to cart → basket → waits for `#orderButton` to be enabled → order → lands on "My orders". |

`test/e2e/config.js` sets a 1024×768 viewport. Tests rely on seeded user
data (`Eve_Berger` / `duis`) from the `weaveworksdemos/user-db` image and
on visible UI labels.

### Running

1. `make compose` — start the backend stack from `test/docker-compose.yml`
   (edge-router, catalogue + catalogue-db, carts + mongo, orders + mongo,
   shipping, queue-master, rabbitmq, payment with `-decline=999`, user +
   user-db) on network `test_default`.
2. `make dev` — build the test image and run this checkout as container
   `front-end` on port 8080 in development mode.
3. `make e2e` — runs `test/e2e/runner.sh`, optionally with a single test
   file argument.

`runner.sh` runs `node test/e2e/test_helper.js` before **each** test file to
empty the `cart` and `item` collections in the carts MongoDB, then
`casperjs test <file>`; it exits 1 if any file fails. The helper connects to
`mongodb://test_cart-db_1:27017/...` and only logs connection errors, so if
that container name does not match the compose project (the compose service
is `carts-db`) the reset silently does nothing and cart state can leak
between tests.

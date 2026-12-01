---
type: testing
title: Test strategy
description: The front-end's three test layers - mocha unit tests for helpers and endpoints with istanbul coverage, CasperJS end-to-end browser suites against the compose stack, and a Docker container smoke test - plus how to run them and known gaps.
tags: [testing, mocha, casperjs, e2e, coverage]
verified:
  - by: openwiki/0.9.0
    at: 2026-11-30T12:14:36.868Z
sources:
  - id: openwiki-source-5b54a58d1b51cd490b0e7162
    resource: repo://package.json
  - id: openwiki-source-14eff8ed0b4ea9b0e4618a28
    resource: repo://test/e2e/checkout_test.js
  - id: openwiki-source-e7f7c52fe0aaecaf8cc44e77
    resource: repo://test/e2e/inventory_test.js
  - id: openwiki-source-f51a038973ecbe9464b3bee7
    resource: repo://test/e2e/runner.sh
  - id: openwiki-source-811ab394b4fae1e585262092
    resource: repo://test/e2e/test_helper.js
  - id: openwiki-source-bb9877269e5d9da268e5bffd
    resource: repo://test/helpers_test.js
generated: { by: "claude-code", at: "2026-11-30T12:14:36.868Z" }
---

# Test strategy

## 1. Unit tests (mocha + chai + sinon)

Run with `npm test` (istanbul `cover` around `_mocha`) or `make test` (same command
inside the `front-end` test container). Files: `test/*_test.js` and
`test/api/*_test.js`.

- **`test/helpers_test.js`** builds a fresh Express app per test and uses
  `chai-http` to exercise helpers through real HTTP:
  - `rewriteSlash`: `//category.html/` → 400, `/category.html/` → 301.
  - `errorHandler`: JSON `message`, status from `err.status`, 500 when absent.
  - `respondSuccessBody`, `respondStatusBody`, `respondStatus`: status/body.
  - `simpleHttpRequest`: `sinon.stub(request, "get", …)` checks the requested URL,
    the relayed 200 body, and that transport errors reach the callback.
  - `getCustomerId`: three cases are declared **pending** (no body), so customer
    resolution is untested.
- **`test/api/endpoints_test.js`** pins every default backend URL in
  `api/endpoints.js` (see
  [backend service endpoints](../architecture/backend-service-endpoints.md)).

There are no unit tests for the route handlers in `api/basket`, `api/orders`,
`api/user`, `api/inventory` or `api/metrics`; their behaviour is only covered
end-to-end.

`npm run coverage` writes a Cobertura report and a JUnit file at
`results/test-results.xml`; CI publishes both (see
[build and deploy](../operations/build-and-deploy.md)).

## 2. End-to-end tests (CasperJS / PhantomJS)

These drive the real UI at `http://front-end:8080/` against the backend services.

Setup:

```sh
make up      # compose stack + test image + deps + front-end server on :8080
make e2e     # runs test/e2e/runner.sh inside the test_default network
make down
```

`test/e2e/runner.sh` runs every `test/e2e/*_test.js` (or a single file passed as an
argument). Before each suite it runs `node test/e2e/test_helper.js`, which tries to
empty the `basket` and `item` collections in the baskets Mongo database, then
`casperjs test <file>`; any failing suite makes the runner exit 1. `config.js` sets
a 1024×768 viewport.

| Suite | Checks |
| --- | --- |
| `homepage_test.js` | Title "AcmeLamps", Login link, logged-out state, "0 items in basket", offer banner. |
| `login_test.js` | Login modal opens; logging in as the seeded `Eve_Berger` user shows "Logged in as Eve Berger". |
| `inventory_test.js` | Inventory page lists 6 products by default. |
| `basket_test.js` | Log in, add an item, navbar shows "1 item(s) in basket". |
| `checkout_test.js` | Log in, add an item, open basket, wait for the checkout button to enable, click it, land on "My orders". |

The suites depend on seeded backend data (user `Eve_Berger`/`duis`, catalogue
content) from the `acmedemo/*` images. The cleanup helper's Mongo URL
(`mongodb://test_basket-db_1:27017/data}`) does not match the compose service name
`baskets-db`, and errors are only logged, so stale basket state can survive between
suites.

Related flows: [orders and checkout](../api/orders-and-checkout.md),
[static storefront UI](../frontend/static-storefront-ui.md).

## 3. Container smoke test

`test/container.sh` (requires `GROUP` and `COMMIT`) runs the built
`${GROUP}/front-end:${COMMIT}` image mapped to port 8080 and passes if
`curl --head http://localhost:8080/` succeeds within five one-second retries.

## Adding tests

- For new helpers, follow `helpers_test.js`: build an Express app, mount a tiny
  handler that calls the helper, and assert with `chai.request(app)`; stub
  `request` with `sinon` to avoid network calls.
- For route handlers, the sub-apps are exported as Express apps
  (`module.exports = app`), so they can be mounted in a test app and exercised the
  same way with `request` stubbed.

---
type: integration
title: Downstream service integration
description: How orders calls the user, cart, billing and dispatch services — AsyncGetService's @Async HTTP helpers, the shared RestTemplate with optional HTTP proxy, and how billing/dispatch URIs are derived from the domain property.
tags: [integration, http-client, resttemplate, async, proxy, service-discovery]
verified:
  - by: openwiki/0.9.0
    at: 2026-11-30T12:14:35.144Z
sources:
  - id: openwiki-source-d35710a0805ee7f2439e7727
    resource: repo://src/main/java/works/acme/lamps/orders/config/OrdersConfiguration.java
  - id: openwiki-source-fdf5e90864395c32c290c23e
    resource: repo://src/main/java/works/acme/lamps/orders/config/OrdersConfigurationProperties.java
  - id: openwiki-source-0ec126bc4e93aa6e6c49d60d
    resource: repo://src/main/java/works/acme/lamps/orders/config/RestProxyTemplate.java
  - id: openwiki-source-6531c55fce1dc14d75276ed6
    resource: repo://src/main/java/works/acme/lamps/orders/services/AsyncGetService.java
  - id: openwiki-source-4078a031798332d0893769cb
    resource: repo://test/json-server/server.py
generated: { by: "claude-code", at: "2026-11-30T12:14:35.144Z" }
---

# Downstream service integration

The orders service owns no customer, payment or cart data. Every order is assembled from four
other services:

| Service | How the URI is obtained | Call | Media type |
| --- | --- | --- | --- |
| User service (customer, address, card) | Supplied by the client in the POST body | `GET` | `application/hal+json` |
| Cart service (basket items) | Supplied by the client in the POST body | `GET` | `application/json` |
| Billing | `OrdersConfigurationProperties.getBillingUri()` → `http://billing[.domain]/billingAuth` | `POST` | `application/json` |
| Dispatch | `OrdersConfigurationProperties.getDispatchUri()` → `http://dispatch[.domain]/dispatch` | `POST` | `application/json` |

Because user and cart URIs come straight from the request body, the service will issue GETs to
whatever hosts the caller names; there is no allow-list.

## AsyncGetService

`services/AsyncGetService.java` is the only HTTP client wrapper. Each public method is
annotated `@Async` and returns a `Future` wrapped in `AsyncResult`, so when called through the
Spring proxy the request runs on the async executor enabled by `@EnableAsync` on
`OrderApplication`. No custom `TaskExecutor` is defined in this repository, so Spring's default
async executor is used.

- `getResource(URI, TypeReferences.ResourceType<T>)` — GET with `Accept: application/hal+json`,
  returning a HATEOAS `Resource<T>` (content plus links). Used for customer, address and card;
  the customer's `self` link is later parsed to obtain `customerId`.
- `getDataList(URI, TypeReferences.ResourcesType<T>)` — GET, HAL collection (`Resources<T>`).
  Not used by the controller today.
- `getDataList(URI, ParameterizedTypeReference<List<T>>)` — GET with `Accept: application/json`,
  returning a plain list. Used for basket items.
- `postResource(URI, B body, ParameterizedTypeReference<T>)` — JSON POST used for billing and
  dispatch.

All methods use `restProxyTemplate.getRestTemplate()`. The constructor additionally builds a
`halTemplate` with a Jackson `ObjectMapper` that registers `Jackson2HalModule` and ignores
unknown properties, but no method uses it — it is effectively dead code. Any HTTP error
(`RestClientException`) thrown inside a method surfaces to the caller as an
`ExecutionException` from `Future.get`.

## RestTemplate and the optional HTTP proxy

`config/RestProxyTemplate.java` is a `@Component` that:

1. declares the application's `RestTemplate` bean (`new RestTemplate()`) and autowires it back;
2. reads `proxy.host` and `proxy.port` (both default empty);
3. in `@PostConstruct`, returns immediately if either is empty; otherwise it builds a
   `SimpleClientHttpRequestFactory` with an HTTP `Proxy` and installs it on the `RestTemplate`.

If `proxy.port` is not an integer, the error is logged and the port is left as `-1`, and the
code still proceeds to build the proxy address with that value.

> **Source anomaly.** The proxy address is created with `java.net.InetLampetAddress`, which is
> not a JDK class (the JDK type is `InetSocketAddress`). The same "sock → lamp" substitution
> appears in `test/test.sh` (`/var/run/docker.lamp`). Verify the file compiles before relying on
> the proxy path.

## Billing and dispatch URI construction

`config/OrdersConfigurationProperties.java` is a `@ConfigurationProperties` bean with a single
`domain` property (default `""`). `getBillingUri()` and `getDispatchUri()` build
`http://<hostname><.domain><endpoint>`; when `domain` is empty the dot is omitted, giving
`http://billing/billingAuth` and `http://dispatch/dispatch`. This relies on DNS/service-discovery
(Docker links, Kubernetes services) resolving the bare names `billing` and `dispatch`; set
`--domain=<suffix>` to qualify them. `OrdersConfiguration` registers this bean only when no other
`OrdersConfigurationProperties` bean exists, so tests or other configs can replace it.

## Contracts expected from downstream services

The Flask mock in `test/json-server/server.py` documents the minimal shapes the service relies
on:

- `/customers/{id}`, `/addresses/{id}`, `/cards/{id}` return HAL documents with `_links.self`.
- `/baskets/{id}/items` returns a JSON array of `{id, itemId, quantity, unitPrice}`.
- `POST /billingAuth` returns `{"authorised": true}` (optionally with `message`).
- `POST /dispatch` echoes the posted shipment JSON.

See [Order placement workflow](../workflows/order-placement.md) for how these calls are
sequenced and how failures are mapped to HTTP responses, and
[Configuration, deployment and observability](../operations/configuration-and-observability.md)
for the related properties.

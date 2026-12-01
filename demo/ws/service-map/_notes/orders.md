# Review: orders (core orchestrator): 6 outbound calls

Summary (10 lines):
1. POST `http://payment[.domain]/paymentAuth` is proven (host + exact path; payload confirms 0.62). payment reads only `amount`, and the extra fields `address`, `card` and `customer` are ignored. Warning: payment's binary default port is 8080, compose maps 8082:80 and the Dockerfile is missing, so it is not confirmed that port 80 is reachable.
2. POST `http://shipping[.domain]/shipping` is proven (host by service name, exact path, payload 1.0). The shipping image listens on 80.
3. Runtime GET customer / address / card was **likely** (runtime URL). The URLs are produced by user HAL links (`HATEAOS=user`) and sent by front-end in the POST /orders body (front-end payload `http://user/customers/cust-0001`, etc.). user is a stated hostname and the paths match exactly, so these were **upgraded to proven**.
4. The script resolved address and card to `GET /customers/{id}` (payload tie-break). They were **corrected** to `GET /addresses/{id}` and `GET /cards/{id}`, which user serves.
5. Runtime GET items was **likely** (example host `cart`). The URL is produced by front-end from `http://carts/carts` → `http://carts/carts/{custId}/items`, which matches carts `GET /carts/{customerId}/items` exactly. **Upgraded to proven**, with a warning that the orders wiki example uses the stale/undocumented host `cart`.
6. Items payload fit is 0.52 (confirms). orders reads `[].quantity` and `[].unitPrice` to compute the total, and carts items carry both.
7. orders's own test harness mocks payment and shipping under exactly those hostnames (`testing/test-strategy.md`), which corroborates the config hosts.
8. Failure handling: per-wait 5 s timeout (`http.timeout`), no compensation (payment not reversed if the shipment or save fails), 406 on decline.
9. The optional HTTP proxy (`proxy.host`/`proxy.port`) may sit between orders and all callees. Its host is not documented.
10. Open: how is orders itself addressed in deployment (only `http://orders` from front-end)?

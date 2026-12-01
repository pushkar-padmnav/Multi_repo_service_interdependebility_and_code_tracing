# Review: front-end (frontend / BFF): 28 outbound calls

Summary (10 lines):
1. 26 calls are proven by the script (host + exact path). The bravo, charlie, delta and hotel hosts all appear in services.json.
2. #6 GET `/catalogue{rest}` was a **candidate**. The wiki says it proxies `catalogueUrl + req.url` for list/size/detail (`api/catalogue-and-cart.md`). `{rest}` expands to the served `/catalogue`, `/catalogue/size` and `/catalogue/{id}`. **Upgraded to proven.**
3. #9 GET `/catalogue/{id}`: the script tie-broke onto `/catalogue/size`. The wiki purpose is the price lookup by id, so the endpoint was **corrected** to `GET /catalogue/{id}`. Still proven.
4. #31 DELETE `/{customers|addresses|cards}/{id}` was **likely** (generic route). The user wiki (`api/http-api.md#request-decoding`) says the entity segment is used as the Mongo collection name (`customers`, `addresses`, `cards`). That is exactly what front-end sends, so it was **upgraded to proven**.
5. #32 runtime GET was a **candidate** pointing at orders (payload similarity only). **Wrong target.** The wiki says front-end follows the customer's `_links.addresses` / `_links.cards` from user. user's links are `http://<HATEAOS>/customers/<id>/addresses|cards` with `HATEAOS=user` in the images. It was **re-targeted to user** (`GET /customers/{id}/addresses`, `GET /customers/{id}/cards`) and is proven: the documented host is user and the path is exact. The candidate orders link was discarded.
6. Payload checks: none weak or contradicting. POST /orders has a request fit of 1.0 and a response fit of 0 because front-end only reads `message` on 406 and otherwise forwards the body.
7. Port warnings: front-end calls every host on port 80 (no port in the URLs). catalogue's image listens on 8080 and user's release image on 8080, so those edges carry a warning.
8. Optional `--domain` suffix stripped. No aliases used.
9. The POST /orders body carries URLs (`http://user/...`, `http://carts/carts/{custId}/items`) that orders later dereferences. They feed orders's runtime calls.
10. Open: edge-router routing to front-end is undocumented.

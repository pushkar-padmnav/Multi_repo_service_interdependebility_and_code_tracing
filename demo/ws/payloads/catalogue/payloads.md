# Sample payloads

Source: OpenWiki files in `./openwiki` (no MCP server). Inventory: `service-inventory/services.json`.

Coverage: 5 served endpoints, 0 outbound calls, 0 messaging entries. Ops endpoints `/health` and `/metrics` are skipped.

## catalogue/catalogue

Go (go-kit + gorilla/mux). Read-only; every route is GET. No outbound calls or messaging.

Error body shared by all routes (404 for not found, 500 for anything else):

```json
{"error": "not found", "status_code": 404, "status_text": "Not Found"}
```

### GET /catalogue

Query: `tags` (e.g. `blue,geek`), `sort` (e.g. `id`), `page` (e.g. `1`), `size` (e.g. `10`)

Request body: none (GET). Response: status `complete`, `application/json`, type `[]Sock`:

```json
[
  {
    "id": "a0a4f044-b040-410d-8ead-4de0446aec7e",
    "name": "Nerd leg",
    "description": "For all those leg lovers out there. ...",
    "imageUrl": [
      "/catalogue/images/bit_of_leg_1.jpeg",
      "/catalogue/images/bit_of_leg_2.jpeg"
    ],
    "price": 7.99,
    "count": 115,
    "tag": [
      "blue",
      "skin"
    ]
  }
]
```

Notes:
- No request body (GET). decodeListRequest builds listRequest{Tags, Order, PageNum, PageSize}.
- tags: comma-separated, matches any of them (OR); no default. sort: default 'id', lower-cased, has no effect (ORDER BY ?). page: default 1 (1-indexed). size: default 10.
- A non-numeric page or size parses to 0 and returns an empty array, not an error.
- Bare JSON array: encodeListResponse strips the listResponse wrapper.
- With a tags filter, each sock's tag array holds only the requested tags it matched.
- Socks with no tags are never returned; a page past the end returns [].
- DB-only fields ImageURL_1, ImageURL_2 and TagString are tagged json:"-" and never appear in JSON.

### GET /catalogue/size

Query: `tags` (e.g. `blue,geek`)

Request body: none (GET). Response: status `complete`, `application/json`, type `countResponse`:

```json
{
  "size": 9,
  "err": null
}
```

Notes:
- No request body (GET). Takes only the tags parameter, with the same meaning as on the list route.

### GET /catalogue/{id}

Path: `id` = `a0a4f044-b040-410d-8ead-4de0446aec7e`

Request body: none (GET). Response: status `complete`, `application/json`, type `Sock`:

```json
{
  "id": "a0a4f044-b040-410d-8ead-4de0446aec7e",
  "name": "Nerd leg",
  "description": "For all those leg lovers out there. ...",
  "imageUrl": [
    "/catalogue/images/bit_of_leg_1.jpeg",
    "/catalogue/images/bit_of_leg_2.jpeg"
  ],
  "price": 7.99,
  "count": 115,
  "tag": [
    "blue",
    "skin"
  ]
}
```

Notes:
- No request body (GET). The example id is the Swagger x-example, which the Dredd hooks seed.
- A bare sock object, the same shape as a list element.
- DB-only fields ImageURL_1, ImageURL_2 and TagString are tagged json:"-" and never appear in JSON.
- An unknown id and any database error both return 404 with the error body.

### GET /tags

Request body: none (GET). Response: status `complete`, `application/json`:

```json
{
  "tags": [
    "brown",
    "geek",
    "formal",
    "blue",
    "skin",
    "red",
    "action",
    "sport",
    "black",
    "magic",
    "green"
  ],
  "err": null
}
```

Notes:
- No body and no parameters.
- Sample tag values are the 11 seed tags, in insert order.
- The wiki does not name the response struct.

### GET /catalogue/images/{file}

Path: `file` = `bit_of_leg_1.jpeg`

Request body: none (GET). Response: status `none`:

_Binary image bytes; no JSON body._

Notes:
- The /catalogue/images/ prefix is stripped and the file is served from the -images directory (default ./images/; /images/ in Docker).
- Binary image bytes from http.FileServer, not JSON. The paths match sock imageUrl values, e.g. /catalogue/images/bit_of_leg_1.jpeg.

## Open questions

- catalogue: the wiki does not give the type of the 'err' field in the /catalogue/size and /tags responses when it is not null. Failed calls go to encodeError, so 'err' is probably always null in a 2xx body.
- catalogue: the wiki does not name the response struct for GET /tags (it names countResponse for /size).
- catalogue: claim_a18170251ee841048e3028b347b8bc64 calls the DB-only tag field 'tag_name', while the page text calls it TagString. Both are excluded from JSON, so payloads are unaffected.
- catalogue (from step 1): which port is reachable in deployment, the 8080 listener or the port 80 that compose and the tests use? This affects caller URLs, not payload shapes.

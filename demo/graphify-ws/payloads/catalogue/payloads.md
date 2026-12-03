# catalogue payload samples

Health (`/health`) and `/metrics` are skipped as ops endpoints. Sample values are illustrative; field names come from `service.go`, `endpoints.go`, `transport.go`.

## GET /catalogue

**accepts** (none): query params, all optional: `page=1`, `size=10`, `sort=id`, `tags=magic,action` (comma-separated).

**returns** (complete): bare array of `Sock` (no wrapper object).

```json
[
  {
    "id": "03fef6ac-1896-4ce8-bd69-b798f85c6e0b",
    "name": "Holy",
    "description": "Socks, as modern as...",
    "imageUrl": ["/catalogue/images/holy_1.jpeg", "/catalogue/images/holy_2.jpeg"],
    "price": 99.99,
    "count": 1,
    "tag": ["action", "magic"]
  }
]
```

## GET /catalogue/size

**accepts** (none): query param `tags` (optional, comma-separated).

**returns** (complete):

```json
{"size": 9, "err": null}
```

## GET /catalogue/{id}

**accepts** (none): path param `id`, e.g. `03fef6ac-1896-4ce8-bd69-b798f85c6e0b`.

**returns** (complete): a single `Sock`.

```json
{
  "id": "03fef6ac-1896-4ce8-bd69-b798f85c6e0b",
  "name": "Holy",
  "description": "Socks, as modern as...",
  "imageUrl": ["/catalogue/images/holy_1.jpeg", "/catalogue/images/holy_2.jpeg"],
  "price": 99.99,
  "count": 1,
  "tag": ["action", "magic"]
}
```

Unknown id: HTTP 404 `{"error":"not found","status_code":404,"status_text":"Not Found"}`.

## GET /tags

**accepts** (none): no parameters.

**returns** (complete):

```json
{"tags": ["brown", "geek", "formal", "blue", "skin", "red", "action", "sport", "black", "magic", "green"], "err": null}
```

## GET /catalogue/images/

**accepts** (none): path prefix; the rest is the image file name, e.g. `/catalogue/images/holy_1.jpeg`.

**returns** (none): static image files from `http.FileServer`, not JSON.

## Open questions

- Actual imageUrl values and tag names come from the database seed, not from code read via gw; sample values are illustrative.

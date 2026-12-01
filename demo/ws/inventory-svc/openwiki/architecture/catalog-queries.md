---
type: architecture
title: Catalog Data Model and Queries
description: How the inventory service models lamps and tags, the MySQL schema it reads, how List/Count/Get/Tags/Health build SQL, filter by tag, paginate in memory, and map database failures to service errors.
tags: [inventory, data-model, mysql, sql, pagination, errors]
verified:
  - by: openwiki/0.9.0
    at: 2026-11-30T12:14:35.185Z
sources:
  - id: openwiki-source-f6d7c9b24c1bf024a59bbb57
    resource: repo://docker/inventory-db/data/dump.sql
  - id: openwiki-source-582b7d514f988de607620090
    resource: repo://service_test.go
  - id: openwiki-source-7c1503621226f87f62b74fe2
    resource: repo://service.go
generated: { by: "claude-code", at: "2026-11-30T12:14:35.185Z" }
---

# Catalog Data Model and Queries

The business logic of the inventory service lives entirely in `service.go`. It is
transport-agnostic: the `Service` interface exposes read-only operations over a
catalog of lamp products, and `inventoryService` implements them against a MySQL
database through `sqlx`. There are no write paths; the catalog is seeded by the
database image (see [Build, Packaging and Deployment](../operations/build-and-deploy.md)).

## Service interface

| Method | HTTP route (see [HTTP API](../reference/http-api.md)) | Result |
| --- | --- | --- |
| `List(tags, order, pageNum, pageSize)` | `GET /inventory` | page of `Lamp` |
| `Count(tags)` | `GET /inventory/size` | number of distinct lamps |
| `Get(id)` | `GET /inventory/{id}` | one `Lamp` |
| `Tags()` | `GET /tags` | all tag names |
| `Health()` | `GET /health` | app + DB health entries |

`NewInventoryService(db, logger)` returns the concrete implementation; `main`
then wraps it with `LoggingMiddleware` (see
[Request Pipeline](request-pipeline.md)).

## Schema

The schema is created by `docker/inventory-db/data/dump.sql`, which also creates
the `inventory_user` account used by the default DSN and seeds sample rows:

- `lamp(lamp_id varchar(40) PK, name, description, price float, count int, image_url_1, image_url_2)`
- `tag(tag_id MEDIUMINT AUTO_INCREMENT PK, name)`
- `lamp_tag(lamp_id → lamp, tag_id → tag)` — many-to-many join table

## The `Lamp` model and field mapping

`Lamp` carries both a JSON shape and a DB shape. Two columns per concept are read
from SQL and then folded into the JSON-facing fields after every query:

- `image_url_1` / `image_url_2` → `ImageURL []string` (JSON `imageUrl`), always
  a two-element slice.
- `tag_name` (a `GROUP_CONCAT(tag.name)` result) → `Tags []string` (JSON `tag`),
  produced with `strings.Split(TagString, ",")`.

The raw fields (`ImageURL_1`, `ImageURL_2`, `TagString`) are tagged `json:"-"` so
they never appear in responses.

## Query construction

`List` and `Get` share `baseQuery`, which joins `lamp → lamp_tag → tag` and
aggregates tag names with `GROUP_CONCAT`. Because the join is an inner join, a
lamp with no tags is not returned by `List`, `Get`, or `Count`.

**Tag filtering.** `List` and `Count` append `WHERE tag.name=?` for the first tag
and `OR tag.name=?` for each subsequent tag, with every tag passed as a bound
parameter. The filter is therefore a union ("any of these tags"), not an
intersection. Because the `WHERE` filters joined rows before `GROUP BY`, the
`tag` list of a lamp returned by a filtered `List` contains only the tags that
matched the filter, not all of the lamp's tags.

**Ordering.** When `order` is non-empty, `List` appends `ORDER BY ?` and binds the
order string as a parameter. A bound parameter is a constant expression, so it
does not sort by the named column; results come back in the database's
`GROUP BY id` order. The transport always supplies a non-empty order (default
`id`).

**Count** uses a separate `SELECT COUNT(DISTINCT lamp.lamp_id)` with the same tag
filter, executed through a prepared statement.

**Get** appends `WHERE lamp.lamp_id = ? GROUP BY lamp.lamp_id` to `baseQuery`.

**Tags** runs `SELECT name FROM tag` and collects every row; a row that fails to
scan is logged and skipped rather than failing the call.

**Health** pings the database and returns two entries — `inventory` (always `OK`)
and `inventory-db` (`OK` or `err`) — each stamped with `time.Now()`. It never
returns an error. See [Observability](../operations/observability.md).

## Pagination

`List` fetches every matching row and paginates in memory with `cut(lamps,
pageNum, pageSize)`:

- `pageNum` is 1-indexed; `pageNum == 0` or `pageSize == 0` yields an empty slice.
- `start = (pageNum-1) * pageSize`; if `start` is beyond the slice, the result is
  empty; `end` is clamped to the slice length.

`service_test.go`'s `TestCut` table covers these edges (e.g. page 2 of size 3
over five lamps returns lamps 4 and 5; page 2 of size 5 is empty). Since the
whole filtered catalog is loaded per request, cost grows with catalog size, not
page size.

`List` also contains a `time.Sleep(0 * time.Millisecond)` marked `// DEMO`, a
hook for injecting artificial latency in demos.

## Error mapping

| Situation | Returned error |
| --- | --- |
| `List` select fails | `ErrDBConnection` (empty slice) |
| `Count` prepare or scan fails | `ErrDBConnection` (0) |
| `Tags` query fails | `ErrDBConnection` (empty slice) |
| `Get` fails for **any** reason (no row, connection failure) | `ErrNotFound` |

Every failure is logged as `"database error", err` before mapping. The transport
converts `ErrNotFound` to HTTP 404 and all other errors to 500, so a database
outage during `Get` surfaces to clients as 404.

## Tests

`service_test.go` drives the implementation with `go-sqlmock`: it stubs result
rows (including the `tag_name` concatenation) and asserts the folded `ImageURL`
and `Tags` slices, pagination, counts, the `ErrNotFound` path for an empty `Get`,
and tag listing. Mocks match on `SELECT *` regexes, so they do not verify the
generated SQL text or ordering. See [Testing Strategy](../testing/test-strategy.md).

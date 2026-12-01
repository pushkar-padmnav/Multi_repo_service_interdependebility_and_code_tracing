---
type: data-model
title: Catalogue Database and Query Behavior
description: The MySQL socksdb schema (sock, tag, sock_tag), the catalogue-db seed image, the SQL issued by List/Count/Get/Tags, how rows map to Sock values, in-memory pagination, and known query quirks.
tags: [database, mysql, sql, schema, pagination]
verified:
  - by: openwiki/0.9.0
    at: 2026-12-01T12:32:57.290Z
sources:
  - id: openwiki-source-3b8966d4cef96738b47d7809
    resource: repo://api-spec/hooks.js
  - id: openwiki-source-05fe2555aec9a2f415ca48cb
    resource: repo://cmd/cataloguesvc/main.go
  - id: openwiki-source-a12b08762c0e4ba6402575bf
    resource: repo://docker/catalogue-db/data/dump.sql
  - id: openwiki-source-f5a8423e64c80c8706afba0c
    resource: repo://docker/catalogue-db/Dockerfile
  - id: openwiki-source-7c1503621226f87f62b74fe2
    resource: repo://service.go
generated: { by: "claude-code", at: "2026-12-01T12:32:57.290Z" }
---

# Catalogue Database and Query Behavior

The catalogue stores its products in a MySQL 5.7 database named `socksdb`. The
service only reads from it; all data is created by the seed script baked into
the `catalogue-db` image (or, in contract tests, by the Dredd hooks).

## Schema

Defined in `docker/catalogue-db/data/dump.sql`:

```sql
sock     (sock_id varchar(40) PK, name varchar(20), description varchar(200),
          price float, count int, image_url_1 varchar(40), image_url_2 varchar(40))
tag      (tag_id MEDIUMINT AUTO_INCREMENT PK, name varchar(20))
sock_tag (sock_id varchar(40) FK → sock, tag_id MEDIUMINT FK → tag)
```

`sock_tag` is a many-to-many join table. `count` is the stock quantity shown to
clients; `image_url_1`/`image_url_2` hold paths such as
`/catalogue/images/cross_1.jpeg`, which the service itself serves (see
[HTTP API Reference](../api/http-api.md)). The
narrow column widths (20-character names, 40-character image paths) constrain
any new catalogue data.

## Seed data and the `catalogue-db` image

`docker/catalogue-db/Dockerfile` is `FROM mysql:5.7` and copies `dump.sql` into
`/docker-entrypoint-initdb.d/`, so the MySQL entrypoint runs it on first start
of an empty data directory. The script:

1. creates user `catalogue_user` with password `default_password` and grants it
   all privileges on `socksdb.*` — matching the service's default `-DSN`
   (`catalogue_user:default_password@tcp(catalogue-db:3306)/socksdb`);
2. creates the three tables;
3. inserts 10 socks, 11 tags (`brown`, `geek`, `formal`, `blue`, `skin`, `red`,
   `action`, `sport`, `black`, `magic`, `green`; IDs 1–11 by insert order), and
   25 sock↔tag links.

The database name itself comes from the container's `MYSQL_DATABASE=socksdb`
environment variable set in the compose files and tests.

`api-spec/hooks.js` contains a near-copy of this schema and seed for contract
testing; it omits the "Weave special" sock (9 socks) and recreates/drops the
tables around every Dredd transaction. Changes to the schema or seed should be
mirrored in both places.

## How rows map to `Sock`

`List` and `Get` share `baseQuery`:

```sql
SELECT sock.sock_id AS id, sock.name, sock.description, sock.price, sock.count,
       sock.image_url_1, sock.image_url_2, GROUP_CONCAT(tag.name) AS tag_name
FROM sock JOIN sock_tag ON sock.sock_id=sock_tag.sock_id
          JOIN tag ON sock_tag.tag_id=tag.tag_id
```

`sqlx` scans columns into `Sock` via `db:` struct tags. After scanning, the
service post-processes each row:

- `ImageURL = []string{ImageURL_1, ImageURL_2}`
- `Tags = strings.Split(TagString, ",")` (the `GROUP_CONCAT` output)

Consequences of using inner joins and `GROUP_CONCAT`:

- A sock with **no** `sock_tag` rows is invisible to `List`, `Get`, and `Count`.
- A tag name containing a comma would be split incorrectly.

## Query behavior per operation

### List

Built by string concatenation with bound parameters:

1. For each requested tag, append `WHERE tag.name=?` (first) or `OR tag.name=?`
   (subsequent). Tag filtering is therefore **any-of** (OR), not all-of.
2. Append `GROUP BY id`.
3. If an order is given, append `ORDER BY ?` with the order value bound as a
   parameter.
4. Run with `db.Select`; on error log it and return `ErrDBConnection`.
5. Slice the full result in memory with `cut(socks, pageNum, pageSize)`.

Quirks to be aware of:

- **Sorting is a no-op.** `ORDER BY ?` binds the sort key as a string literal,
  which orders every row by the same constant. Result order is whatever MySQL
  produces for the `GROUP BY` (MySQL 5.7 groups in sorted key order), regardless
  of the `sort` query parameter.
- **Filtered results show only matching tags.** The `WHERE` clause filters join
  rows before `GROUP_CONCAT`, so when tags are requested each sock's `tag` array
  contains only the requested tags it matched, not all of its tags.
- **Pagination happens in Go, not SQL.** Every matching sock is loaded on each
  request, then `cut` takes the `(pageNum-1)*pageSize` … `pageNum*pageSize`
  window. `pageNum` is 1-indexed; `pageNum == 0` or `pageSize == 0` returns an
  empty slice; a start beyond the data returns an empty slice; the end is
  clamped to the data length.

### Count

`SELECT COUNT(DISTINCT sock.sock_id)` over the same joins, with the same OR tag
filter. It is executed via `db.Prepare` + `QueryRow`; prepare or scan failures
log and return `ErrDBConnection`. `DISTINCT` keeps a sock that matches several
requested tags from being double-counted, so `Count` agrees with the length of
an unpaginated `List` for the same tags.

### Get

`baseQuery + " WHERE sock.sock_id =? GROUP BY sock.sock_id;"` executed with
`db.Get`. **Any** error — including "no rows" and genuine connection failures —
is logged and returned as `ErrNotFound`, so the HTTP layer answers 404 even when
the database is down.

### Tags

`SELECT name FROM tag;` — all tag names in table order, including tags that no
sock uses. Per-row scan errors are logged and skipped. (The `rows` cursor is not
explicitly closed; it is released once iteration completes.)

### Health

`db.Ping()`; the result only affects the `catalogue-db` status string in the
health response.

## Connection management

The `*sqlx.DB` is opened once in `main.go` with the `go-sql-driver/mysql`
driver and shared by all requests; Go's `database/sql` pool handles connection
reuse and reconnection. No pool limits, timeouts, or retries are configured.
See [Service Architecture and Request Flow](../architecture/service-layers.md)
and, for unit-test mocking of these queries, [Testing Strategy](../testing/testing-strategy.md).

---
type: persistence
title: Database Abstraction and MongoDB Store
description: The db package's pluggable backend registry and facade, and the MongoDB implementation that stores customers, addresses and cards in separate collections linked by ObjectId arrays, including creation, attribute loading, deletion cascade, indexes and the seeded user-db image.
tags: [persistence, mongodb, mgo, database, storage]
verified:
  - by: openwiki/0.9.0
    at: 2026-12-01T12:26:31.481Z
sources:
  - id: openwiki-source-312f0ef83610d66e15668538
    resource: repo://db/db.go
  - id: openwiki-source-9e8f951d31b9f7b2d96c1e15
    resource: repo://db/mongodb/mongodb.go
  - id: openwiki-source-6df82f4e4d00572d6b7d3697
    resource: repo://docker/user-db/Dockerfile
  - id: openwiki-source-d9ace258ad1f956e07dfa3e8
    resource: repo://docker/user-db/scripts/mongo_create_insert.sh
generated: { by: "claude-code", at: "2026-12-01T12:26:31.481Z" }
---

# Database Abstraction and MongoDB Store

## The `db` package: registry and facade

`db.Database` (`db/db.go`) is the storage contract: user lookup by name/id,
list/create users, load user attributes, get/list/create addresses and cards,
generic `Delete(entity, id)`, `Init` and `Ping`.

Backends are chosen at runtime through a small registry:

- `db.Register(name, impl)` adds an implementation to `DBTypes` (re-registering
  a name overwrites it). `main.go` registers `&mongodb.Mongo{}` as `mongodb`.
- `db.Init()` fails with `ErrNoDatabaseSelected` when the `-database` flag /
  `USER_DATABASE` is empty, otherwise `Set()` resolves the name into the global
  `DefaultDb` (erroring with "No database with name X registered") and calls its
  `Init()`.

The package-level functions (`db.GetUser`, `db.CreateCard`, …) are thin
pass-throughs to `DefaultDb`. Read functions additionally decorate results with
HAL links (`AddLinks`) — except `db.GetCard`, which returns the card
undecorated (the service layer adds links afterwards). This facade is what the
`api` service calls; see [Service Layering](../architecture/service-layering.md).

## MongoDB implementation (`db/mongodb`)

Uses `gopkg.in/mgo.v2`. `Mongo.Init` dials `mongodb://[user:pass@]host/users`
with a 5-second timeout and then ensures indexes. Every operation works on a
`Session.Copy()` closed at the end of the call, and uses the database named in
the URL (`s.DB("")`).

### Collections and document shape

| Collection | Document | Notes |
| --- | --- | --- |
| `customers` | `MongoUser`: inlined `users.User` fields + `_id` + `addresses: [ObjectId]` + `cards: [ObjectId]` | unique index on `username` |
| `addresses` | `MongoAddress`: inlined address fields + `_id` | |
| `cards` | `MongoCard`: inlined card fields + `_id` | |

Users reference their addresses and cards by ObjectId arrays rather than
embedding them. When a user is read, `AddUserIDs` converts `_id` to `UserID` and
turns the id arrays into stub `Address{ID}` / `Card{ID}` entries; the full
attribute documents are fetched only by `GetUserAttributes` (used by login and
by `/customers/{id}/addresses|cards`). See
[Accounts and Data Model](../domain/accounts-and-data-model.md) for field
visibility.

`EnsureIndexes` creates a unique, background index on `customers.username`
(`DropDups: true`), so registering an existing username fails with a duplicate
key error (surfaced as HTTP 500).

### Writes

- **CreateUser** generates a new ObjectId, first inserts any nested cards and
  addresses (`createCards`, `createAddresses`, each upserting with fresh ids),
  then upserts the customer document with the collected id arrays. If the
  customer write fails, it best-effort removes the just-created attributes. If
  only attribute creation failed, the customer is still saved but an error is
  returned — so callers can see an error for a user that exists.
- **CreateAddress / CreateCard** validate a non-empty `userid` as ObjectId hex,
  insert the document, then `$addToSet` its id into the customer's
  `addresses`/`cards` array. An empty `userid` creates an unattached document.
  If the customer update fails (e.g. unknown user), the attribute document
  remains orphaned.

### Reads

- `GetUser`, `GetCard`, `GetAddress` reject non-hex ids with
  `Invalid Id Hex` before querying; missing documents return mgo's
  `not found` error. Both become HTTP 500 at the API.
- `GetUserByName` queries by `username`.
- `GetUsers`, `GetAddresses`, `GetCards` return whole collections (no
  pagination; marked TODO).
- `GetUserAttributes` loads all referenced addresses and cards with `$in`
  queries; any stored id that is not valid hex aborts with `ErrInvalidHexID`.

### Delete cascade

`Delete(entity, id)` takes the collection name straight from the
`DELETE /<entity>/<id>` URL:

- For `customers`, it loads the user and removes all referenced addresses and
  cards (errors ignored) before removing the customer.
- For any other entity, it `$pull`s the id from that-named array field on
  **all** customers (keeping references consistent for `addresses`/`cards`),
  then removes the document by `_id`.

Because the entity is not whitelisted, any collection in the `users` database
can be targeted by `_id`.

## Seeded `user-db` image

`docker/user-db/Dockerfile` (based on `mongo:3`) seeds data at image build time:
it starts `mongod` with dbpath `/data/db-users`, runs
`scripts/mongo_create_insert.sh` (which executes every `*-create.js` and then
every `*-insert.js` against `localhost:27017/users`), shuts mongod down, and
serves `/data/db-users` as a volume. The scripts create the three collections
and insert demo customers (e.g. `Eve_Berger`, `user`) with pre-computed
salted hashes plus linked addresses and cards using fixed ObjectIds such as
`57a98d98e4b00679b4a830af`, which the zipkin seeding and tests rely on.

Tests for this layer (fake backend and mgo `dbtest` server) are covered in
[Testing Strategy](../testing/test-strategy.md).

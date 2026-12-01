---
type: architecture
title: Persistence Layer and MongoDB Backend
description: The db package's pluggable Database registry and DefaultDb facade, and the MongoDB implementation that stores customers, addresses and cards in separate collections linked by ObjectId arrays.
tags: [persistence, database, mongodb, mgo]
verified:
  - by: openwiki/0.9.0
    at: 2026-11-30T12:14:35.982Z
sources:
  - id: openwiki-source-312f0ef83610d66e15668538
    resource: repo://db/db.go
  - id: openwiki-source-9e8f951d31b9f7b2d96c1e15
    resource: repo://db/mongodb/mongodb.go
  - id: openwiki-source-6df82f4e4d00572d6b7d3697
    resource: repo://docker/user-db/Dockerfile
  - id: openwiki-source-d9ace258ad1f956e07dfa3e8
    resource: repo://docker/user-db/scripts/mongo_create_insert.sh
generated: { by: "claude-code", at: "2026-11-30T12:14:35.982Z" }
---

# Persistence Layer and MongoDB Backend

## The `db` package: registry and facade

`db/db.go` defines a backend-agnostic `Database` interface (user, address and
card CRUD, `GetUserAttributes`, `Delete`, `Ping`, `Init`) and three pieces of
global state:

- `DBTypes` — a map from name to `Database`, filled by `db.Register`.
  `main.go` registers `mongodb.Mongo` as `"mongodb"`.
- `database` — the selected backend name, from the `-database` flag
  (default `$USER_DATABASE`).
- `DefaultDb` — the active implementation.

`db.Init()` returns `ErrNoDatabaseSelected` if no name was configured, then
`Set()` looks the name up in `DBTypes` (error
`"No database with name %v registered"` if missing) and finally calls the
backend's own `Init()`. `main` loops on this until it succeeds; see
[Service Architecture and Startup](overview.md).

The package-level functions (`db.GetUser`, `db.CreateCard`, …) are a thin
facade over `DefaultDb`. Several of them also decorate results with HATEOAS
links: `GetUser`, `GetUserByName`, `GetAddress` add links on success; the list
functions add links to every element; `GetUserAttributes` adds links to the
resolved addresses and cards. `GetCard` is the exception and returns the card
undecorated (the service layer adds links afterwards). Link generation is
described in [Domain Model and HATEOAS Links](../concepts/domain-model-and-hateoas.md).

## MongoDB backend (`db/mongodb`)

### Connection

`Mongo.Init` builds a `mongodb://[user:pass@]<host>/users` URL from the
`-mongo-host`, `-mongo-user` and `-mongo-password` flags (defaults
`$MONGO_HOST`, `$MONGO_USER`, `$MONGO_PASS`; credentials are only included when
a user name is set), dials it with a 5 second timeout, and then ensures indexes.
Every operation works on `Session.Copy()` and closes the copy when done, so
requests share mgo's connection pool.

### Data layout

All collections live in the database named in the URL (`users`):

| Collection | Document | Notes |
| --- | --- | --- |
| `customers` | `MongoUser`: inlined `users.User` + `_id` + `addresses: [ObjectId]` + `cards: [ObjectId]` | unique index on `username` |
| `addresses` | `MongoAddress`: inlined `users.Address` + `_id` | |
| `cards` | `MongoCard`: inlined `users.Card` + `_id` | |

Domain types carry their ID as a string tagged `bson:"-"`; the wrapper types
hold the real `bson.ObjectId` and copy its hex form back into the domain ID
(`AddID`, `AddUserIDs`). A loaded user therefore only contains *stub*
addresses/cards with IDs; `GetUserAttributes` replaces them with the full
documents by querying `addresses` and `cards` with `$in`, and fails with
`ErrInvalidHexID` if any stub ID is not a valid hex ObjectId.

`EnsureIndexes` creates a unique, background, `DropDups` index on
`customers.username`, which is what rejects duplicate registrations.

### Writes

- **CreateUser** generates a new ObjectId, first inserts any embedded cards and
  addresses into their own collections, then upserts the customer document with
  their IDs. If the customer upsert fails it best-effort removes the attribute
  documents it just created (`cleanAttributes`) and returns the customer error.
  If only a card/address insert failed, the customer is still saved but an
  error is returned and the caller's struct is not updated with the new IDs.
- **CreateAddress / CreateCard** validate an optional `userid` (must be hex if
  non-empty), insert the document, and when a user ID is given add the new ID
  to the customer's array with `$addToSet`. An empty user ID creates an
  unowned record.
- **Delete(entity, id)** uses the URL entity segment directly as the collection
  name. For `customers` it loads the user and removes all of its addresses and
  cards (errors from those removals are ignored) before deleting the customer.
  For any other entity it first `$pull`s the ID from the field of the same name
  on *every* customer, then deletes the document.

### Reads

`GetUser`, `GetAddress` and `GetCard` reject non-hex IDs with
`"Invalid Id Hex"` before querying. List operations (`GetUsers`,
`GetAddresses`, `GetCards`) return the whole collection — there is no
pagination (marked TODO in source). `GetUserByName` is used by login.

### Failure semantics

All MongoDB errors (not found, invalid ID, duplicate key, unreachable server)
propagate as plain errors and surface as HTTP 500 at the transport layer (see
[HTTP API and Request Flow](http-api.md)). `Ping` is used by the health check.

## Seeded database image

`docker/user-db/Dockerfile` builds a `mongo:3` image whose data directory is
`/data/db-users`. At build time it starts `mongod`, runs
`scripts/mongo_create_insert.sh` (which executes every `*-create.js` and then
every `*-insert.js` against `localhost:27017/users`), shuts down, and declares
the directory a volume. `accounts-create.js` creates the three collections;
the insert scripts seed demo customers with pre-hashed passwords plus their
addresses and cards. See [Configuration, Build and Deployment](../operations/build-and-deploy.md).

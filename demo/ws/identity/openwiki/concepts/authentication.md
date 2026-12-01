---
type: concept
title: Login, Registration and Password Hashing
description: How the user service authenticates logins with HTTP Basic credentials and salted SHA-1 hashes, how registration and customer creation store passwords, and the security limitations of this scheme.
tags: [authentication, security, passwords, login, registration]
verified:
  - by: openwiki/0.9.0
    at: 2026-11-30T12:14:35.982Z
sources:
  - id: openwiki-source-8ed72e95c730b0b4741c01c4
    resource: repo://api/middlewares.go
  - id: openwiki-source-85ab9080a3ac21fb8cff1ec0
    resource: repo://api/service_test.go
  - id: openwiki-source-6c1a5bd9d5bde0b45d127d6c
    resource: repo://api/service.go
  - id: openwiki-source-c7082f786d2365ae82dc06af
    resource: repo://api/transport.go
  - id: openwiki-source-e9a458823a6ecc56ade57531
    resource: repo://users/users.go
generated: { by: "claude-code", at: "2026-11-30T12:14:35.982Z" }
---

# Login, Registration and Password Hashing

The user service is the identity store for the demo shop: it verifies
credentials and returns the customer record, but it does **not** issue
sessions or tokens — callers (typically a front-end service) manage sessions
themselves.

## Password storage

`users.User` holds `Password` and `Salt` fields that are persisted to MongoDB
(`bson:"password"`, `bson:"salt"`) but never serialised to JSON (`json:"-"`).

- **Salt** — `User.NewSalt()` sets the salt to the hex SHA-1 of the current
  Unix-nanosecond timestamp. `users.New()` always calls it.
- **Hash** — `calculatePassHash(pass, salt)` in `api/service.go` returns the hex
  SHA-1 of `salt + password`. `api/service_test.go` pins known hash values that
  match the seeded demo customers in `docker/user-db/scripts/customer-insert.js`.

## Login flow (`GET /login`)

1. `decodeLoginRequest` reads HTTP Basic credentials; if the header is missing
   the request fails immediately with `ErrUnauthorized` → **401**.
2. `fixedService.Login` loads the customer with `db.GetUserByName`. If the
   lookup fails (including "not found") that error is returned as-is, which the
   transport encodes as **500**, not 401.
3. The stored hash is compared with `calculatePassHash(password, user.Salt)`;
   a mismatch returns `ErrUnauthorized` → **401**.
4. On success the customer's addresses and cards are loaded
   (`db.GetUserAttributes`), card numbers are masked with `MaskCCs()` so only
   the last four digits are visible, and the user is returned as
   `{"user": {...}}`.

## Registration flows

There are two ways to create a customer:

- **`POST /register`** with `username`, `password`, `email`, `firstName`,
  `lastName`. `Register` creates a fresh user via `users.New()` (which
  generates a salt), hashes the password, and calls `db.CreateUser`. The
  response is `{"id": "<customer id>"}`.
- **`POST /customers`** with a full `users.User` JSON body (which may include
  embedded addresses and cards). `PostUser` regenerates the salt, hashes the
  supplied password and calls `db.CreateUser`, which also stores the embedded
  attributes (see [Persistence Layer and MongoDB Backend](../architecture/persistence.md)).

Usernames are unique because of the unique MongoDB index on
`customers.username`; a duplicate registration fails with a duplicate-key error
returned as HTTP 500.

`User.Validate()` (required first name, last name, username and password) exists
and is unit-tested, but neither registration path calls it, so empty fields are
accepted.

## Security caveats

- SHA-1 with a timestamp-derived salt is fast and not a modern password hash;
  treat it as demo-grade.
- `Email` is tagged `json:"-"`, so although it is accepted on register it is
  never returned in API responses, and it cannot be supplied through the JSON
  body of `POST /customers`.
- Read endpoints (`GET /customers`, `/cards`, `/addresses`) and `DELETE` are
  not authenticated; `GET /cards` returns unmasked card numbers. Only the login
  response masks cards. The logging middleware masks the card number it logs
  for `PostCard` and never logs passwords.

Related: [HTTP API and Request Flow](../architecture/http-api.md),
[Domain Model and HATEOAS Links](domain-model-and-hateoas.md).

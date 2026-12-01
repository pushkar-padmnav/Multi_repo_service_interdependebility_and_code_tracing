---
type: domain-model
title: Accounts, Authentication and Data Model
description: The users package models (User, Address, Card), which fields are exposed in JSON versus stored in BSON, salted SHA-1 password hashing used by login and registration, credit-card masking, and HATEOAS link generation.
tags: [domain, users, authentication, password-hashing, hateoas, data-model]
verified:
  - by: openwiki/0.9.0
    at: 2026-12-01T12:26:31.481Z
sources:
  - id: openwiki-source-6c1a5bd9d5bde0b45d127d6c
    resource: repo://api/service.go
  - id: openwiki-source-3a3a2f7bd1e66160ba79c516
    resource: repo://users/cards.go
  - id: openwiki-source-b6691e283887162693d3e502
    resource: repo://users/links.go
  - id: openwiki-source-e9a458823a6ecc56ade57531
    resource: repo://users/users.go
generated: { by: "claude-code", at: "2026-12-01T12:26:31.481Z" }
---

# Accounts, Authentication and Data Model

The `users` package holds the plain data types shared by the API and storage
layers, plus small helpers for salts, masking and HAL links. It has no
dependency on MongoDB; storage-specific wrappers live in `db/mongodb` (see
[Database and MongoDB](../persistence/database-and-mongodb.md)).

## Entities

### User (`users/users.go`)

| Field | JSON | BSON | Notes |
| --- | --- | --- | --- |
| FirstName / LastName | `firstName` / `lastName` | same | |
| Username | `username` | `username` | unique index in MongoDB |
| Email | hidden (`-`) | `email` | never returned by the API |
| Password | hidden | `password` (omitempty) | stores the salted hash |
| Salt | hidden | `salt` | per-user random salt |
| Addresses / Cards | hidden | not stored (`-`) | populated on demand; persisted as id arrays by the Mongo wrapper |
| UserID | `id` | not stored | derived from the Mongo `_id` |
| Links | `_links` | — | HAL links |

`users.New()` returns a user with empty (non-nil) address/card slices and a
freshly generated salt. `User.Validate()` checks that first name, last name,
username and password are non-empty, but it is only exercised by tests — no
request path calls it, so registration accepts empty fields.

### Address (`users/addresses.go`)

`street`, `number`, `country`, `city`, `postcode` (all `omitempty` in BSON),
plus `id` (not stored, derived from `_id`) and `_links`.

### Card (`users/cards.go`)

`longNum`, `expires`, `ccv`, `id` and `_links`. The card number and CCV are
stored and returned in clear by the card endpoints; masking is applied only on
login responses and in log lines (below).

## Passwords and login

Hashes are `hex(sha1(salt + password))`, computed by `calculatePassHash` in
`api/service.go`. Salts come from `User.NewSalt()`, which is itself
`hex(sha1(<current UnixNano time>))` — time-derived rather than drawn from a
cryptographic RNG.

- **Register** (`POST /register`) creates `users.New()` (new salt), hashes the
  supplied password, and stores the user.
- **PostUser** (`POST /customers`) calls `NewSalt()` and hashes the
  `password` field from the request body before storing.
- **Login** (`GET /login`, Basic Auth) loads the user by username, recomputes
  the hash with the stored salt and returns `ErrUnauthorized` (HTTP 401) on
  mismatch. A missing username surfaces as the storage "not found" error
  (HTTP 500), not 401. On success it loads the user's addresses and cards and
  masks card numbers before returning.

There is no session or token issued; the response is just the user document.
Seeded demo accounts and their plaintext passwords are noted in comments in
`docker/user-db/scripts/customer-insert.js`.

## Card masking

`Card.MaskCC()` replaces all but the last four characters of `LongNum` with
`*`; `User.MaskCCs()` applies it to every card. It assumes at least four
characters — a shorter number would panic on the negative repeat/slice.
The logging middleware masks a copy of the card before logging `PostCard`.

## HATEOAS links (`users/links.go`)

`Links` is a `map[string]Href` serialized as `{"<rel>": {"href": "..."}}`. URLs
take the form `http://<domain>/<collection>/<id>`, where `domain` comes from the
`-link-domain` flag (default `$HATEAOS`) and collection names map
`customer→customers`, `address→addresses`, `card→cards`.

- `AddCustomer(id)` sets `customer`, `self`, plus `addresses` and `cards` links
  (`http://<domain>/customers/<id>/addresses` etc.).
- `AddAddress(id)` / `AddCard(id)` set the entity link and `self`.

Link decoration is applied by both the `db` facade and the service on reads, so
every entity returned by the API carries `_links`.

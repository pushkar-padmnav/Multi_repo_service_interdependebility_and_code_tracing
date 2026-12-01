---
type: concept
title: Domain Model and HATEOAS Links
description: The User, Address and Card domain types in the users package, which fields are exposed in JSON versus stored in MongoDB, card masking and validation helpers, and how HAL-style _links are generated from the link-domain setting.
tags: [domain-model, users, hateoas, hal, links]
verified:
  - by: openwiki/0.9.0
    at: 2026-11-30T12:14:35.982Z
sources:
  - id: openwiki-source-63a6c17ce4e8e7ad99b9e859
    resource: repo://users/cards_test.go
  - id: openwiki-source-3a3a2f7bd1e66160ba79c516
    resource: repo://users/cards.go
  - id: openwiki-source-b6691e283887162693d3e502
    resource: repo://users/links.go
  - id: openwiki-source-f346ef9a06f701c06b97c573
    resource: repo://users/users_test.go
  - id: openwiki-source-e9a458823a6ecc56ade57531
    resource: repo://users/users.go
generated: { by: "claude-code", at: "2026-11-30T12:14:35.982Z" }
---

# Domain Model and HATEOAS Links

The `users` package holds the transport- and storage-neutral domain types. It
has no dependencies on other packages in the repository; `api`, `db` and
`db/mongodb` all build on it.

## Types and field exposure

Struct tags decide what reaches API clients (`json`) and what is persisted
(`bson`). The MongoDB wrapper types add the real `_id` and relationship arrays
(see [Persistence Layer and MongoDB Backend](../architecture/persistence.md)).

### `User`

| Field | JSON | BSON | Notes |
| --- | --- | --- | --- |
| `FirstName`, `LastName`, `Username` | yes | yes | |
| `Email` | **no** (`-`) | `email` | accepted by `/register`, never returned |
| `Password`, `Salt` | **no** | yes | see [Login, Registration and Password Hashing](authentication.md) |
| `Addresses`, `Cards` | **no** | **no** | populated in memory only; exposed through sub-resources |
| `UserID` | `id` | **no** | filled from the Mongo `_id` |
| `Links` | `_links` | `links` | HATEOAS links |

`users.New()` returns a user with empty (non-nil) address and card slices and a
freshly generated salt. `Validate()` checks that first name, last name,
username and password are non-empty, returning `"Error missing <Field>"`; it is
tested but not called by the service. `MaskCCs()` masks every card on the user.

### `Address`

`street`, `number`, `country`, `city`, `postcode`, plus `id` (JSON only) and
`_links`. Empty strings are omitted in BSON.

### `Card`

`longNum`, `expires`, `ccv`, plus `id` and `_links` (both JSON only — links are
not stored for cards). `MaskCC()` replaces all but the last four characters of
`LongNum` with `*`; it assumes the number has at least four characters and will
panic on a shorter value.

## HATEOAS links

`users/links.go` produces HAL-style `_links` maps (`Links` is
`map[string]Href`). URLs have the form `http://<domain>/<collection>/<id>`,
where `<domain>` comes from the `-link-domain` flag (default `$HATEAOS`; the
Docker images set it to `user`) and the collection is looked up from a fixed
entity map (`customer → customers`, `address → addresses`, `card → cards`).

- `AddLink(ent, id)` **replaces** the map with two entries, `<ent>` and
  `self`, pointing at the same URL.
- `AddCustomer(id)` additionally adds `addresses` and `cards` links of the form
  `http://<domain>/customers/<id>/addresses|cards`, matching the customer
  sub-resource routes in [HTTP API and Request Flow](../architecture/http-api.md).
- `AddAddress` / `AddCard` add only the entity and `self` links.

Links are attached by the `AddLinks()` methods on each type, which are called
from the `db` facade and the service layer whenever entities are returned.

`Href` wraps the URL in an unexported embedded `string` field tagged
`json:"href"`. Go releases before 1.10 (the Dockerfiles build with Go 1.7)
serialise such fields as `{"href": "..."}`; newer Go versions ignore embedded
unexported non-struct fields, so a rebuild with a modern toolchain would emit
empty link objects.

## Tests

`users/users_test.go`, `addresses_test.go` and `cards_test.go` cover `New`,
`Validate`, card masking and the generated link URLs (by setting the
package-level `domain` directly).

---
type: operations
title: Build, Packaging and Deployment
description: How the inventory service and its seeded MySQL image are built (multi-stage Docker, gvt vendoring, build.sh, Makefile, Cloud Build) and run locally with docker-compose, including runtime flags, ports, and known inconsistencies.
tags: [inventory, docker, docker-compose, build, deployment, cloud-build, mysql]
verified:
  - by: openwiki/0.9.0
    at: 2026-11-30T12:14:35.185Z
sources:
  - id: openwiki-source-28c75502134f6cf8f836bf77
    resource: repo://cloudbuild.yaml
  - id: openwiki-source-9cd86c662ef544634b52e8e2
    resource: repo://cmd/inventorysvc/main.go
  - id: openwiki-source-ae4e589234101312279935be
    resource: repo://docker-compose-zipkin.yml
  - id: openwiki-source-b79fbbd921df689b4bbdc82f
    resource: repo://docker-compose.yml
  - id: openwiki-source-f6d7c9b24c1bf024a59bbb57
    resource: repo://docker/inventory-db/data/dump.sql
  - id: openwiki-source-4ffd054cb5cded29602f2a67
    resource: repo://docker/inventory-db/Dockerfile
  - id: openwiki-source-104a786bc9b7ea8e1e6f0892
    resource: repo://docker/inventory/Dockerfile
  - id: openwiki-source-012f2c78e3b1446dfc35803f
    resource: repo://Makefile
  - id: openwiki-source-c6de6b83c3a4b484051ea168
    resource: repo://scripts/build.sh
generated: { by: "claude-code", at: "2026-11-30T12:14:35.185Z" }
---

# Build, Packaging and Deployment

The service ships as two container images: the Go application
(`acmedemo/inventory`) and a MySQL 5.7 database pre-seeded with the catalog
(`acmedemo/inventory-db`).

## Application image (`docker/inventory/Dockerfile`)

A two-stage build:

1. **Builder** (`golang:1.7`): copies the repository into
   `$GOPATH/src/github.com/microservices-demo/inventory`, installs `gvt`, runs
   `gvt restore` to fetch vendored dependencies from `vendor/manifest`, and builds
   a static binary (`CGO_ENABLED=0`) from `cmd/inventorysvc` to `/app`.
2. **Runtime** (`alpine:3.4`): creates an unprivileged `myuser` (UID/GID 10001),
   copies `/app` and an `images/` directory to `/images/`, chowns both, and runs
   as that user. OCI label-schema labels record `BUILD_DATE`, `BUILD_VERSION`,
   and `COMMIT` build args.

The image starts `/app -port=8080` and declares `EXPOSE 8080`. The `-images` flag
is not set, so the binary uses its default `./images/`, which resolves to
`/images/` because the working directory is `/`.

The Go import path is `github.com/microservices-demo/inventory`, so the builder
must place sources at that GOPATH location. `vendor/manifest` and `images/` are
not tracked in this repository; they must be present in the build context for
`gvt restore` and the image `COPY` to succeed.

## Database image (`docker/inventory-db/Dockerfile`)

`FROM mysql:5.7` with `data/dump.sql` copied into `/docker-entrypoint-initdb.d/`.
On first start MySQL runs the dump, which creates `inventory_user` /
`default_password` with full rights on `lampsdb`, creates the `lamp`, `tag`, and
`lamp_tag` tables, and inserts the sample catalog. Database name and root
password come from the runtime environment (`MYSQL_DATABASE=lampsdb`). Schema
details are in [Catalog Data Model and Queries](../architecture/catalog-queries.md).

## Runtime configuration

| Flag | Default | Notes |
| --- | --- | --- |
| `-port` | `80` | Image overrides to `8080`. |
| `-images` | `./images/` | Static image directory served at `/inventory/images/`. |
| `-DSN` | `inventory_user:default_password@tcp(inventory-db:3306)/lampsdb` | Matches the account created by `dump.sql`; relies on the DB host being named `inventory-db`. |
| `-zipkin` | `$ZIPKIN` | Empty disables tracing. See [Observability](observability.md). |

Credentials are baked into both the default DSN and the seed SQL; override `-DSN`
for anything beyond a demo.

## docker-compose stacks

- `docker-compose.yml` builds and runs `inventory` and `inventory-db`. The app
  container drops all capabilities except `NET_BIND_SERVICE` and has a read-only
  root filesystem. The DB uses `MYSQL_ALLOW_EMPTY_PASSWORD=true` and
  `MYSQL_ROOT_PASSWORD` from the host environment.
- `docker-compose-zipkin.yml` adds `ZIPKIN=http://zipkin:9411/api/v1/spans` to the
  app, an `openzipkin/zipkin` server on port 9411, and a `zipkinseed` Alpine
  container that, after 10 seconds, requests `/health`, `/inventory`,
  `/inventory/size`, and `/tags` to produce sample traces.

**Port mismatch:** both compose files publish `8080:80`, but the image runs the
server on 8080, so the published host port does not reach the listener unless
the command is overridden. The container tests also probe port 80 (see
[Testing Strategy](../testing/test-strategy.md)).

## Build scripts

- `scripts/build.sh` requires `GROUP` and `COMMIT` env vars. It stages `docker/`,
  `images/`, `cmd/`, the top-level `*.go` files, and `vendor/manifest` into a
  temporary `build/` directory, builds `${GROUP}/inventory:${COMMIT}` and
  `${GROUP}/inventory-db:${COMMIT}`, then deletes `build/`. `BUILD_VERSION` is
  hard-coded to `0.0.2-SNAPSHOT`.
- `Makefile`:
  - `test` (default): `GROUP=acmedemo COMMIT=test ./scripts/build.sh`, then the
    Python unit and container test suites.
  - `release`: `docker build -t acmedemo/inventory -f ./docker/inventory/Dockerfile .`
  - `dockertravisbuild`: legacy Travis flow referencing a `build` target,
    `docker/inventory/Dockerfile-release`, and `scripts/push.sh`, none of which
    exist in this repository.

## Cloud Build (`cloudbuild.yaml`)

Google Cloud Build builds `docker/inventory/Dockerfile` from the repository root,
using `gcr.io/lamp-shop-releases/inventory:latest` as cache, and pushes three tags
to that registry: `$BRANCH_NAME-$SHORT_SHA`, `$COMMIT_SHA`, and `latest`. Only the
application image is built there; the DB image is not. `.gcloudignore` excludes
`.git`, `.gitignore`, and gitignored files from the upload.

---
type: operations
title: Build, containers and CI
description: How the front-end is packaged as a Docker image, the Makefile development targets, the build/push scripts and container smoke test, and the GitHub Actions, Travis and Shippable pipelines.
tags: [docker, ci, makefile, github-actions, travis, deployment]
verified:
  - by: openwiki/0.9.0
    at: 2026-12-01T12:33:13.254Z
sources:
  - id: openwiki-source-ee3ea3bd39689f7e4f5dc7c6
    resource: repo://.github/workflows/main.yml
  - id: openwiki-source-bb1ebe868e35e9e500714501
    resource: repo://Dockerfile
  - id: openwiki-source-012f2c78e3b1446dfc35803f
    resource: repo://Makefile
  - id: openwiki-source-6a88e1c03e1a7433cfd9418b
    resource: repo://scripts/push.sh
  - id: openwiki-source-3d659186967bed5fcdf894b3
    resource: repo://test/container.sh
  - id: openwiki-source-1b85da12fdbe40dbfd2c2804
    resource: repo://test/Dockerfile
generated: { by: "claude-code", at: "2026-12-01T12:33:13.254Z" }
---

# Build, containers and CI

## Production image (`Dockerfile`)

- Base `node:10-alpine`; sets `NODE_ENV=production`, `PORT=8079`, and
  `EXPOSE 8079`.
- Creates an unprivileged `myuser` and runs as that user.
- Copies `package.json` and `yarn.lock`, runs `yarn install`, then copies the
  source and starts with `npm start` (`node server.js`).

Because `NODE_ENV=production`, the development-only `?custId=` identity
override is disabled in the image. Set `SESSION_REDIS` to use the Redis
session store at host `session-db` (see
[Sessions and customer identity](../architecture/sessions-and-identity.md)).

## Makefile workflow

The Makefile uses a separate **test image** (`test/Dockerfile`, `node:4-alpine`
plus PhantomJS and CasperJS) tagged `front-end`, and bind-mounts the working
tree into it.

| Target | Effect |
|---|---|
| `test-image` | Build the test/dev image from `test/Dockerfile`. |
| `compose` / `kill-compose` | Start/stop the backend stack in `test/docker-compose.yml`. |
| `deps` | `npm install` inside the container. |
| `server` | Run `npm start` in a container named `front-end` with `NODE_ENV=development`, `PORT=8080`, published on 8080, on network `test_default`. |
| `up` | `compose test-image deps server`. |
| `dev` | `clean test-image server`. |
| `down` | `kill-server kill-compose`. |
| `test` | Unit tests (`npm test`) inside the test image. |
| `e2e` | `test/e2e/runner.sh` inside the test image on `test_default`. |
| `clean` | Remove the `front-end` container and image. |

`DOCKER_IFLAG` drops the TTY flag when running under GitHub Actions.

## Scripts

- `scripts/build.sh` — requires `GROUP` and `COMMIT`; builds
  `${GROUP}/front-end:${COMMIT}` (using `sudo docker` on Linux).
- `test/container.sh` — container smoke test: runs the image with host port
  8080 → container 8079, retries `curl --head http://localhost:8080/` up to 5
  times one second apart, removes the container, and exits non-zero on
  failure.
- `scripts/push.sh` — requires `GROUP` and `COMMIT`; on Travis `master`
  (non-PR) pushes tag `master-<first 8 chars of commit>`; on a Travis tag
  pushes that tag and `latest`. `docker push` is retried in a loop until it
  succeeds.

## CI pipelines

- **GitHub Actions** (`.github/workflows/main.yml`, workflow `ci`): on every
  push/PR — set up Node 4.x, `npm install`, `make test`, build the image
  (`weaveworksdemos/front-end`, tagged with ref and SHA, not pushed), run
  `test/container.sh`, then push to Docker Hub only for `v*` tags or
  `master`.
- **Travis** (`.travis.yml`): Node 4.8.1; `make test`; on success (when
  `DOCKER_PASS` is available) build, smoke-test and push via the scripts.
- **Shippable** (`shippable.yml`): legacy pipeline running
  `npm run-script coverage` (Cobertura + JUnit reports) and pushing to AWS
  ECR.

Note the runtime image uses Node 10 while CI and the test image use Node 4.

Related: [Test suites](../testing/test-suites.md), [Quickstart](../quickstart.md).

---
type: operations
title: Build, run and deploy
description: How the front-end is packaged as a Docker image, run locally against the compose backend stack via Makefile targets, configured through environment variables, and built and pushed by the Shippable CI pipeline.
tags: [operations, docker, makefile, ci, deployment, configuration]
verified:
  - by: openwiki/0.9.0
    at: 2026-11-30T12:14:36.868Z
sources:
  - id: openwiki-source-bb1ebe868e35e9e500714501
    resource: repo://Dockerfile
  - id: openwiki-source-012f2c78e3b1446dfc35803f
    resource: repo://Makefile
  - id: openwiki-source-6a88e1c03e1a7433cfd9418b
    resource: repo://scripts/push.sh
  - id: openwiki-source-4272f967c2f0587deedf38e0
    resource: repo://shippable.yml
  - id: openwiki-source-3d659186967bed5fcdf894b3
    resource: repo://test/container.sh
generated: { by: "claude-code", at: "2026-11-30T12:14:36.868Z" }
---

# Build, run and deploy

## Runtime configuration

| Variable / flag | Effect | Default |
| --- | --- | --- |
| `PORT` | Listening port | `8079` |
| `NODE_ENV` | `development` enables the `?custId=` override in `getCustomerId` | Image: `production` |
| `SESSION_REDIS` | Any value switches sessions to Redis at host `session-db` | unset (in-memory) |
| `--domain=<suffix>` (CLI) | Appended to backend hostnames | none |

Details: [server composition](../architecture/server-composition.md),
[backend service endpoints](../architecture/backend-service-endpoints.md),
[customer identity](../concepts/customer-identity-and-sessions.md).

With the default in-memory session store, sessions (and therefore login state and
anonymous baskets keyed by session id) are per-process and lost on restart; running
more than one replica needs `SESSION_REDIS` and a reachable `session-db`.

## Production image (`Dockerfile`)

- Base `node:10-alpine`; sets `NODE_ENV=production`, `PORT=8079`, `EXPOSE 8079`.
- Creates an unprivileged `myuser`, copies `package.json` and `yarn.lock` first and
  runs `yarn install` as that user (dependency layer caching), then copies the
  source.
- Starts with `npm start` (`node server.js`).

## Local development (`Makefile`)

The Makefile uses a separate image built from `test/Dockerfile` (`node:4-alpine`
with PhantomJS and CasperJS) tagged `front-end`, and mounts the working tree at
`/usr/src/app`.

| Target | What it does |
| --- | --- |
| `make up` | `compose` + `test-image` + `deps` + `server`. |
| `make compose` | `docker-compose -f test/docker-compose.yml up -d` — starts the backend microservices and databases. |
| `make deps` | `npm install` inside the container. |
| `make server` | Runs `npm start` detached with `NODE_ENV=development`, `PORT=8080`, published on `8080`, on network `test_default` so backend hostnames resolve. |
| `make dev` | `clean` + `test-image` + `server`. |
| `make test` | Unit tests (`npm test`) in the container. |
| `make e2e` | Runs `test/e2e/runner.sh` on `test_default` against `http://front-end:8080`. |
| `make down` / `kill-server` / `kill-compose` / `clean` | Tear down the container, compose stack and image. |

`DOCKER_IFLAG` drops the `-t` flag under GitHub Actions so `make test` works
without a TTY.

The compose stack (`test/docker-compose.yml`) runs `acmedemo/*` images for
inventory, baskets, orders, user, dispatch, fulfil-worker, billing (with
`-decline=999`) and an edge-router, plus MySQL/Mongo databases and RabbitMQ.

## CI and image publishing

`shippable.yml` defines the pipeline:

1. `npm install` and `npm run-script coverage` (istanbul Cobertura coverage plus a
   JUnit report in `results/test-results.xml`), copied into `shippable/` for the
   dashboard.
2. On success, `scripts/build.sh` builds `${GROUP}/front-end:${COMMIT}` (using
   `sudo docker` on Linux). `GROUP` is an AWS ECR registry.
3. `scripts/push.sh` pushes tags:
   - on `master` non-PR builds: `master-<first 8 chars of COMMIT>`;
   - on tag builds: the tag name and `latest`.
   The `push` helper retries `docker push` in a loop until it succeeds.
4. A webhook (`trigger-img-front-end`) fires on successful master builds.

Both scripts exit early if `GROUP` or `COMMIT` is unset. Note that `push.sh` keys off
`TRAVIS_BRANCH`, `TRAVIS_PULL_REQUEST` and `TRAVIS_TAG`, and builds the repository
name from `${GROUP}/${REPO}` (Shippable sets `REPO=front-end`), whereas `build.sh`
hard-codes `front-end`.

`test/container.sh` is a smoke test: it starts the built image on host port 8080
and passes if `curl --head http://localhost:8080/` succeeds within five tries.
See [test strategy](../testing/test-strategy.md).

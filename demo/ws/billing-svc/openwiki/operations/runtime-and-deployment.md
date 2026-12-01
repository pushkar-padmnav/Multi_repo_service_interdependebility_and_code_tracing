---
type: operations
title: Runtime Configuration and Deployment
description: How the billingsvc binary is configured (flags, ZIPKIN), how it chooses a tracer, starts and shuts down, and how the service is built into Docker images, run with docker-compose (optionally with Zipkin), and pushed by CI scripts.
tags: [operations, configuration, docker, zipkin, deployment, ci]
verified:
  - by: openwiki/0.9.0
    at: 2026-11-30T12:14:36.163Z
sources:
  - id: openwiki-source-b2f967f8b921648528725879
    resource: repo://cmd/billingsvc/main.go
  - id: openwiki-source-ae4e589234101312279935be
    resource: repo://docker-compose-zipkin.yml
  - id: openwiki-source-b79fbbd921df689b4bbdc82f
    resource: repo://docker-compose.yml
  - id: openwiki-source-c6de6b83c3a4b484051ea168
    resource: repo://scripts/build.sh
  - id: openwiki-source-6a88e1c03e1a7433cfd9418b
    resource: repo://scripts/push.sh
generated: { by: "claude-code", at: "2026-11-30T12:14:36.163Z" }
---

# Runtime Configuration and Deployment

## Entrypoint

<!-- openwiki: broken internal link [/openwiki/testing/test-strategy.md] link "/openwiki/testing/test-strategy.md" is root-absolute, which no real consumer resolves against the repository root (not a coding agent reading the page, not GitHub's Markdown renderer, not a local viewer); use a path relative to this file instead. Fix the href or restore the target, then delete this comment. -->
The executable is `cmd/billingsvc/main.go` (package `main`, service name constant `billing`). It imports the library package as `github.com/microservices-demo/billing`, so builds expect the code at that import path (the Go unit-test container mounts it there; see [Testing Strategy](/openwiki/testing/test-strategy.md)). Dependencies are vendored via a `vendor/manifest` file that is referenced by the build script but not committed here.

## Configuration

| Flag | Default | Meaning |
| --- | --- | --- |
| `-port` | `8080` | TCP port for the HTTP listener (binds `:<port>` on all interfaces). |
| `-zipkin` | value of `$ZIPKIN` | Zipkin HTTP collector URL; empty disables tracing. |
<!-- openwiki: broken internal link [/openwiki/concepts/billing-authorisation.md] link "/openwiki/concepts/billing-authorisation.md" is root-absolute, which no real consumer resolves against the repository root (not a coding agent reading the page, not GitHub's Markdown renderer, not a local viewer); use a path relative to this file instead. Fix the href or restore the target, then delete this comment. -->
| `-decline` | `105` | Authorise amounts up to and including this value; decline above it (see [Billing Authorisation Rules](/openwiki/concepts/billing-authorisation.md)). |

There is no config file; all other behaviour is hard-coded.

## Startup sequence

1. Parse flags and build a logfmt stderr logger.
2. Determine the local IP by "dialing" UDP `8.8.8.8:80` and reading the local address. This is done unconditionally, and if it fails (no route available, e.g. in a network-isolated sandbox) the process logs the error and exits with status 1 – even when tracing is disabled.
3. Select a tracer: `NoopTracer` when the Zipkin address is empty; otherwise a Zipkin HTTP collector plus `zipkin.NewTracer` whose recorder identifies the host as `host:port`. Collector or tracer construction failure exits with status 1. The chosen tracer is installed with `stdopentracing.InitGlobalTracer`.
<!-- openwiki: broken internal link [/openwiki/architecture/request-pipeline.md] link "/openwiki/architecture/request-pipeline.md" is root-absolute, which no real consumer resolves against the repository root (not a coding agent reading the page, not GitHub's Markdown renderer, not a local viewer); use a path relative to this file instead. Fix the href or restore the target, then delete this comment. -->
4. Call `billing.WireUp(ctx, decline, tracer, "billing")` to build the handler (see [HTTP Request Pipeline](/openwiki/architecture/request-pipeline.md)).
5. Start `http.ListenAndServe` in a goroutine and a signal watcher for `SIGINT`/`SIGTERM` in another; both report into one error channel.

The process logs `exit=<reason>` and returns on the first value received — either a listener error or a signal. There is no graceful drain: in-flight requests are not awaited. Note the recorder's host string formats the `port` flag pointer with `%v`, so it records a pointer address rather than the port number.

## Docker images and compose

The Dockerfiles (`docker/billing/Dockerfile` and `Dockerfile-release`) live under `docker/billing/`, which is git-ignored, so they are produced or supplied outside this repository. The image name is `acmedemo/billing` (with `-dev` for the build image).

`docker-compose.yml` builds and runs the `billing` service; `docker-compose-zipkin.yml` runs the prebuilt image next to an `openzipkin/zipkin` container and sets `ZIPKIN=http://zipkin:9411/api/v1/spans`. Both:

- publish host port `8082` to container port `80` (so the image must start the binary with `-port=80`; the default 8080 would not match);
- drop all Linux capabilities, adding back only `NET_BIND_SERVICE` (needed to bind port 80);
- run with a read-only root filesystem and `restart: always`.

The Zipkin container is likewise read-only with a `noexec,nosuid` tmpfs on `/tmp`, exposes `9411`, and adds `CHOWN`, `SETGID`, `SETUID`.

## Build and push scripts

`scripts/build.sh` requires `GROUP` and `COMMIT` environment variables (exits 1 otherwise) and uses `sudo docker` except on macOS. It:

1. copies `cmd/`, the root `*.go` files and `vendor/manifest` into `docker/billing/`;
2. builds `${GROUP}/billing-dev` from `Dockerfile`, extracts `/app` from a temporary container into `docker/billing/app`;
3. builds the release image `${GROUP}/billing:${COMMIT}` from `Dockerfile-release`.

The `mkdir docker/billing/vendor` step fails if the directory already exists, and `set -e` aborts the script, so repeated local builds need that directory cleaned first.

`scripts/push.sh` also requires `GROUP` and `COMMIT`. For every directory under `docker/`, it retags `${GROUP}/<dir>:${COMMIT}` and pushes, retrying `docker push` in an unbounded loop until it succeeds. It pushes:

- `master-<first 8 chars of COMMIT>` when `TRAVIS_BRANCH=master` and not a pull request;
- `<TRAVIS_TAG>` and `latest` when building a Git tag.

The `Makefile` provides `test` (default: build then run Python test suites), `release` (build release image directly) and `copy` (extract `/app` from the dev image).

## Related pages

<!-- openwiki: broken internal link [/openwiki/architecture/request-pipeline.md] link "/openwiki/architecture/request-pipeline.md" is root-absolute, which no real consumer resolves against the repository root (not a coding agent reading the page, not GitHub's Markdown renderer, not a local viewer); use a path relative to this file instead. Fix the href or restore the target, then delete this comment. -->
- [HTTP Request Pipeline](/openwiki/architecture/request-pipeline.md)
<!-- openwiki: broken internal link [/openwiki/testing/test-strategy.md] link "/openwiki/testing/test-strategy.md" is root-absolute, which no real consumer resolves against the repository root (not a coding agent reading the page, not GitHub's Markdown renderer, not a local viewer); use a path relative to this file instead. Fix the href or restore the target, then delete this comment. -->
- [Testing Strategy](/openwiki/testing/test-strategy.md)

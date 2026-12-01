---
type: architecture
title: Docker Worker Spawner
description: DockerSpawner launches short-lived worker containers through the docker-java client on a fixed thread pool; it is wired into the dispatch handler but currently not invoked.
tags: [docker, docker-java, worker, containers, concurrency]
verified:
  - by: openwiki/0.9.0
    at: 2026-11-30T12:14:35.284Z
sources:
  - id: openwiki-source-2832003446d400615b64838f
    resource: repo://src/main/java/works/acme/lamps/fulfilworker/DispatchTaskHandler.java
  - id: openwiki-source-2360696bf06bcdff5b485a22
    resource: repo://src/main/java/works/acme/lamps/fulfilworker/DockerSpawner.java
generated: { by: "claude-code", at: "2026-11-30T12:14:35.284Z" }
---

# Docker Worker Spawner

`DockerSpawner` (`src/main/java/works/acme/lamps/fulfilworker/DockerSpawner.java`) is a Spring `@Component` intended to fulfil each dispatch task by launching a separate worker container. It uses the `com.github.docker-java:docker-java:3.0.0` client declared in `pom.xml`.

## Current status: dormant

`DispatchTaskHandler` autowires a `DockerSpawner`, but its `docker.init()` and `docker.spawn()` calls are commented out. In the current code no container is ever created, the Docker client is never built, and no image is pulled. The bean is still instantiated at startup (construction does nothing that touches Docker), so the service starts without access to a Docker daemon. See [Dispatch Queue Consumer](dispatch-queue-consumer.md) for the message path that would trigger it.

## Hardcoded settings

| Field | Value | Meaning |
|---|---|---|
| `imageName` | `acmedemo/worker` | Worker image |
| `imageVersion` | `latest` | Image tag |
| `networkId` | `acmedemo_backoffice` | Docker network mode for spawned containers |
| `poolSize` | `50` | Fixed thread pool size |

None of these are externalized to properties; changing them requires a code change.

## Lifecycle

### `init()`

Lazy and idempotent per field:

1. If no client exists, build one from `DockerClientConfig.createDefaultConfigBuilder()` — i.e. docker-java's defaults and environment (`DOCKER_HOST`, etc.) — and synchronously pull `acmedemo/worker:latest`, blocking until the pull succeeds (`awaitSuccess()` throws on failure).
2. If no executor exists, create `Executors.newFixedThreadPool(50)`.

`init()` is not synchronized; concurrent first calls could build two clients.

### `spawn()`

Submits a task to the pool and returns immediately. The task:

1. Creates a container from `acmedemo/worker:latest` on network `acmedemo_backoffice` with command `ping rabbitmq` (a placeholder workload).
2. Starts it and logs the container id.
3. **Sleeps 40 seconds** on the pool thread (a `TODO` notes it should await container completion instead).
4. Stops the container; a `DockerException` here is logged at info as "already stopped (expected)".
5. Removes the container.

Any other exception is caught and logged at error level; the dispatch message is not affected because `spawn()` is fire-and-forget. `spawn()` must be preceded by `init()`, otherwise `dockerPool` is null and the call throws `NullPointerException` in the caller.

## Operational consequences

- Each spawn occupies a pool thread for at least 40 s, so throughput is capped at roughly 50 concurrent workers; further spawns queue in the executor's unbounded queue.
- If the JVM exits during the sleep, containers are left running/unremoved.
- The process needs access to a Docker daemon (typically a mounted Docker socket) and the `acmedemo_backoffice` network must exist.

## Extension seams

To re-enable spawning, uncomment the calls in `DispatchTaskHandler.handleMessage`, and consider passing shipment data into the container command, externalizing the image/network/pool settings, and replacing the fixed sleep with a container wait.

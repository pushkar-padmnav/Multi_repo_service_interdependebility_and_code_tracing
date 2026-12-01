---
type: component
title: Docker worker spawner
description: DockerSpawner, the currently disabled component that pulls weaveworksdemos/worker and launches short-lived containers on the weavedemo_backoffice network to simulate shipping work.
tags: [docker, workers, docker-java, deprecated]
verified:
  - by: openwiki/0.9.0
    at: 2026-12-01T12:29:48.485Z
sources:
  - id: openwiki-source-e71bf363a3cb52fdf684f3b3
    resource: repo://src/main/java/works/weave/socks/queuemaster/DockerSpawner.java
  - id: openwiki-source-0543f9d96696bc9cc682b545
    resource: repo://src/main/java/works/weave/socks/queuemaster/ShippingTaskHandler.java
generated: { by: "claude-code", at: "2026-12-01T12:29:48.485Z" }
---

# Docker worker spawner

`DockerSpawner` is a Spring `@Component` that was designed to start one short-lived "worker" container per shipping task. Its only purpose was to make the demo look busy in Weave Scope. The README's redesign notes plan to remove it.

**Current status: dormant.** `ShippingTaskHandler` has `DockerSpawner` injected, but the `docker.init()` and `docker.spawn()` calls in `handleMessage` are commented out. Nothing else calls the spawner, so no Docker activity happens at runtime. The bean is still created at startup, but its constructor does nothing; all the work happens in `init()`.

## Hard-coded settings

| Field | Value |
|---|---|
| `imageName` | `weaveworksdemos/worker` |
| `imageVersion` | `latest` |
| `networkId` | `weavedemo_backoffice` |
| `poolSize` | `50` threads |

None of these settings can be changed through Spring configuration.

## Lifecycle if re-enabled

### `init()`

`init()` is meant to be called before `spawn()`. It is idempotent: each step below runs only if it has not run before.

- **Docker client.** If no client exists, it builds a `DockerClient` from docker-java's default config. That config reads `DOCKER_HOST` and related settings, or falls back to the local socket. It then pulls `weaveworksdemos/worker:latest` and blocks until the pull succeeds.
- **Thread pool.** If no pool exists, it creates a fixed thread pool of 50 threads.

### `spawn()`

`spawn()` submits a task to the thread pool. The task:

1. Creates a container from `weaveworksdemos/worker:latest` on network `weavedemo_backoffice`. The container command is `ping rabbitmq`.
2. Starts the container and logs its id.
3. Sleeps for **40 seconds**. There is a TODO to wait on the container instead.
4. Stops the container. A `DockerException` here is logged as "already stopped", which is expected.
5. Removes the container.
6. Logs any other exception as an error and swallows it, so the listener thread never sees a failure.

## Consequences

- **Throughput.** Each task holds a pool thread for about 40 seconds. With 50 threads, the spawner can run at most 50 workers at once. Extra tasks wait in the executor's unbounded queue. `spawn()` returns immediately, so message acknowledgement is not tied to the worker finishing.
- **Docker access.** Running the spawner requires the queue-master container to have access to a Docker daemon (for example, a mounted `/var/run/docker.sock`) and the `weavedemo_backoffice` network.
- **Thread-safety.** `init()` is not synchronized. Concurrent first calls could create the client or pool twice.

See [Shipping task consumer](../messaging/shipping-task-consumer.md) for the message path that would drive the spawner.

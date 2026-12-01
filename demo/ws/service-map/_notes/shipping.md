# Review: shipping (supporting) → queue-master (worker): messaging

Summary (10 lines):
1. shipping publishes `Shipment` JSON `{id, name}` with `convertAndSend("shipping-task", …)`, which goes to the default exchange with routing key `shipping-task`.
2. queue-master consumes queue `shipping-task` (listener container), with default type `works.weave.socks.shipping.entities.Shipment`.
3. Both declare the same non-durable queue, topic exchange `shipping-task-exchange` and binding key `shipping-task`, and both connect to broker host `rabbitmq` with guest/guest.
4. Script: destination match + payload fit 1.0 → **proven**. queue-master keeps the publisher's `Shipment` package name so that the type-id headers resolve.
5. No unmatched publishers. No other consumer is documented (open question carried over).
6. Failure: publish errors are swallowed and POST still returns 201, so shipments are lost when the broker is down. The queue is non-durable (lost on broker restart). The consumer uses default ack/requeue.
7. queue-master only logs `Received shipment task: <name>`. The Docker spawning is commented out.
8. shipping makes no HTTP calls. queue-master makes none either (Docker daemon dormant).
9. The broker `rabbitmq` is modelled as external node `external:rabbitmq`.
10. shipping is reached only by orders (proven).

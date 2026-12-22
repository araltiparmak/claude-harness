<!-- Example of a story. The SVGs are not in git: render outbox.d2 and outage.d2 into this file's folder first. -->
# An order can no longer be saved without its event

Today Orders saves the order, then publishes the event. If it crashes between the two, Billing never sends an invoice.

## Save both together, publish later

Green is new, red is removed.

![Orders saves the order and its event in one database transaction. A new relay reads unsent events and publishes them to the order-events topic, which delivers them to Billing. Orders no longer publishes directly.](./outbox.svg)

1. One transaction: both are saved, or neither. `orders/create.ts`
2. If the relay stops, events wait in the table. `relay/poll.ts`
3. Marked as sent only after SNS confirms. A crash here sends it **twice**, never zero times. `relay/publish.ts`
4. Billing skips an event id it has already seen. `billing/on-order.ts`

## When SNS is down, events wait

![The relay fails to publish while SNS is down, and the event stays unsent. The relay reads it again, publishes it, gets a confirmation and marks it as sent.](./outage.svg)

## What it costs

- About one second of delay.
- One more process to run. Alarm: an event unsent for over a minute.
- Every new consumer must handle repeats.

**Not chosen:** change data capture. No relay to run, but every consumer depends on our table's columns.

**Open:** when do we delete sent events?

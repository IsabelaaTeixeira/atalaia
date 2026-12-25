# Payments stuck

**Alert:** `PaymentsStuck`. Some payment has waited more than 5 minutes for a decision. A normal one takes less than a second.

## What customers see

The payment was accepted, but stays `pending`. No money is lost and nothing is charged twice: the payment is stored, and its message is only removed after a decision.

## Investigate

Follow the path of the payment. The first step that fails is the cause.

To follow one payment through both services, search the logs for `{service_name=~".+"} | payment_id="<id>"`. A payment that ended has three lines: created, authorized and decided. The missing one shows where it stopped.

1. **Outbox to queue.** Search the logs of `payments-api` for `messages not relayed`. If it appears, the queue does not answer or access to it was denied.
2. **Queue to authorizer.** Is **Payments decided per minute** at zero? See whether the authorizer is running and read its logs.
3. **Authorizer to payments-api.** Search the logs of the authorizer for `decision not saved, will retry`. It calls the internal port 8081.
4. **A single payment.** If others are being decided, only one message has a problem. After several attempts, the queue moves it to the dead-letter queue. Read it there.

## Stop the damage

- Authorizer stopped after a deployment: revert the commit in `atalaia-gitops`.
- Queue unavailable: nothing to do in the services. They resume on their own, and the outbox sends what was kept.
- Messages in the dead-letter queue: fix the cause first, then move them back. Processing a message twice is safe.

## Confirm that it ended

**Age of the oldest undecided payment** goes back to nearly zero.

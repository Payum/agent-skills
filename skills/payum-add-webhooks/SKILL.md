---
name: payum-add-webhooks
description: Wires payment notifications (webhooks, IPN, notify URLs) into an application that already takes payments with Payum 2. It sets up the route the provider calls, signature verification with the webhook secret read from the environment, and updates to the app's orders, invoices or subscriptions when a payment's status changes. Works for Symfony apps through PayumBundle and for plain PHP apps or other frameworks through a notify script, Payum::notify() or Payum::webhook(). Use it whenever someone wants to receive Stripe, PayPal, Mollie or other provider webhooks or IPN with Payum, asks why payments stay pending or bank transfers and 3-D Secure payments never get marked paid, wants a notify URL or webhook endpoint, wants to verify webhook signatures, or wants to handle webhooks on a queue. Do not use it for apps with no Payum yet (payum-install-symfony), for upgrading Payum 1.x (payum-upgrade-symfony), or for writing a gateway's own notify handler (payum-create-gateway).
license: MIT
compatibility: Payum 2.x (payum/core ^2.0), PHP 8.1+, Composer; Symfony apps need payum/payum-bundle with 2.x support. Needs network access to payum.dev for the current docs.
---

# Add payment notifications to a Payum application

Make the payment provider's calls reach the application. The provider calls a URL. Payum checks that the
message really came from the provider, records the new status on the payment, and the app's own records
(orders, invoices, subscriptions) follow. Without this, any payment that completes after the customer
leaves the provider's page never reaches the app: bank transfers, 3-D Secure, SEPA, refunds,
chargebacks.

The work is five steps:

1. Read the current docs.
2. Inspect the application and its gateways.
3. Agree a plan with the user.
4. Build it.
5. Verify and report.

## 1. Read the current docs

Payum 2 is still moving and the docs are the source of truth. Fetch and read these every time this skill
runs. Do not work from memory or from the summaries in this file:

- `https://payum.dev/docs/v2/taking-payments/instant-payment-notification.md`: how a notification finds
  its payment, the notify script, `Payum::notify()`, `Payum::webhook()`, verification failures, queueing,
  reacting to status changes, reachability.
- `https://payum.dev/docs/v2/taking-payments/payment-status.md`: the statuses and the `StatusChanged`
  event.
- For a Symfony app, also `https://payum.dev/docs/v2/framework-integrations/symfony/webhooks.md` and
  `https://payum.dev/docs/v2/framework-integrations/symfony/services.md`.

The full index is `https://payum.dev/docs/llms.txt`; append `.md` to any docs URL to get Markdown. When
this skill and a fetched page disagree, follow the page. The code in `vendor/payum/` is what runs: check
class names, method signatures and config keys there before writing them. If the docs cannot be fetched,
stop and tell the user.

## 2. Inspect the application and its gateways

Learn the facts before asking anything.

1. **Payum version.** Run `composer show payum/core`. On 1.x, stop: the job is `payum-upgrade-symfony`
   for a Symfony app, or an upgrade the user has to agree to first. With no Payum at all, stop and point
   to `payum-install-symfony` for Symfony; for other apps, say Payum has to take payments before it can
   receive notifications about them.
2. **Framework.** `symfony/framework-bundle` together with `payum/payum-bundle` means Symfony: read
   [references/symfony.md](references/symfony.md). Anything else (plain PHP, Slim, Laravel without a
   Payum package, a custom front controller) follows [references/plain-php.md](references/plain-php.md).
   Read only the one that applies.
3. **Gateways.** Find every configured gateway: the bundle's `payum.gateways` config, `PayumBuilder`
   calls (`addGateway`, `registerGateway`), and gateway configs stored in the database. Note each
   gateway's name and package.
4. **How each provider notifies.** Read each gateway package's docs or README and its notify handler
   under `vendor/` (a class implementing `Payum\Core\Handler\NotifyHandlerInterface`, or a 1.x-style
   `NotifyAction`). Note for each gateway:
   - **per-payment notify URL**: the gateway sends a notify token URL to the provider while it captures,
     so nothing is registered in a dashboard;
   - **one endpoint**: the user pastes one URL into the provider's dashboard, and the gateway finds the
     payment from the message. This needs a persistent reference index; the reference file says how;
   - which **option** holds the webhook signing secret (`webhook_secret`, `endpoint_secret` and so on);
   - whether it **verifies** the message, or returns `WebhookEvent::unverified()` and re-reads the
     payment from the provider;
   - which **events** to enable at the provider.

   A gateway with no notify handler cannot receive notifications. Say so, and offer a reconciliation job
   (step 4) instead.
5. **What already exists.** Search for notify routes or scripts, webhook controllers, `StatusChanged`
   listeners, Payum middleware, and hand-written provider webhook code (`Stripe\Webhook`,
   `constructEvent`, `HTTP_STRIPE_SIGNATURE`, IPN validation). Note what each does. Never print secret
   values.
6. **The app's records.** Find how the app learns a payment succeeded today: the done page, a cron, or
   nothing. Find the entity the payment belongs to (`Order`, `Invoice`, `Subscription`) and the code that
   marks it paid.
7. **Conventions and baseline.** Read two or three controllers, a service and a test. Note the app's
   routing, DI and test style. Run the test suite now, so later failures can be told apart from existing
   ones.

## 3. Agree a plan

Ask in one message, pre-filled from step 2, skipping anything already answered:

1. Which gateways should receive notifications. Default: every one with a notify handler.
2. What the app does on each status. Usually: mark paid on `Captured`; release stock or cancel on
   `Failed`, `Canceled` or `Expired`; flag the order on `Refunded` and `ChargedBack`. Name the existing
   code that does each.
3. Handle in the request, or on a queue. Recommend a queue when handling sends mail, calls other APIs
   or takes more than a second or two.
4. Whether to add a reconciliation job for notifications that never arrive.
5. For hand-written webhook code: replace it, run both, or leave it. Never delete working webhook code
   unasked. Payments in flight depend on it, and the provider's dashboard still points at it.

Then show the plan as a short list of files to create or change, the env var names, and the URLs the
user will register at each provider. Wait for a yes.

## 4. Build it

Follow the reference file for the framework. Every app needs the pieces below.

**The endpoint.** The notify route or script, as the reference file shows. Leave the message to Payum:
do not parse provider payloads, check signatures or look up payments in app code. That is the gateway's
job, and app code that does it by hand is exactly what this skill replaces.

**The secret.** Put each gateway's webhook signing secret in its gateway options, under the option name
its package uses, read from the environment. Add the env var to the app's env template with an empty
value and a comment saying where in the provider's dashboard to find it. Never write a real secret into
a file.

**Status updates.** Update the app's records from a `Payum\Core\Event\StatusChanged` listener, not from
the endpoint, and not only from the done page. One listener then covers captures, webhooks and syncs.
Match on `$event->to` (a `Payum\Core\Result\PaymentStatus` case). `$event->subject` is the payment; check
it is the app's payment class, then reach the order through it. Make the listener idempotent: the event
only fires on a real change, but the app may already be ahead (the done page or an admin marked the
order). The listener runs before Payum saves the payment, so if it queues work, put the new status in the
message instead of letting the job re-read it. For subscriptions, listen to `SubscriptionStatusChanged`
as well; check its properties in `vendor/payum/core/Event/`.

If a done page or controller already marks orders paid, move that logic into the listener and keep the
page for display only, unless the user said otherwise in step 3.

**Rejected messages.** Add a `Payum\Core\Event\WebhookRejected` listener that logs `gatewayName` and
`exception->getMessage()` at warning level, in the app's logging style. A run of rejections usually means
a wrong secret, or a request body that was read before Payum saw it.

**Reconciliation**, only if agreed: a console command or cron script that runs
`SyncCommand::forPayment($payment)` on the right gateway for payments pending longer than a threshold,
then saves each one, as the notification docs show. Skip gateways whose package does not support sync.

**Tests**, in the app's style. Never call a real provider. At minimum:

- the `StatusChanged` listener: each status the app cares about changes the app's entity, and a repeat
  changes nothing;
- the endpoint: a request that fails verification gets 400 and leaves the payment alone, and on the
  token route an unknown token is refused. For a 2xx case, sign the request the way the gateway
  package's own tests do. Never weaken verification to make a test pass.

## 5. Verify and report

Run the test suite, the app's static analysis and code style tools on the new files, and the framework
checks from the reference file. Compare with the baseline and fix what you broke.

Then report:

1. **What now works**, in a line the user can check: "Stripe webhooks to
   `https://<host>/payment/notify/unsafe/stripe` mark the order paid; a bad signature gets 400 and a log
   line."
2. **Changed files**, one line each.
3. **To do by hand**: set the secret env vars; register each URL and the events to send at the
   provider; expose the app through a tunnel to test locally; send a test event from the provider's
   dashboard and watch the log; run the worker if a queue is used.
4. **Gaps**: gateways with no notify handler, gateways that skip verification
   (`WebhookEvent::unverified()`), a missing persistent reference index, anything flagged and not built.

## Checks before finishing

- The notification and payment-status pages, plus the Symfony webhooks page for a Symfony app, were
  fetched in this session.
- `payum/core` is 2.x, and the user approved the plan before any file changed.
- No app code parses provider payloads, checks signatures or looks up payments; the gateway does.
- Every webhook secret comes from the environment; none is in a committed file.
- The notify URL needs no login, is exempt from CSRF, answers without redirecting, and shows in the
  route list or is a reachable script.
- Single-endpoint gateways have a persistent reference index, or the report says they do not.
- The app's records are updated from a `StatusChanged` listener that tolerates repeats.
- Existing webhook code is untouched unless the user asked to replace it.
- Tests and static analysis pass, or fail only as they did at the baseline.

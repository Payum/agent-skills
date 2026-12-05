# Notifications in a plain PHP app (or a framework without a Payum bundle)

Read this after `SKILL.md` step 2 when the app builds Payum itself with `PayumBuilder`. Fetch
`https://payum.dev/docs/v2/taking-payments/instant-payment-notification.md` and
`https://payum.dev/docs/v2/configuring-payum/events.md` first; they win over this file.

## Find where Payum is built

Search for `new PayumBuilder` and `->getPayum()`. Usually a `config.php`, a bootstrap file or a
container factory. Every change below that touches the builder goes there, so the notify endpoint and the
rest of the app share one Payum. Note whether gateways are added with `registerGateway()` (2.x config
class) or `addGateway()` (factory array).

## Register an event dispatcher

Payum drops every event until the app registers a PSR-14 dispatcher, so the status listener would never
run. If the builder has no `addGlobalService(EventDispatcherInterface::class, ...)`, add one. Reuse the
app's dispatcher if it has a PSR-14 one; otherwise `symfony/event-dispatcher` is the usual choice (ask
before adding a package).

## The endpoint

Pick by what step 2 found, and adapt paths and names to the app.

**Per-payment notify URL, no framework.** A `notify.php` next to the app's other Payum scripts, copied
from the docs' "Write the notify script" section: verify the token with
`$payum->getHttpRequestVerifier()`, run `NotifyCommand::forToken($token)`, answer `400` on
`WebhookNotVerifiedException` and `404` on a bad token, then send the gateway's `Acknowledgement`. The
token URLs point at `notify.php` by default; if the app moved its token scripts, check how the docs'
tokens page sets the notify path and keep them in line.

**One endpoint, no framework.** One script per provider, for example `webhooks/stripe.php`, with
`$payum->webhook('<gateway name>')->send();` as the docs show. It needs `symfony/http-foundation`.

**A framework with HttpFoundation requests** (Laravel, Slim with a bridge, Drupal): a route or controller
that returns `$payum->notify($request)` for the token route, or `$payum->webhook('<gateway name>',
$request)` for one endpoint. Both return a `Symfony\Component\HttpFoundation\Response`. Convert it to the
framework's response type if it needs one.

**A framework with PSR-7 requests only** (Slim, Mezzio): the notify-script logic in a request handler,
using the framework's PSR-7 request instead of `ServerRequest::fromGlobals()` and returning a PSR-7
response built from the `Acknowledgement`.

### The request the gateway verifies

The gateway checks the signature against the `ServerRequestInterface` service, whose default reads
`php://input`. That is empty once a framework has read the body, and under RoadRunner, FrankenPHP or
Swoole. In any framework or worker server, register the current request, converted to PSR-7, as the
`ServerRequestInterface` global service, as the docs' framework-integration page shows. Without it every
signature check fails with 400. Plain PHP-FPM scripts that do not read the body first need nothing.

## Persistent reference index (one-endpoint gateways only)

The gateway finds the payment from references recorded when the payment was created. The default index
is in memory, so a later webhook finds nothing and the provider gets 503. Two things must be true:

1. The gateway is a 2.x gateway, registered the way the fetched notification page says. A gateway
   whose package still has only a 1.x factory cannot find payments from the message; report it.
2. The builder gets a persistent index. With Doctrine ORM, add the `ReferenceRecord` entity and
   `setReferenceIndex(new StorageReferenceIndex(new DoctrineStorage($entityManager, ReferenceRecord::class)))`
   exactly as the docs show, and register Payum's XML mapping the way the docs' storages page does. With
   another storage, use any Payum storage of `ReferenceRecord` models identified by `key`; if the app has
   none, ask before adding one.

Create the table with the app's migration tool and show the migration; do not run it without asking.
Tell the user never to delete these rows.

## Make the URL reachable

The provider calls with no session and no CSRF token. Check the app's front controller, middleware and
web server config (`.htaccess`, nginx) for anything that would require a login, check a CSRF token,
redirect, or block `POST` on the notify path. Exempt the path from each.

## The listeners

Register them on the dispatcher where Payum is built, or in the app's listener registry if it has one:

```php
<?php

use Payum\Core\Event\StatusChanged;
use Payum\Core\Event\WebhookRejected;
use Payum\Core\Result\PaymentStatus;

$dispatcher->addListener(StatusChanged::class, function (StatusChanged $event) use ($orders): void {
    if (PaymentStatus::Captured === $event->to) {
        $orders->markPaid($event->subject);
    }
});

$dispatcher->addListener(WebhookRejected::class, function (WebhookRejected $event) use ($logger): void {
    $logger->warning('Rejected a {gateway} webhook: {reason}', [
        'gateway' => $event->gatewayName,
        'reason' => $event->exception->getMessage(),
    ]);
});
```

`$orders` and `$logger` stand for the app's own services. Prefer a small invokable class over a closure
when the app is class-based, so the listener can be unit-tested. `$event->context->gatewayName()` gives
the gateway name if the listener needs it.

## Queueing (only if agreed)

Follow the docs' "Verify now, handle later" section: verify with `verifyWebhook()` in the endpoint, push
the token hash and the serialized `WebhookEvent` onto the app's queue, answer at once, and in the worker
run `NotifyCommand::forToken($token)->withEvent($event)`. Use the app's existing queue; if it has none,
say so and ask before adding one.

## Reconciliation (only if agreed)

A CLI script or the app's command class that runs `SyncCommand::forPayment($payment)` on the right gateway
for payments pending longer than a threshold, then `$payum->getStorage($payment::class)->update($payment)`.
Payum's payment model does not record its gateway name, so take it from wherever the app keeps it. Give
the user the cron line; do not install it.

## Framework checks for step 5

- `php -l` on every new script.
- Request the endpoint locally with a body that fails verification (for example
  `curl -i -X POST -d '{}' http://localhost:8000/webhooks/stripe.php`) and expect `400`, or `404` for a
  bad token on `notify.php`.
- Confirm the listener runs: a unit test, or a sync against Payum's Offline gateway in a test.

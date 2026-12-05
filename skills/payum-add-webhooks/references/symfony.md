# Notifications in a Symfony app (PayumBundle)

Read this after `SKILL.md` step 2 when the app uses `payum/payum-bundle`. The bundle already ships the
notify controller, so the work is mostly configuration, a listener and making the URL reachable. Fetch
`https://payum.dev/docs/v2/framework-integrations/symfony/webhooks.md` first; it wins over this file.

## Check the bundle supports 2.x webhooks

Run `composer show payum/payum-bundle` and check that
`vendor/payum/payum-bundle/Webhook/PayumWebhookConsumer.php` exists. Without it, the installed bundle
predates 2.x webhook support: the notify routes still work and handle the message in the request, but
the queueing section below does not apply. Tell the user which bundle version adds it, from the fetched
Symfony webhooks page or the bundle's CHANGELOG, and ask before upgrading.

Open `vendor/payum/payum-bundle/Resources/config/routing/notify.yaml`. It should define `payum_notify_do` (`/payment/notify/{payum_token}`) and `payum_notify_do_unsafe`
(`/payment/notify/unsafe/{gateway}`). Then run:

```bash
bin/console debug:router | grep payum_notify
```

If the routes are missing, the app does not import the bundle's routing. Add the import the get-started
page shows (`@PayumBundle/Resources/config/routing/all.yaml`, or `notify.yaml` alone if the app imports
the routing files one by one). Do not write a notify controller of your own.

## Which URL each gateway uses

- **Per-payment notify URL**: nothing to register. The gateway builds the token URL on
  `payum_notify_do` while it captures. Make sure `framework.router.default_uri` or the request host is
  the public one, or the provider gets a URL it cannot reach.
- **One endpoint**: the user registers `https://<host>/payment/notify/unsafe/<gateway name>` in the
  provider's dashboard, with the gateway name exactly as configured under `payum.gateways`.

Symfony's own `/webhook/{type}` route is not an entry point for Payum. Do not route providers there.

## The secret

Add the signing secret to the gateway's options, under the name its package uses, from the environment:

```yaml
# config/packages/payum.yaml
payum:
    gateways:
        stripe:
            # existing options stay as they are
            webhook_secret: '%env(STRIPE_WEBHOOK_SECRET)%'
```

Add `STRIPE_WEBHOOK_SECRET=` to `.env` with a comment saying where to find it. Real values go in
`.env.local` or `bin/console secrets:set STRIPE_WEBHOOK_SECRET`, which the user runs. A gateway
configured in the backend (stored gateway config) takes the same option in its stored config; tell the
user to set it there instead.

## Make the URL reachable

The provider calls with no session, no cookies and no CSRF token. Check `config/packages/security.yaml`:

- the notify paths must not need a login. If an `access_control` rule or a firewall covers `^/payment`,
  add a rule before it:

  ```yaml
  access_control:
      - { path: ^/payment/notify, roles: PUBLIC_ACCESS }
  ```

- no listener, middleware or `kernel.request` subscriber in the app may redirect it (locale prefixes,
  forced trailing slashes, maintenance mode, HTTPS redirects behind a proxy without `trusted_proxies`).

Read the app's existing kernel listeners for anything that would touch `/payment/notify`.

## Persistent reference index (one-endpoint gateways only)

The unsafe route finds the payment from references the gateway recorded when the payment was created.
Payum keeps them in memory by default, so a webhook that arrives in a later request finds nothing and the
provider gets 503 forever. With Doctrine ORM:

1. Add an entity extending Payum's model; its columns come from the mapping the bundle registers:

   ```php
   <?php

   namespace App\Entity;

   use Doctrine\ORM\Mapping as ORM;
   use Payum\Core\Model\ReferenceRecord as BaseReferenceRecord;

   #[ORM\Entity]
   #[ORM\Table(name: 'payum_reference_record')]
   class ReferenceRecord extends BaseReferenceRecord
   {
   }
   ```

2. Add a storage for it. The bundle then keeps the references there:

   ```yaml
   # config/packages/payum.yaml
   payum:
       storages:
           App\Entity\ReferenceRecord: { doctrine: orm }
   ```

   Only one storage may hold reference records. Bundle versions older than this option (no
   `payum.reference_index` service in `bin/console debug:container payum.reference_index`) need the
   index shared by hand instead: a `Payum\Core\Reference\StorageReferenceIndex` service over the
   storage, tagged `{ name: payum.global_service, id: Payum\Core\Reference\ReferenceIndexInterface }`.
   Recommend upgrading the bundle over the manual wiring.

3. Generate the migration with `bin/console doctrine:migrations:diff` and show it. Do not run it without
   asking. Tell the user never to delete these rows: a provider can send a message months later.

Follow the "Keep the references for the gateway URL" section of the fetched Symfony webhooks page where
it differs from this. Use the app's mapping
style and entity directory, as for any other entity. With MongoDB ODM, Payum ships an ODM mapping for the
same model.

## The listeners

Use `#[AsEventListener]` services, as `services.md` shows:

```php
<?php

namespace App\EventListener;

use App\Entity\Payment;
use Payum\Core\Event\StatusChanged;
use Payum\Core\Result\PaymentStatus;
use Symfony\Component\EventDispatcher\Attribute\AsEventListener;

#[AsEventListener]
final class UpdateOrderOnPaymentStatus
{
    public function __invoke(StatusChanged $event): void
    {
        if (!$event->subject instanceof Payment) {
            return;
        }

        $order = $event->subject->getOrder();

        if (PaymentStatus::Captured === $event->to && !$order->isPaid()) {
            $order->markPaid();
        }

        if (\in_array($event->to, [PaymentStatus::Refunded, PaymentStatus::ChargedBack], true)) {
            $order->flagForReview($event->to->value);
        }
    }
}
```

`Payment`, `getOrder()`, `isPaid()`, `markPaid()` and `flagForReview()` stand for the app's own classes and methods;
call what step 2 found. Payum saves the payment after the listener; if the order is a separate entity on
the same entity manager it is flushed with it, but check the app's flush habits and test it. The
`WebhookRejected` listener follows the same pattern with a `LoggerInterface` constructor argument.

## Queueing (only if agreed)

Install `symfony/webhook`, `symfony/remote-event` and `symfony/messenger` if missing, make sure
`framework.remote_event` is on, and route
`Symfony\Component\RemoteEvent\Messenger\ConsumeRemoteEventMessage` to a transport, as the webhooks page
shows. Prefer a transport that stores the message before the response (Doctrine or the app's existing
durable transport). The controller verifies before queueing, so forged messages never reach the queue. A message whose
payment the gateway cannot find yet is retried by Messenger, so keep the transport's retry strategy on.
Tell the user to run `bin/console messenger:consume <transport>` in production.

With queueing on, the provider gets only the acknowledgement the gateway set in `verify()`. That is the
gateway's concern; mention it only if a provider needs a specific response body and the gateway sets it
in `handle()`.

## Reconciliation (only if agreed)

A console command, in the app's command style, that loads payments pending longer than a threshold,
runs `SyncCommand::forPayment($payment)` on `$payum->getGateway($name)`, and saves each through
`$payum->getStorage($payment::class)->update($payment)`. Payum's payment model does not record its
gateway name, so take it from wherever the app keeps it (a column on the payment or order, or the only
gateway the app has); if it keeps none, say so in the plan. Suggest a
schedule (cron, Symfony Scheduler if installed) but do not add one unasked.

## Framework checks for step 5

```bash
bin/console cache:clear
bin/console lint:container
bin/console debug:router | grep payum_notify
bin/console debug:event-dispatcher 'Payum\Core\Event\StatusChanged'
bin/console doctrine:schema:validate --skip-sync   # when an entity was added
```

For the endpoint test, a `WebTestCase` that posts to `/payment/notify/unsafe/<gateway>` with a body and
headers that fail verification must get `400`.

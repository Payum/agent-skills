---
name: payum-install-symfony
description: Adds Payum 2 payments to a Symfony application that has no Payum yet, through PayumBundle. It asks what the app sells and how (online shop, SaaS subscriptions, invoices, donations, bookings), recommends gateway packages, and writes the integration in the app's own style - Composer packages, bundle config, payment and token entities linked to the app's orders, the migration, checkout and "payment done" controllers, status handling, webhooks and refunds. It spots hand-written provider code (Stripe, PayPal or Mollie SDKs, raw HTTP calls) and recommends Payum gateways to replace it. Use it whenever someone wants to add payments, a checkout, a payment gateway, Payum or payum-bundle to a Symfony project, or asks how to take online or card payments in Symfony. Do not use it for an app that already uses Payum (upgrading 1.x is payum-upgrade-symfony), to build a gateway package (payum-create-gateway), or for Laravel or plain-PHP apps.
license: MIT
compatibility: Symfony 6.4, 7 or 8 application, PHP 8.1+, Composer; targets payum/core 2.x and payum/payum-bundle. Needs network access to payum.dev for the current docs.
---

# Add Payum to a Symfony application

Give a Symfony application working payments through PayumBundle: a customer starts a payment, pays at a
provider, comes back to a page that shows the result, and the app's own records (orders, invoices,
subscriptions) know what happened. The work lands in the **application**, written the way the rest of
that application is written.

This skill is for apps with no Payum yet. If `composer.json` already requires `payum/core` or
`payum/payum-bundle`, stop: on 1.x the job is `payum-upgrade-symfony`; on 2.x, ask what the user wants to
add and follow the matching docs page instead of reinstalling.

The work is six steps. Do not skip the questions in step 3: a payment integration built for the wrong
business model has to be thrown away.

1. Read the current docs.
2. Inspect the application.
3. Ask what the integration is for.
4. Agree a plan with the user.
5. Build it.
6. Verify and report.

## 1. Read the current docs

Payum 2 is still moving and the docs are the source of truth. Fetch these pages and read them in full
every time this skill runs; do not work from memory or from the summaries in this file:

- `https://payum.dev/docs/v2/framework-integrations/symfony/get-it-started.md`: the install walkthrough.
  It is the backbone of step 5.
- `https://payum.dev/docs/v2/getting-started/supported-gateways.md`: which gateway packages exist and
  which ship a 2.x config class. Use it in steps 3 and 4 to recommend packages.
- `https://payum.dev/docs/v2/framework-integrations/symfony/gateways.md`: registering gateways, secrets
  from the environment, one provider under two names.

Fetch these when you reach the step that needs them: `.../symfony/storages.md`, `.../symfony/services.md`
(the `StatusChanged` listener), `.../taking-payments/payment-status.md`,
`.../taking-payments/payment-operations.md` (refund, cancel, authorize then capture) and
`.../taking-payments/instant-payment-notification.md` (webhooks). The full index is
`https://payum.dev/docs/llms.txt`; append `.md` to any docs URL to get Markdown.

When this skill and a fetched page disagree, follow the page. Once packages are installed, the code in
`vendor/payum/` is what runs: check class names, constructor arguments and method signatures there before
writing them. If the docs cannot be fetched, stop and tell the user; do not integrate from memory.

## 2. Inspect the application

Learn the facts before asking anything, so the questions in step 3 can be specific.

1. **It is a Symfony app without Payum.** `composer.json` requires `symfony/framework-bundle`, the project
   has `bin/console`, and nothing requires `payum/*`. Note the Symfony and PHP versions and stop if they
   are below the docs' requirements: upgrading those is a separate job.
2. **Working tree.** Run `git status`. If there are uncommitted changes, ask whether to build on top of
   them. Suggest a branch; do not create one or commit unless asked.
3. **Persistence.** Doctrine ORM, MongoDB ODM, or neither. With Doctrine, note the mapping style
   (attributes, XML, YAML), the entity namespace and directory, the ID strategy (integer, UUID, ULID), and
   whether `doctrine/doctrine-migrations-bundle` is installed. With no Doctrine at all, read `storages.md`
   and plan a custom storage; ask before adding Doctrine.
4. **The app's domain.** Find the models a payment belongs to: `Order`, `Cart`, `Checkout`, `Invoice`,
   `Subscription`, `Plan`, `Booking`, `Donation`, `Customer`. Read them. Note which hold an amount, a
   currency, a status and the customer's email, and how money is stored (integer minor units, decimal,
   `moneyphp/money`, `brick/money`). Note any entity already called `Payment` or `Transaction`.
5. **Existing payment code.** Look for provider SDKs in `composer.json` (package names in
   [references/provider-detection.md](references/provider-detection.md)), for HTTP calls to provider hosts,
   for webhook controllers, and for provider keys in `.env*` and `config/`. Note what each piece does
   (one-off charge, subscription, refund, webhook) and which files hold it. Never print secret values.
6. **Conventions.** Read two or three existing controllers, a service, a test and the routing config.
   Note: attribute or YAML routes, route name prefix, controller base class or invokable controllers,
   templates (Twig, API Platform, JSON API, Live Components), namespace layout,
   `declare(strict_types=1)`, how config is split under `config/packages/`, how env vars are named, and
   how tests are written (PHPUnit `WebTestCase`, Pest, Behat, Foundry, fixtures). Note which static
   analysis and code style tools are configured; the new code must pass them.
7. **Baseline.** Run the test suite and `bin/console lint:container` now, so you can tell later which
   failures are yours. If there are no tests, say so in the report.

## 3. Ask what the integration is for

Ask in **one** message, as a short numbered list. Pre-fill each question with what step 2 found so the
user can answer "yes" to most of it, and skip any question the code or the request already answered. Use
the agent's question tool if it has one.

1. **What is being paid for.** Offer the options that fit what you found:
   - one-off purchases (online shop, tickets, bookings, digital goods);
   - recurring billing (SaaS plans, memberships);
   - invoices or B2B payments, possibly paid later or in parts;
   - donations or pay-what-you-want;
   - a marketplace paying out to sellers.
2. **Providers and markets.** Which payment provider(s) they use or want, and the countries and currencies
   they sell in. With no provider yet, offer two or three from the supported-gateways page that fit their
   market and model, with one line on why each.
3. **Where the payment lives.** Recommend one, based on step 2:
   - **New `Payment` entity linked to the app's order or invoice** (the default): a `Payment` extending
     Payum's model with a many-to-one to the order. An order can then have several attempts, and the
     app's own entity keeps its shape.
   - **Make an existing entity the payment**: only when the app already has a per-attempt `Payment` or
     `Transaction` entity with no parent class. It then extends Payum's payment model, and its columns
     must not clash with Payum's (check the mapped fields in `vendor/payum/` once installed; `status` is
     the usual clash).
   - **A new standalone `Payment`**, for apps with no order model yet.
4. **What happens after the customer pays.** Which of these they need: mark the order paid and send a
   receipt; authorize now and capture later (on shipping); refunds from an admin screen; provider webhooks
   so late or asynchronous payments (bank transfers, 3-D Secure, SEPA) still reach the app.
5. **Where it starts and ends.** The route or button that starts the payment, and the page the customer
   lands on afterwards. For an API-only app, whether the frontend redirects the browser or embeds a
   provider widget.

Two answers change the plan; settle them before going on:

- **Recurring billing.** Payum takes payments; it does not run plans, billing cycles, proration or
  dunning. Check the fetched docs and the chosen gateway package for current recurring support, then tell
  the user plainly what Payum covers for them (usually the first payment, stored payment methods where the
  gateway supports them, and webhooks for renewals the provider charges) and what stays with the
  provider's subscription product or the app. Ask which way they want to go before building anything.
- **Existing provider code.** For each provider you found, say whether a Payum gateway package exists
  (from the supported-gateways page, or Packagist checked with `composer show --all <package>` for a
  release that requires `payum/core` 2) and recommend it with its version. If none exists, say so and
  point to the `payum-create-gateway` skill. Ask whether to replace the existing code now, run both side
  by side, or leave it. Never delete working payment code unasked; payments in flight may depend on it.

## 4. Agree a plan

Write the plan as a short list of files to create or change, grouped as in step 5, with the gateway
packages and versions, the entity choice and the env var names. Show it and wait for a yes. Changing the
database or the checkout flow of a live app is not something the user should discover afterwards.

## 5. Build it

Follow the get-started page for each piece and adapt it to the conventions from step 2: namespaces,
mapping style, ID type, route naming, controller style, templates and tests. Where the page and the app
differ on style, the app wins; where they differ on Payum API, the page wins.

### Packages and bundle

Require the bundle, `payum/core:^2.0` and the chosen gateway packages in one `composer require`, as the
page shows. For the PSR-18 HTTP client: if the app already has one (`symfony/http-client` with a PSR-17
factory such as `nyholm/psr7`, or Guzzle 7), reuse it; otherwise install the one the page names. If
Composer refuses, read the conflict and fix that constraint; never add `--ignore-platform-reqs`.

Check that Flex registered the bundle in `config/bundles.php` and added the routes import; add them by
hand as the page shows if not.

### Entities and migration

- **Payment**: as chosen in step 3. Extend the class the page uses, in the app's entity directory, with
  the app's ID strategy and mapping style. For a linked order, add the relation with delete behaviour that
  matches the app's other relations.
- **Token**: the token entity as the page shows it, renamed only to fit the app's naming.
- **Money**: Payum amounts are integers in the currency's minor unit (1000 EUR cents is 10.00 EUR).
  If the app stores decimals or money objects, convert in one place, where the `Payment` is built, and
  cover it with a test, including a zero-decimal currency such as JPY if the app sells in one.
- Generate the migration with `bin/console doctrine:migrations:diff` (or `make:migration`) and show it.
  Do not run it, and never run `doctrine:schema:update --force`, without asking: the database may be
  shared or production.

### Configuration and secrets

Write the Payum config from the page, in the app's config format: token storage, payment storage, and one
entry per gateway. Register a gateway by `config:` class wherever its package ships one; use `factory`
only for a package without one, and tell the user it raises a deprecation. Name gateways after the
provider and purpose (`stripe`, `paypal_eu`): the name is stored in every token and payment, so changing
it later breaks payments in flight. Start every gateway in sandbox or test mode.

Read every credential with `%env()%`. Add the env var names to `.env` with empty or obviously fake values
and a comment saying where to get the real ones; real keys go in `.env.local` or `bin/console
secrets:set`, which the user runs. Never write a real key into a file, and never copy one from existing
code into a new file.

### Controllers

Write the two routes from the page in the app's controller style: one builds the payment from the app's
order and calls `$payum->prepare(...)`; the other calls `$payum->done($request)` and acts on
`PaymentStatus`. Put the payment-start route where step 3 said the flow starts; an action on the existing
checkout or invoice controller often fits better than a new controller. For an API-only app, return the
capture URL as JSON instead of redirecting.

The done page shows the result but is not the source of truth: a customer may close the tab before it
loads. Update the order or invoice from a `StatusChanged` event listener, as `services.md` shows, so
webhooks and late confirmations reach it too. Make the listener idempotent: it can see the same status
more than once.

### What step 3 asked for

Add only what the user said they need, each from its docs page:

- **Webhooks**: the notify route and whatever the gateway package says to configure at the provider.
  Give the user the URL to register in the provider's dashboard.
- **Authorize now, capture later** and **refunds**: the commands from `payment-operations.md`, called from
  the app's existing admin or order-service code, with partial amounts where the gateway supports them.
- **Recurring billing**: only the parts agreed in step 3.

### Tests

Add tests in the app's style. At minimum: a functional test that runs the payment flow end to end against
Payum's Offline gateway (`payum/offline` as a dev dependency, registered for the `test` environment
only), and a unit test for the order-to-payment mapping, including the amount conversion. Never call a
real provider from tests.

## 6. Verify and report

Run `bin/console cache:clear`, `bin/console lint:container`, `bin/console debug:router | grep -i payum`,
`bin/console doctrine:schema:validate --skip-sync` and the test suite. Run the app's static analysis and
code style tools on the new files. Compare with the baseline and fix what you broke.

Then report:

1. **What now works**, in a line the user can try: "Open `/orders/{id}/pay`; it pays through Stripe in
   test mode and marks the order paid."
2. **Changed files**, grouped as in step 5, one line each.
3. **To do by hand**: run the migration; set the real keys; register the webhook URL at the provider; take
   one test payment per gateway before going live.
4. **Recommendations**: gateway packages for any hand-written provider code, with versions, and what
   replacing it involves. Anything recurring billing still needs outside Payum.
5. **Decisions for the user**: anything you flagged and did not build.

## Checks before finishing

- The get-started, supported-gateways and gateways pages were fetched in this session.
- The user answered the step 3 questions and approved the plan before any file changed.
- `composer.lock` resolves `payum/core` 2.x, without `--ignore-platform-reqs`.
- New code follows the app's conventions and passes its static analysis and code style checks.
- Every gateway is registered by `config:` class where its package ships one, and starts in sandbox mode.
- No secret is in a committed file; every credential comes from `%env()%`.
- The migration was generated and shown, not run without consent.
- The order or invoice is updated from a `StatusChanged` listener, not only from the done page.
- Existing provider code is untouched unless the user asked to replace it.
- `cache:clear`, `lint:container` and the tests pass, or fail only as they did at the baseline.

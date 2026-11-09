---
name: payum-create-gateway
description: Builds a brand-new Payum 2.x payment gateway package for a PSP (payment service provider) from that PSP's own online documentation and API reference. It produces the gateway class with verified metadata, logo and capabilities, a typed config, an API class or official-SDK service, one handler per supported operation, webhooks, templates and scripts, middleware, and tests, and implements every feature both the PSP and payum/core support. Use it whenever someone wants to add, write, build, scaffold or integrate a new gateway, PSP, payment provider or payment method for Payum, for example "build a Paystack gateway", "add Mollie support to Payum", "here are the PayFast docs, make a gateway", or when they point at a PSP's API docs and ask for a Payum integration. Do not use it to port an existing 1.x gateway (that is payum-migrate-gateway), to fix one handler in a gateway that already exists, or to integrate Payum into an application.
license: MIT
compatibility: Payum 2.x (payum/core 2.0+), PHP 8.1+, Composer, network access to payum.dev and the PSP's documentation.
---

# Create a Payum 2.x gateway from a PSP's documentation

Build a complete gateway package for one PSP: everything the PSP documents that Payum 2.x has a place
for, nothing the PSP does not document, and nothing Payum cannot hold. Two sources of truth decide
every line you write:

- **The PSP's documentation** decides what the gateway does: which endpoints exist, what they take,
  what they return, how the customer is sent through the payment, how webhooks are signed.
- **Payum's 2.x documentation and the installed `payum/core` source** decide how it is built: which
  classes to implement, what a handler returns, how services are wired.

Your memory is neither. PSP APIs change, and Payum 2.x is still moving, so anything you "know" about
either is a guess until you have read it in the current docs. A gateway built on a guess fails in
production, with someone's money. So: fetch, read, cite. When a page is vague, fetch more until it is
not, and when it stays vague, ask the user or leave the feature out. Never fill a gap with what the
API probably does.

The work has five phases: **establish the facts**, **research the PSP**, **plan**, **build**,
**verify**. Do not write gateway code before the plan exists.

## 1. Establish the facts

1. **Find where the package goes.**
   - If the working directory is the Payum monorepo (it has `src/Payum/Core/` and a
     `scripts/subsplits` manifest), the gateway is a new package under `src/Payum/<Name>/`, and you
     follow [Monorepo packages](#monorepo-packages).
   - Otherwise it is a standalone Composer package (for example `acme/payum-paystack`) in the
     directory the user named, or a new directory named after the package.
   - If you cannot tell, ask.
2. **Find the Payum version you build against.** In a standalone package, read the latest 2.x
   release of `payum/core` from `https://repo.packagist.org/p2/payum/core.json` and require it (a
   pre-release needs a stability flag such as `^2.0@alpha`). In the monorepo, use the version the
   other packages require. Once installed, treat `vendor/payum/core/` (or `src/Payum/Core/` in the
   monorepo) as the authority on class names and signatures: when the docs and the code disagree, the
   code is what runs, and you mention the mismatch in your summary.
3. **Read core's bounds.** Open `payum/core`'s `composer.json`. Its `require.php` is your PHP floor
   unless the user asks for a higher one, and every library you share with core (`league/uri`,
   `psr/http-message`, `moneyphp/money`, `twig/twig`, ...) must be required with a range core also
   accepts. Use only language features the floor allows (see [PHP versions](#php-versions)), and only
   PSR interfaces for HTTP: never a feature of one HTTP client (Guzzle options, Symfony HttpClient
   streams). An application chooses its client; your gateway must work with all of them.
4. **Fetch the Payum 2.x gateway docs.** Payum serves every docs page as Markdown when you append
   `.md`. Fetch all of these now and read them fully; they are the design you are implementing:

   ```
   https://payum.dev/docs/v2/writing-a-gateway/gateways.md
   https://payum.dev/docs/v2/writing-a-gateway/gateways/develop-gateway-with-payum.md
   https://payum.dev/docs/v2/writing-a-gateway/gateways/defining-a-gateway.md
   https://payum.dev/docs/v2/writing-a-gateway/gateways/configuration.md
   https://payum.dev/docs/v2/writing-a-gateway/gateways/commands.md
   https://payum.dev/docs/v2/writing-a-gateway/gateways/handlers.md
   https://payum.dev/docs/v2/writing-a-gateway/gateways/results.md
   https://payum.dev/docs/v2/writing-a-gateway/gateways/templates.md
   https://payum.dev/docs/v2/writing-a-gateway/gateways/services.md
   https://payum.dev/docs/v2/writing-a-gateway/gateways/middleware.md
   https://payum.dev/docs/v2/writing-a-gateway/gateways/webhooks.md
   https://payum.dev/docs/v2/taking-payments/money.md
   ```

   The index of every page is `https://payum.dev/docs/llms.txt`; fetch any other page when you reach a
   topic it covers. When a page does not answer a question, ask the docs directly:
   `GET <page>.md?ask=<question>&goal=<what you are building>`. Re-fetch a page rather than relying on
   what you remember of it from earlier in a long session. The local `docs/gateways/` copy in the
   Payum repository can lag behind the published site: prefer the published pages, and fall back to
   the local copy only when the network is down, saying so in your summary.

## 2. Research the PSP

Read [references/psp-research.md](references/psp-research.md) and follow it. In short:

1. Start from the URL the user gave. If they gave only a name, find the PSP's official developer
   documentation (its own domain, not a blog or a third-party wrapper) and confirm it with the user if
   there is any doubt about which product or region they mean.
2. Fetch the pages that answer every question in the research checklist: authentication and
   credentials, sandbox, the payment flows, amounts and currencies, statuses, refunds, authorization
   and capture, cancellation, payouts, saved payment methods, recurring, 3-D Secure, idempotency,
   webhooks and their signatures, and the official SDKs.
3. Record each fact with the URL it came from in a **research ledger**, a Markdown file next to the
   package (`<package>/PSP-RESEARCH.md`, not committed unless the user asks). Every endpoint, field,
   status, header and capability the gateway uses must trace to a ledger row. If a fact has no source,
   it does not go in the code.
4. Decide on the SDK with the rules in [references/psp-research.md](references/psp-research.md#the-sdk-decision).
   An official, maintained SDK that supports the PHP floor is the default. A hand-written API class is
   the exception, and the ledger says why.

## 3. Plan

Map every PSP feature from the ledger to a Payum 2.x piece using
[references/feature-mapping.md](references/feature-mapping.md), and work out the capabilities and
metadata with [references/capabilities-and-metadata.md](references/capabilities-and-metadata.md).
Each feature ends in exactly one of three places:

- **Build**: the PSP documents it and Payum 2.x has a documented place for it.
- **Not offered**: the PSP does not document it. Say nothing about it in code; list it in the plan so
  the user sees you checked.
- **Core gap**: the PSP documents it but Payum 2.x has no place for it (no command, no result shape, no
  next action that fits). Leave it out completely. Do not bend an existing command, stash it in the
  state, add your own command or result types, or reach into Payum internals to make it fit: a
  workaround in one gateway is a behaviour no application can rely on and core cannot change without
  breaking it. Instead, write the core issue text described in
  [references/feature-mapping.md](references/feature-mapping.md#core-gaps).

Present the plan to the user in this shape, then continue to building unless something in it needs
their decision:

```markdown
## Plan: <PSP> <product> gateway (<package name>)
Location: standalone <path> | monorepo src/Payum/<Name>. payum/core <version>. PHP floor 8.x.
PSP integration: <the flow, e.g. hosted checkout redirect>. API access: <official SDK vendor/sdk ^x.y | own API class, because ...>

| PSP feature | Payum piece | Decision | Source |
| --- | --- | --- | --- |
| Initialize transaction + redirect | CaptureHandler, Redirect next action | build | <url> |
| Partial refunds | RefundHandler + Capability::PartialRefund | build | <url> |
| Split payments | none | core gap (issue drafted) | <url> |
| Payouts | PayoutHandler | not offered | checked <url> |

Capabilities: derived (Capture, Refund, Sync, Webhooks) + declared (PartialRefund, MultiCurrency)
Metadata: name "<name>" (<source>), website <url>, logo <source and licence>
Config: <each constructor argument, what it is, where the merchant finds it>
Decisions needed: <none | the question>
```

Ask before building when the PSP offers several equally primary integrations that cannot share one
capture handler (for example a hosted page and an embedded card form): propose the PSP's recommended
one and offer the others as separate gateway classes in the same package, the way Stripe ships
Checkout and Stripe.js. Ask, too, when a credential, region or account type changes what the gateway
can do and the docs do not say which one the user has.

## 4. Build

Build in this order. Each step leaves the package loading, so you can run the tests as you go.

1. **Package skeleton**: `composer.json` (name, description, keywords, license, `require` within
   core's bounds plus the SDK if any, PSR-4 autoload, a PSR-18 client and PHPUnit in `require-dev`),
   `README.md`, `LICENSE` if the project ships one per package, and the layout from "Lay out the
   package" on the defining-a-gateway page. Run `composer install` (standalone) so `vendor/payum/core`
   exists before you write PHP against it.
2. **Config class**: one `readonly` constructor argument per credential and switch in the ledger,
   validated in the constructor, `getGatewayClass()` naming the gateway. Use the PSP's own names for
   credentials (`secretKey`, not `apiKey`, if the PSP calls it a secret key), so a merchant can match
   them to their dashboard.
3. **API access**:
   - With an official SDK: register the SDK client as a service in the gateway's
     `configureContainer()`, built from the config. If the SDK accepts a PSR-18 client, hand it
     Payum's shared `Psr\Http\Client\ClientInterface` (and the PSR-17 factories it needs) so the
     application's HTTP client and its instrumentation apply. Payum shares only some PSR-17 factories
     (see the services page; [Payum/Payum#1100](https://github.com/Payum/Payum/issues/1100) tracks the
     rest): take the shared ones from the container, and get any other from
     `Http\Discovery\Psr17FactoryDiscovery`, which core already requires. Add a thin API class over the SDK only
     where it removes repetition across handlers (building the same request, mapping the same
     errors); handlers may take the SDK client directly otherwise.
   - Without one: an API class that takes the config, `ClientInterface`, `RequestFactoryInterface` and
     `StreamFactoryInterface` through its constructor, as on the services page, with one method per
     PSP endpoint the gateway calls, named after the endpoint.
4. **Gateway class**: metadata, `configClass()`, `handlers()`, and the optional interfaces you need
   (`DeclaresCapabilities`, `DeclaresTemplates`, `DeclaresMiddleware`, `ContainerConfiguration`).
5. **Handlers**: capture (or authorize) first, then sync, refund, cancel, payout, and the notify
   handler last. Follow the handlers, results and webhooks pages for each; the mapping reference
   lists the rules that are easy to get wrong.
6. **Templates and scripts**: when the PSP's flow needs a page on the merchant's site (an embedded
   card form, a JavaScript popup, a self-submitting form), ship a Twig template under
   `Resources/views/` that extends `layout`, declared with `DeclaresTemplates`. Load the PSP's
   JavaScript from the URL its docs give, never a copy in the package, and pass only public values
   (publishable keys, a client secret meant for the browser) to the template.
7. **Middleware**: only for behaviour that belongs to this gateway alone and is not talking to the PSP
   (which goes in the API class). Most gateways ship none.
8. **Tests**: see [Tests](#tests).
9. **Docs**: the README covers installing, registering the gateway with `registerGateway()` and its
   config, which credentials go where, the webhook URL setup at the PSP, the capabilities, and a
   "Not supported" section listing every core gap and not-offered feature a merchant might expect. In
   the monorepo, also add a page for the gateway's docs with the `payum-docs` skill if the user wants
   one.

### Rules for every class

- `declare(strict_types=1);`, the project's coding standard, and its fixer if it has one.
- Handlers and config classes are `final`, take long-lived services through the constructor, and keep
  no state between calls. The payment, token and HTTP request come on the `Context`, never the
  constructor.
- Read the amount with `$context->amount()`, never `$command->amount`. Convert it to the PSP's format
  as the PSP's docs specify (minor units, decimal string, a currency's own exponent), with the money
  page's tools, and cite the PSP's rule in the ledger.
- Use the PSP's own identifiers for idempotency, references and metadata where it has them, and pass
  `$command->idempotencyKey` to the PSP when it documents an idempotency mechanism.
- Map every PSP status to a `PaymentStatus` case from the results page, and keep the PSP's response in
  `raw`. A status the PSP documents that has no clear mapping goes in the plan as a question, not a
  guess.
- A declined payment is a `failed()` result with a `Failure` and a mapped `FailureReason`. Faults
  (network errors, bad credentials, malformed responses, unexpected HTTP status) throw.
- If a command asks for something the PSP cannot do (a partial refund at a PSP without them), throw a
  `Payum\Core\Exception\LogicException` from the handler. Never quietly do something else.
- Keep secrets in `SensitiveValue` in the state; call `toUnsafeArray()` only to build a PSP request.
  Never log credentials, card data or full webhook payloads.
- Never put real credentials in code, tests, docs or the ledger. Use the PSP's documented sandbox
  placeholders or obvious fakes (`sk_test_xxx`).

## Tests

Write PHPUnit tests mirroring the package layout (PHPUnit 9.6 in the monorepo). External calls are
always mocked: a fake PSR-18 client, or a mock of the SDK client or API class.

- Build every fake PSP response from an example in the PSP's API reference, and put the source URL in a
  comment above the fixture. A response you invented tests your guess, not the gateway.
- Per handler: the first capture run (creates the payment at the PSP, returns the next action), the
  return run (reads the result, maps each documented status), a declined payment, a PSP error, and
  partial amounts where they are supported.
- The notify handler: a correctly signed message is accepted, a tampered body and a wrong signature are
  rejected, a replayed or stale message is handled the way the webhooks page says, and the PSP gets the
  acknowledgement it documents.
- One end-to-end test that registers the gateway on a `PayumBuilder` with a fake HTTP client (or a fake
  SDK service via `addGlobalService()` or `configureContainer()`), as in the build-a-gateway tutorial,
  and runs a capture through the redirect round trip.

## 5. Verify

1. Run the package's tests. In the monorepo: `XDEBUG_MODE=off SYMFONY_DEPRECATIONS_HELPER=weak
   vendor/bin/phpunit src/Payum/<Name>`.
2. Run static analysis and the coding-standard check if the project has them (`vendor/bin/phpstan`,
   `vendor/bin/ecs check` in the monorepo). New code adds no baseline entries.
3. Run the conformance check from the package root:

   ```bash
   php <skill-dir>/scripts/check_gateway.php vendor/autoload.php 'Vendor\Payum\Psp\PspGateway' \
     --config='{"secretKey":"sk_test_placeholder"}'
   ```

   It checks the no-argument constructor, metadata, the config and gateway naming each other, the
   handler map, that declared capabilities do not repeat derived ones, templates and middleware, and
   that `registerGateway()` and `getPayum()` build the gateway. The JSON holds the config's constructor
   arguments; use placeholders only.
4. Re-read the ledger against the code: every PSP endpoint, field, header and status the code uses has
   a row with a URL, and every "build" row in the plan has code and a test.

## Monorepo packages

In the Payum repository, a new gateway package also needs:

- `src/Payum/<Name>/composer.json` with `payum/core` required at the same constraint as the other
  packages, and the same dependency added to the root `composer.json` (`require`, `replace` with
  `self.version`). Dependency changes always go in both files.
- A line in `scripts/subsplits` (`src/Payum/<Name>|<remote>|Payum/<Name>`). Creating the split
  repository on GitHub is the maintainer's job: list it as a follow-up, do not do it.
- Its `Tests/` and `Resources/` directories added where `phpunit.xml.dist` lists the other packages'.
- The conventions in the repository's `CLAUDE.md`: Yoda conditions, single quotes, minimal comments,
  `trigger_deprecation()` for any deprecation, PHPStan level 6 clean.

## PHP versions

Use what the floor allows, and nothing above it, even if the installed PHP has it:

| Floor | Adds |
| :--- | :--- |
| 8.1 | constructor promotion, `readonly` properties, enums, `never`, `new` in initialisers, first-class callables, pure intersection types, `array_is_list()` |
| 8.2 | `readonly` classes, standalone `null`/`true`/`false` types, DNF types |
| 8.3 | typed class constants, `#[\Override]`, `json_validate()` |
| 8.4 | property hooks, asymmetric visibility, `new` without parentheses in chains, `array_find()` |

The same goes for an SDK: an SDK version whose own PHP requirement is above the floor cannot be used
at that version. Pick an SDK release that supports the floor, or raise the decision with the user.

## Before you say it is done

- [ ] Every PSP fact in the code traces to a ledger row with a URL from the PSP's own documentation.
- [ ] Every Payum class, method and interface used exists in the installed `payum/core`, used the way
      the 2.x docs describe.
- [ ] Every feature the PSP documents is built, listed as a core gap with issue text, or listed as not
      offered. No workaround stands in for a core gap.
- [ ] Capabilities: derived ones come from handlers; each declared one has a ledger source and code
      that does it.
- [ ] Metadata: name, website and logo checked on the PSP's site, logo source and licence stated.
- [ ] The official SDK is used, or the ledger says why it is not.
- [ ] Dependency ranges sit inside core's; no PHP feature above the floor; only PSR HTTP interfaces.
- [ ] Tests, static analysis and `check_gateway.php` pass. Say which ones you ran and what failed.
- [ ] The summary names what was built, the capabilities, the core gaps (each with its existing issue
      link, or new issue text), what
      the PSP does not offer, any doc/code mismatch you found in Payum, and any decision the user still
      has to make.

# Capabilities and metadata

An application builds its "add a payment method" screen, its refund button and its currency picker
from what the gateway class says about itself. Take every value from the PSP's documentation and the
code you built, never from what the PSP probably supports.

## Capabilities

`Payum\Core\Gateway\Capability` has two kinds of case. Read the current list from the installed
`payum/core` and the defining-a-gateway page.

**Derived from `handlers()`. Never declare these.** `Authorize`, `Cancel`, `Capture`, `Payout`,
`Refund`, `Sync`, and `Webhooks` (from a notify handler). A gateway has them exactly when it lists the
handler.

**Declared with `DeclaresCapabilities::capabilities()`.** Each needs a ledger row and code that does it.

| Capability | Declare it when |
| :--- | :--- |
| `PartialCapture` | the PSP documents capturing less than the authorized amount, and the capture handler sends `$context->amount()` |
| `PartialRefund` | the PSP's refund endpoint takes an amount, and the refund handler sends it |
| `MultiCurrency` | one merchant account takes payments in several currencies, as the PSP documents, and the handlers send the payment's currency |
| `Recurring` | the gateway's own operations can set up or charge repeat payments in the way the PSP documents |
| `StoredPaymentMethods` | the gateway's operations can charge a saved card or account later |
| `ThreeDSecure` | 3-D Secure runs inside the PSP's flow the gateway uses, or the gateway returns `Challenge` |

Rules:

- Declare what the gateway does, not what the PSP offers. If the PSP supports partial refunds but you
  did not build the amount path, do not declare `PartialRefund`.
- Capabilities cannot depend on the merchant's account. If a feature exists only for some account types
  or countries, declare it only if the gateway handles the rest correctly (the handler throws a clear
  `LogicException` or the PSP returns an error the handler maps), and say so in the README.
- If a handler cannot do what a command asks, throw `Payum\Core\Exception\LogicException`. Payum does not
  enforce capabilities.
- `scripts/check_gateway.php` prints the full capability list and fails when a declared one repeats a
  derived one.

## Metadata

The gateway class takes no constructor arguments and returns the same metadata for every merchant.

| Method | Return | Check |
| :--- | :--- | :--- |
| `name()` | The PSP's product name as the PSP writes it, plus the product when the package ships several gateways ("Paystack", "Stripe Checkout") | the PSP's own site, today |
| `websiteUrl()` | The PSP's developer docs for this product, or its homepage, as `League\Uri\Uri` | fetch it: https, and it lands on the PSP's page, not a redirect elsewhere |
| `logo()` | `Logo\Path::create(__DIR__ . '/Resources/logo.svg')` for a file in the package; `Logo\Url::create(...)` for the PSP's official asset | see below |

`League\Uri\Uri::new()` exists in `league/uri` 7 only. The Payum docs require `league/uri: ^7.0` in a
gateway's `composer.json`; follow them, and check the range sits inside core's.

**The logo.** Prefer an SVG in `Resources/` with `Logo\Path`, so it works offline and survives the PSP
moving its site. Take it only from the PSP's brand, press or media page, and check that its brand terms
allow redistribution; record the page and the terms in the ledger. If the terms are unclear or there is
no downloadable asset, use `Logo\Url` pointing at the PSP's official image file (an `.svg` or `.png`
that answers with an `image/*` content type, never a brand page) and ask the user to confirm. If you
find neither, say so and leave the decision to the user. Never draw, trace or approximate a logo.

**The package.** `composer.json` `description` and `keywords` name the PSP and its flows, and the
README's registration example uses `registerGateway()` with the config class.

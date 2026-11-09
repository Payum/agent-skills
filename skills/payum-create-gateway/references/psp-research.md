# Researching the PSP

The research decides what the gateway does. Its output is the research ledger: a table of facts, each
with the URL it came from. Code is written from the ledger, never from memory of the PSP.

## Where to look

In this order of trust:

1. **The PSP's API reference**, and its OpenAPI or JSON schema if it publishes one (look for
   "OpenAPI", "Swagger", "Postman collection" or a GitHub repository under the PSP's own organisation).
   A schema gives exact field names, types and enum values; prefer it to prose.
2. **The PSP's integration guides** for the flow: what happens in which order, what the customer sees,
   what to verify on return.
3. **The official SDK's source** (on GitHub or Packagist) for what the SDK covers and how it is
   configured. The SDK is evidence of how the API behaves only where the API docs say nothing.
4. **The PSP's changelog or API versioning page**, to pin the API version you build against.

Not evidence: third-party blog posts, Stack Overflow, community SDKs, other gateways' code (Omnipay
drivers, WooCommerce plugins), and your own memory. They can tell you where to look, never what is
true.

Many PSP documentation sites cannot be read with a plain fetch: some render with JavaScript and return
an empty page, others sit behind a bot challenge (Cloudflare) and return 403. Expect this, and work
through these in order, stopping at the first that gives you the content:

1. The page with `.md` or `.json` appended, or the site's `llms.txt`.
2. The PSP's own GitHub organisation: an OpenAPI repository, a docs or code-snippets repository, the
   official SDK's source and tests. These are the PSP's own words and count as primary sources.
3. A browser tool, if one is available.
4. For a JavaScript app, the content bundled in its JS files (find them in the page's `<script>` tags).
5. An Internet Archive copy (`https://web.archive.org/web/2/<url>`). Record its capture date in the
   ledger and flag anything older than about a year for the user to re-check.

If a page you need stays unreadable, say so and ask the user for the content. Do not reconstruct it,
and do not build the feature it describes: an operation you could not read about is left out, with
the pages you tried listed in the plan.

## The checklist

Answer every question, with a source, or write "not documented" with the pages you checked. A "not
documented" answer for an operation means the gateway does not offer it.

**Account and access**
- Product name as the PSP writes it, the regions or countries it serves, and the API base URLs for
  live and test.
- How a request authenticates (header, scheme, which credential) and every credential a merchant must
  supply. Which ones are secret and which are public (publishable keys for the browser).
- How test mode is selected: separate keys, a separate host, or a flag.
- API version: how it is selected, and the one you build against.

**Taking a payment**
- The integration flows the PSP offers (hosted page redirect, form POST redirect, embedded JS or
  popup, direct card API, wallets) and which one it recommends.
- For the chosen flow, step by step: the request that starts a payment and its required fields, where
  the customer is sent and how, how they come back (return URL, query parameters), and what the
  merchant must call to confirm the result. Many PSPs say never to trust the return redirect alone:
  note it.
- Amounts: units (minor units or decimals), per-currency exceptions, minimums, and the supported
  currencies. Whether one account takes several currencies.
- The PSP's payment statuses, with their meaning, so each can be mapped to a `PaymentStatus`.
- Decline and error responses: how a declined payment differs from a fault, error codes and decline
  reasons.
- References: the merchant reference field, its length and charset limits, and metadata fields.

**Other operations** (each: endpoint, required fields, statuses, limits)
- Authorize then capture, partial capture, how long an authorization lasts.
- Cancel or void, and what it applies to.
- Refund, partial refund, multiple refunds, refund statuses (refunds are often asynchronous).
- Fetching a payment's current state (for sync).
- Payouts or transfers to a recipient.
- Saved payment methods (tokens, customers, mandates) and charging them later.
- Recurring (subscriptions, plans, recurring mandates).
- 3-D Secure: whether the PSP runs it inside its flow, or hands the merchant a challenge.
- Idempotency: header or field, and its rules.

**Webhooks**
- The events and their payload shape, how the merchant registers the URL (dashboard or per-request
  field), and whether a per-payment notify URL can be sent.
- The signature: algorithm, which bytes are signed (raw body, specific fields, sorted parameters),
  which header carries it, which secret signs it. If there is no signature, the documented way to
  validate (a call back to the PSP, an IP list).
- Timestamps or replay protection, retries, and the response the PSP expects.

**Metadata**
- The official name, the developer docs URL, and the brand or press page with the logo and its usage
  terms.

## The ledger

Write it as `PSP-RESEARCH.md` in the package directory, one section per checklist group:

```markdown
# <PSP> research ledger
API version: <version>. Researched <date>.

| Fact | Value | Source |
| --- | --- | --- |
| Auth | `Authorization: Bearer <secret key>` | https://... |
| Amount unit | minor units (kobo for NGN, cents for USD) | https://... |
| Status `abandoned` | customer left without paying | https://... |
| Payouts | not documented for this product; checked <urls> | |
```

Quote enum values and field names exactly as the PSP writes them. When two pages disagree, record both
and use the API reference, or ask the user if the reference itself is unclear.

Do not commit the ledger unless the user asks. It is the evidence behind the plan and the summary, and
it goes stale as the PSP changes.

## The SDK decision

The official SDK is the default way to call the PSP. It is maintained by the people who change the
API, so it tracks new versions, fields and auth changes the gateway would otherwise have to chase.

**Official** means published by the PSP itself: under the PSP's GitHub organisation or Packagist
vendor, or linked as official from the PSP's own docs. A "community library" listed on the PSP's site
is not official, even if it is popular.

Use the official SDK unless one of these holds, and record which in the ledger:

| Reason not to use it | How to check |
| --- | --- |
| There is none | the PSP's docs list no PHP SDK, and there is no PHP package under its GitHub organisation or Packagist vendor |
| It is unmaintained | no release in about 18 months while the API has changed since, or the repository is archived or marked deprecated |
| It does not support the PHP floor, or conflicts with core's dependencies | its `composer.json` `require.php` and shared packages, checked against `payum/core`'s |
| It lacks what the gateway needs | an endpoint or field the plan builds is missing from the SDK, and the SDK offers no raw-request escape hatch |
| It cannot work inside Payum | for example it reads credentials only from globals or environment variables and cannot be configured per gateway instance |

If the SDK lacks one endpoint but is otherwise fine, use it, and call that one endpoint through the
SDK's own raw-request method if it has one, or through a small API class on PSR-18 otherwise.

When you use the SDK:
- Require the latest major that supports the PHP floor, with a caret range.
- Configure it per gateway in `configureContainer()` from the config object; never through static or
  global state, which would leak one merchant's credentials into another gateway.
- If it accepts a PSR-18 client and PSR-17 factories, pass Payum's shared ones. If it insists on its own
  HTTP client, accept that and say in the README that the application's PSR-18 client is not used for
  this gateway.
- Catch the SDK's exceptions at the handler boundary and turn declines into `failed()` results; let
  everything else propagate.

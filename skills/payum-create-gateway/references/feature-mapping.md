# Mapping PSP features to Payum 2.x

Each row says where a PSP feature goes in a 2.x gateway. The Payum docs page named in the row is the
authority on the details; re-read it when you build the piece. If a PSP feature fits no row, check the
docs index (`https://payum.dev/docs/llms.txt`) and ask the docs (`<page>.md?ask=...`) before
concluding it is a core gap.

## Operations

| PSP feature | Payum piece | Docs page |
| --- | --- | --- |
| Take a payment in one step | `CaptureHandler` implementing `CaptureHandlerInterface`, returning `CaptureResult` | handlers, results |
| Hold funds, take them later | `AuthorizeHandler` (`AuthorizeResult`, with `expiresAt` if the PSP documents a hold period) plus a `CaptureHandler` that captures an authorized payment | handlers, commands |
| Capture less than authorized | the capture handler sends `$context->amount()`; declare `Capability::PartialCapture` | commands, defining-a-gateway |
| Void an authorization, cancel an unpaid payment | `CancelHandler` (`CancelResult`). Only for an operation that calls something off at the PSP | commands |
| Refund, partial refund | `RefundHandler` (`RefundResult`); declare `Capability::PartialRefund` when the PSP takes an amount | commands, results |
| Look up a payment's current state | `SyncHandler` (`SyncResult`). Only when the PSP has a "retrieve" endpoint | commands |
| Send money to a recipient | `PayoutHandler` (`PayoutResult`), acting on a payout subject | commands |
| Webhooks or IPN | `NotifyHandler` with `verify()` and `handle()` | webhooks |

## How the customer is sent through the payment

These are the next actions a pending result can carry. The handler describes what the customer must
do; the application carries it out.

| PSP flow | Next action |
| --- | --- |
| Redirect to a hosted page (URL from an API response) | `Redirect` |
| A form the merchant must POST to the PSP (signed fields) | `PostRedirect` with the fields |
| Embedded JS, popup, drop-in or card form on the merchant's page | `RenderTemplate` with a template the gateway ships; the form posts back to the token's target URL and the next capture run reads the post from `$context->httpRequest()` |
| 3-D Secure challenge the merchant must start | `Challenge` |
| The PSP is still working and has nothing for the customer to do | `Poll` |
| Finished, success or not | no next action |

A capture runs again when the customer comes back. Store the PSP's reference in `$context->state()` on
the first run, and on the second run confirm the outcome with the PSP's API (or the signed data the PSP
documents as trustworthy), never from unsigned return parameters alone.

## Operations the PSP finishes later

Many PSPs only accept a refund, a void or a capture of an authorization when you ask, and report the
outcome by webhook. The named `pending()` constructors set the payment's status to `Pending`, which
would hide a captured payment behind `Pending` while its refund is in flight, with nothing to restore
it if the refund is refused. Until core has a result for "accepted, outcome later"
([Payum/Payum#1096](https://github.com/Payum/Payum/issues/1096)), build these results with a null
status (the results page: null means nothing changed), the PSP's request id as `transactionId`, and the
response in `raw`, and let the notify handler set the final status. Check the issue first: once it is
closed, use what it added.

## Webhooks sent to one dashboard URL

Some PSPs send every event to one URL set in their dashboard, with no per-payment notify URL. The
application then routes that endpoint and dispatches `NotifyCommand::forGateway()`, and the handler
runs with no subject. Payum 2.x cannot yet let the handler name the payment an event is about
([Payum/Payum#1097](https://github.com/Payum/Payum/issues/1097)). Until it can:

- Verify the message in `verify()` as usual.
- In `handle()`, with no subject, return `NotifyResult::ignored()` or a result carrying the PSP's
  reference as `transactionId`, and document in the README how the application finds the payment by
  that reference and dispatches `NotifyCommand::forPayment()`.
- With a subject (the application's second dispatch), check the reference against the state and
  return the status.

Never reach into Payum's internals to find the payment yourself: no `payum.*` container keys, no token
storage, no encoding tokens into PSP references. Check the issue first: once it is closed, use what it
added.

## Declared capabilities

Declare these with `DeclaresCapabilities` only when the gateway you built does them, with a ledger
source each: `MultiCurrency`, `PartialCapture`, `PartialRefund`, `Recurring`, `StoredPaymentMethods`,
`ThreeDSecure`. See [capabilities-and-metadata.md](capabilities-and-metadata.md).

`Recurring` and `StoredPaymentMethods` are capabilities, not operations: there is no "create
subscription" or "save card" command. Declare them only when the operations the gateway does have
cover the feature (for example the capture handler can charge a stored token the payment carries, as
the PSP documents). If the feature needs an operation of its own, it is a core gap.

## Statuses

Map each PSP status in the ledger to one `Payum\Core\Result\PaymentStatus` case. Read the cases from
the installed `payum/core` (`src/Result/PaymentStatus.php`) and the results page, not from this file.
Common shapes:

| PSP says | Usually |
| --- | --- |
| succeeded, paid, settled, completed | `Captured` |
| authorized, held, requires capture | `Authorized` |
| processing, pending, in progress, awaiting | `Pending` |
| abandoned, cancelled by the customer, voided | `Canceled` |
| expired, timed out | `Expired` |
| declined, failed, rejected | `Failed` with a `Failure` and a `FailureReason` |
| refunded / partially refunded | `Refunded` / `PartiallyRefunded` |
| dispute opened / dispute lost | `Disputed` / `ChargedBack` |

"Usually" is not enough: read what the PSP says each status means. A status whose meaning does not
match any case, or matches two, is a question for the plan. A null status in a result means "nothing
changed", which is right for an event the gateway noted but that moves no money.

## Core gaps

A core gap is a feature the PSP documents that has no place in Payum 2.x: no command for it, no result
that can express its outcome, no next action for the customer step it needs, or a container or
template rule the gateway would have to break. Typical examples: split payments and marketplace
transfers, payment links or invoices created without a payment, subscription and plan management,
saving a card without a payment, disputes you can answer through the API, terminals and in-person
payments, and reporting or balance endpoints.

Before you call something a core gap, check the docs index and ask the docs: Payum 2.x is moving, and a
feature missing from your memory may exist now.

Then leave it out of the code entirely, and do not:

- add a command, result or next-action class of your own;
- overload an existing command (a refund that "also" does a transfer, a capture that creates a
  subscription when a flag is set in the state);
- put feature switches in the state or the config that applications must know about;
- extend or decorate Payum's internal classes to change their behaviour.

Then check whether core already tracks the gap: search the open issues
(`gh issue list -R Payum/Payum --search "<feature>" --state open`, or
`https://github.com/Payum/Payum/issues?q=is:open+<feature>`). Many common gaps have an issue
(stored payment methods, subscriptions, line items, split payments, payment links and others). If one
exists, link it in the plan, the summary and the README, and write a short comment the user can add
to it with this PSP's doc link, instead of new issue text. Only for a gap with no issue, write issue
text for `payum/core` and put it in your summary. The user files or comments; you never post anything
yourself.

```markdown
### <Feature> support for gateways

**PSP:** <name>, <link to the PSP's docs for the feature>
**What the PSP offers:** <two or three sentences, from the docs>
**What is missing in payum/core:** <the command, result field, next action or rule that would be needed,
and why the existing ones cannot express it>
**Other PSPs with the same feature:** <only ones you have a doc link for, or "not checked">
**Suggested shape:** <optional; a command name and what its result would carry>
```

List each gap in the README's "Not supported" section too, one line each with its issue link when it
has one, so a merchant knows before they integrate.

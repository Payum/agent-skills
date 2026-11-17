---
name: payum-upgrade-symfony
description: Upgrades a Symfony application that uses Payum 1.x through PayumBundle to Payum 2.x. It updates the Composer packages, fixes what breaks (the payment status column, Propel storages, tag aliases, DBAL 4, typed signatures), moves gateways whose packages ship a 2.x config class from `factory` to `config`, replaces deprecated controller code (createCaptureToken, GetHumanStatus, Capture/Refund requests, getTokenFactory) with prepare(), done() and commands, and reports which installed gateway packages have a newer 2.x-ready release. Use it whenever someone wants to upgrade, update or migrate their Symfony app, payum-bundle setup or payment integration to Payum 2 / v2 / 2.0, or is cleaning up Payum deprecation notices in a Symfony project. Do not use it to port a gateway package itself (that is payum-migrate-gateway), to build a new gateway (payum-create-gateway), or for Laravel or plain-PHP applications.
license: MIT
compatibility: Symfony 6.4, 7 or 8 application with payum/payum-bundle; targets payum/core 2.x, PHP 8.1+, Composer. Needs network access to payum.dev for the current upgrade guides.
---

# Upgrade a Symfony application to Payum 2

Move a Symfony application's Payum integration from 1.x to 2.x. PayumBundle supports both versions and
does most of the work; the application needs a handful of changes, then can adopt the 2.x API at its own
pace. This skill changes the **application**: its `composer.json`, its `config/`, its entities, its
controllers and any code of its own that talks to Payum.

It does not change gateway packages. It finds out which installed gateways have a 2.x-ready version and
tells the user, but porting a gateway is a separate job (the `payum-migrate-gateway` skill). It does not
upgrade Symfony, PHP or Doctrine beyond what Payum 2 requires, and stops to ask if those need to move.

The work is four phases, each one leaving the application working:

1. **Update the packages** and **fix what breaks**. After this the app runs on 2.x with deprecations.
2. **Move gateways to config classes**, for gateway packages that ship one.
3. **Replace deprecated application code**, where the gateway behind it allows it.
4. **Report** what changed, what remains, and which gateway upgrades are available.

## 1. Read the current guides

Payum 2 is moving, and the guides are the source of truth. Fetch both pages and read them in full before
changing anything, every time this skill runs; do not work from memory or from the summaries below:

- `https://payum.dev/docs/v2/framework-integrations/symfony/upgrading.md`: the Symfony upgrade. This is
  the main guide.
- `https://payum.dev/docs/v2/upgrading/upgrading.md`: the general 1.x upgrade. Use it for code that goes
  around the bundle: an own `PayumBuilder`, own storages, verifiers, extensions, actions, HTTP clients.

Fetch any page they link to when you reach the step that needs it (append `.md` to a docs URL; the index is
`https://payum.dev/docs/llms.txt`). The ones you will usually need: Register gateways
(`framework-integrations/symfony/gateways.md`), Use your services in Payum (`.../symfony/services.md`),
Storages, Tokens, Payment operations, Payment status, Middleware and Events.

When this skill and the fetched guide disagree, follow the guide. When the guide and the installed code
disagree, the code in `vendor/payum/` is what runs: check class names and signatures there before writing
them. If the pages cannot be fetched, stop and tell the user; do not upgrade from memory.

## 2. Establish the facts

1. **Confirm it is a Symfony app on PayumBundle.** `composer.json` requires `payum/payum-bundle` and the
   project has `bin/console`. If it uses Payum without the bundle, the general guide applies instead; say
   so and ask before continuing.
2. **Check the working tree.** Run `git status`. If there are uncommitted changes, ask the user whether to
   continue on top of them. Suggest a branch, but do not create one or commit unless asked.
3. **Run the inventory:**

   ```bash
   python3 <skill-dir>/scripts/inventory.py <project-dir>
   ```

   It reports the installed versions, every Payum gateway package and whether its installed version ships
   a 2.x config class, the gateways under `payum.gateways` and how each is registered, and every line in
   `config/` and `src/` that breaks on 2.x or uses deprecated API. It reads files only. It is pattern
   based and reads YAML gateway config only: open each file it lists, read XML or PHP bundle config
   yourself, and search for Payum usage it may have missed (`grep -rn 'Payum\\' src config`) before you
   trust it.
4. **Record a baseline.** Run the test suite and `bin/console lint:container` now, so you can tell later
   which failures are yours. If there are no tests, say so in the summary.
5. **Check the requirements** against the guide's table: PHP 8.1+, Symfony 6.4/7/8, and the Doctrine,
   Twig and PHP-DI versions. If Symfony or PHP is too old, stop: upgrading those is a separate job. Tell
   the user what has to move first.

## 3. Phase 1: update the packages and fix what breaks

### Packages

1. **Find a 2.x-compatible version of every gateway package.** For each package in the inventory's gateway
   table, run `composer show --all <package>` and read the `require` of its newest releases. A package
   whose `payum/core` constraint does not allow `^2.0` in any release blocks the upgrade. Stop and list
   the blockers for the user: they must replace the gateway, wait for a release, or port it themselves.
2. **Require the new versions together**, as the guide shows: the bundle, `payum/core:^2.0` and every
   gateway package with a constraint that allows 2.x, with `--with-all-dependencies`. If the app requires
   the `payum/payum` monorepo package, require `payum/payum:^2.0` and drop any of its gateways listed on
   their own. Pick, for each gateway, the highest release that supports `payum/core` 2, even when it is
   still a 1.x-style gateway: it keeps working through its factory.
3. If Composer refuses, read the conflict, fix the constraint it names, and retry. Do not add
   `--ignore-platform-reqs` or loosen unrelated constraints to force it through.
4. If a 1.x gateway's API class type-hints `Http\Message\MessageFactory` or `StreamFactory`, require
   `php-http/message-factory` and `php-http/message`, as the general guide says.

### Breaks

Go through the "Fix what breaks" sections of **both** guides and fix each one the inventory or your own
reading found. The usual ones in a Symfony app:

- **Payment status column.** Payum's `Payment` and `Payout` gain a protected `$status` and a `status`
  column. If the app's entity already has a status property or `getStatus()`/`setStatus()`, follow the
  guide's "If your subclass already has a status" section exactly: the fix depends on whether the existing
  column holds Payum status values. Ask the user when you cannot tell from the code.
- **Propel storages** become `doctrine`, `filesystem` or `custom` under `payum.storages`. Ask which one if
  the app has no Doctrine storage to copy.
- **Replaced `payum.core_gateway_factory_builder`**: the factory it builds extends
  `Payum\Bundle\PayumBundle\PayumCoreGatewayFactory`.
- **`alias` on `payum.action`, `payum.api` or `payum.extension` tags** is ignored. Work out what the
  aliased service was replacing, and tell the user that it now runs next to the default instead of in its
  place, so behaviour may change. Fix it if the guide gives a way; otherwise flag it.
- **Doctrine DBAL 4** needs the `object` type registered under `doctrine.dbal.types`.
- **Classes that extend or implement Payum classes** (storages, registries, token factories, verifiers,
  `CreditCard`) need the 2.x signatures from the guide's table.

### Database

Generate the schema change with `bin/console doctrine:migrations:diff` if the app uses Doctrine Migrations,
and show it to the user. Never run `doctrine:schema:update --force` or a migration against a database
without asking: it may be a shared or production database. With MongoDB ODM there is nothing to migrate.

### Check it runs

Run `bin/console cache:clear`, `bin/console lint:container` and the test suite. Compare with the baseline
and fix what you broke. Then tell the user that the app can be deployed at this point, after a test payment
through each gateway, and that the remaining phases remove deprecations.

## 4. Phase 2: move gateways to config classes

Sort every gateway under `payum.gateways` into one of these, using the inventory rerun after the update:

| Case | What to do |
| --- | --- |
| Installed package ships a config class (implements `Payum\Core\Config\GatewayConfig`) | Switch it, below. |
| Installed package has none, but a newer release does | Do not upgrade it yourself. Recommend it in the report with the version. Keep `factory`. |
| No release ships one | Keep `factory`. It works and raises a deprecation until the package ports. |
| Gateway comes from `dynamic_gateways` (stored in the database) | Keep it. These are always built from the factory name. |
| Gateway package lives in the app's own `src/`, or is the user's own package | Out of scope. Keep `factory`; point the user to `payum-migrate-gateway`. |

To find out whether a newer release ships a config class, read that release's `UPGRADE.md` or
`CHANGELOG.md` in the package's repository (the `source` URL in `composer show --all <package>`), or look
for a class implementing `GatewayConfig` in it. Say in the report which way you checked.

To switch a gateway:

1. Read the gateway package's `UPGRADE.md` and its config class constructor in `vendor/`. They say which
   1.x options become which constructor arguments, and what happens to payments in progress.
2. Replace `factory` and its options with `config: <ConfigClass>` and `arguments:`, mapping each option to
   a constructor argument by name. Keep `%env()%` references as they are. Keep the gateway's name: stored
   tokens and payments carry it.
3. Remove `payum.action`, `payum.api` and `payum.extension` tags that target this gateway (by `gateway`
   or `factory`): they stop the container build for a config-registered gateway. Replace what they did as
   the guide says: a handler passed to the config class, a middleware, or an event listener. If the
   replacement is not obvious, keep the gateway on `factory` and flag it rather than drop behaviour.
4. Run `bin/console lint:container` and the tests.

## 5. Phase 3: replace deprecated application code

Work through the inventory's "Deprecated" list, using the before/after code in the fetched guides. Each
change is independent. Two constraints decide where a change is safe; check them at each call site by
working out which gateways the code runs against:

- **Status and events need a config-registered gateway.** Payum records the status on the payment, and
  dispatches PSR-14 events, only when it runs a command against a gateway built from handlers. Replace
  `GetHumanStatus` with `$payum->done($request)` and `getStatus()` only where every gateway that code
  serves is registered by config class. Keep `GetHumanStatus` and `EventDispatcherExtension` otherwise,
  and say so in the report.
- **Commands at a 1.x gateway need the legacy adapter.** Executing a command at a gateway still on
  `factory` fails unless it is wrapped with `Payum\Core\Legacy\LegacyGatewayAdapter::wrap()`. The adapter
  refuses commands that carry an amount, a reason or an idempotency key: never turn a partial refund into
  a full one to get past it. Keep the 1.x request in that case.

Changes that are safe for every gateway:

- `getTokenFactory()->createCaptureToken()` after a storage update becomes `$payum->prepare()`; other
  token types go through `getTokenIssuer()->create()` with a `TokenPurpose`.
- `verify()` gets the Symfony `Request`, never `$_REQUEST`.
- Classes from `Payum\Core\Bridge\Symfony\` move to the same path under `Payum\Bundle\PayumBundle\`.
- `ApiAwareInterface` in the app's own actions becomes a constructor argument; `httplug.*` keys and
  Payum's HTTP client interfaces become PSR-18/PSR-17; the rest of the general guide's "Other
  deprecations" table.

The app's own actions and extensions keep working on gateways registered by `factory`. Move an extension
to a middleware or an event listener (the Symfony services page shows how) only when it serves a
config-registered gateway, or when the user asks.

After each group of changes, run the tests. Then run them once with deprecations collected to list what
remains.

## 6. Report

End with a summary the user can act on:

1. **Changed**: files, grouped by phase, one line each.
2. **To run**: the generated migration, and the test payments to take (one per gateway).
3. **Gateways**: a table of each gateway with its package, installed version, how it is registered now,
   and the recommended action ("upgrade `vendor/pkg` to `^x.y`, it ships `XConfig`", "keep `factory`, no
   2.x release yet", "your own gateway: see payum-migrate-gateway"). Ask whether to apply the recommended
   upgrades; do not apply them unasked.
4. **Left on 1.x API, and why**: each remaining deprecation with the reason it stays (gateway still on
   `factory`, adapter refuses the command, behaviour of a tag alias unclear).
5. **Decisions for the user**: anything you flagged and did not change.

## Checks before finishing

- Both guides were fetched in this session; the summary says so, or says why not.
- `composer.lock` resolves `payum/core` 2.x, without `--ignore-platform-reqs`.
- `bin/console cache:clear` and `bin/console lint:container` pass; the test suite passes, or fails only as
  it did at the baseline.
- No file under `vendor/` was edited, and no gateway package was ported.
- No database was changed without the user's consent.
- Every gateway kept its name.
- `GetHumanStatus` was replaced only for gateways registered by config class; no command that carries an
  amount was sent through `LegacyGatewayAdapter`.
- Every recommended gateway upgrade names the package, the version, and how you confirmed it ships a
  config class.

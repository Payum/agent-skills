# Spotting existing payment provider code

Read this in step 2 to find payment code the app already has. It lists signs of a provider, not the
Payum package to replace it with: take that from the supported-gateways page and Packagist, because
gateway packages and their 2.x support change faster than this file.

## Composer packages

| Package in `composer.json` | Provider |
| --- | --- |
| `stripe/stripe-php` | Stripe |
| `paypal/paypal-server-sdk`, `paypal/rest-api-sdk-php`, `paypal/paypal-checkout-sdk`, `srmklive/paypal` | PayPal |
| `mollie/mollie-api-php` | Mollie |
| `adyen/php-api-library` | Adyen |
| `braintree/braintree_php` | Braintree |
| `checkout/checkout-sdk-php` | Checkout.com |
| `square/square` | Square |
| `razorpay/razorpay` | Razorpay |
| `yabacon/paystack-php` | Paystack |
| `klarna/*` | Klarna |
| `gocardless/gocardless-pro` | GoCardless |
| `league/omnipay`, `omnipay/*` | Omnipay, which wraps many providers. Read the installed `omnipay/*` driver names. Payum has an Omnipay bridge; check the supported-gateways page for its 2.x status. |
| `laravel/cashier*`, `sylius/*` | Not a Symfony-only integration or already has its own payment layer. Ask before adding Payum next to it. |

Packages not in the table: search Packagist for the vendor name, and read the package's description.

## Code without an SDK

```bash
grep -rniE 'api\.stripe\.com|paypal\.com|mollie\.com|adyen\.com|braintreegateway|checkout\.com|paystack\.co|razorpay\.com|squareup\.com|gocardless' src config templates
grep -rniE 'webhook|ipn|notify' src/Controller config/routes*
grep -nE '^[A-Z_]*(STRIPE|PAYPAL|MOLLIE|ADYEN|BRAINTREE|PAYSTACK|RAZORPAY|SQUARE|CHECKOUT)[A-Z_]*=' .env*
```

The last command lists variable names. Print names only, never values.

## What to record for each provider

- What it does today: one-off charge, hosted checkout redirect, embedded card form, subscription, refund,
  webhook.
- The files that hold it, and the routes a provider calls back (webhook URLs registered in its dashboard
  must keep working if the code is replaced).
- Where it stores payment state: its own entity, columns on the order, or nothing.

This is what step 3 needs to recommend a Payum gateway and to ask whether to replace, run side by side,
or leave the existing code.

# Payments with Flutterwave

NairaVoice can run on its built in sandbox bank (pretend money) or with
Flutterwave as the payment rails. Choose with `NV_BANK_ADAPTER`: `sandbox`
or `flutterwave`. The voice flows, PIN rules and limits are the same either
way, because both sit behind the same `BankAdapter` interface.

## How it works

Flutterwave is a payment provider, not a bank, so it does not keep a balance
for each person. Each NairaVoice user gets a **wallet** in NairaVoice's own
double entry ledger, and Flutterwave moves the money in and out.

* **Paying another NairaVoice user** moves money inside the ledger,
  instantly, with no Flutterwave call.
* **Paying any Nigerian bank account**: the account name is checked with
  Flutterwave first and read back to the user. After the PIN, the wallet is
  debited into a payout clearing account and Flutterwave is asked to send
  the money. If Flutterwave refuses, the money goes straight back. If
  Flutterwave later reports the transfer failed, the amount and the fee go
  back automatically, once.
* **Adding money**: each user gets a Flutterwave virtual account number,
  shown on the Account page. A payment into it is reported to
  `/v1/webhooks/flutterwave`, checked again with Flutterwave's API, and
  credited to the wallet exactly once.

Webhook bodies are never trusted for amounts or outcomes: every event is
checked again with Flutterwave before money moves.

## Set up (test mode, free)

1. Sign up at flutterwave.com. No business registration is needed for test
   mode.
2. In the dashboard, switch to **Test mode**, open **Settings, API keys**,
   and copy the **secret key** (it starts `FLWSECK_TEST`).
3. In **Settings, Webhooks**, set the URL to
   `https://<your link>/v1/webhooks/flutterwave` and type a **secret hash**
   of your choice (any long random text).
4. In Render, on the `nairavoice` service, **Environment** tab, set:
   * `NV_BANK_ADAPTER` = `flutterwave` (already set by the blueprint)
   * `NV_FLUTTERWAVE_SECRET_KEY` = your test secret key
   * `NV_FLUTTERWAVE_WEBHOOK_HASH` = the same secret hash
   * optionally `NV_FLUTTERWAVE_BVN`, needed for permanent virtual accounts
5. Save. Render restarts the service.

## Trying it in test mode

* **Send to a bank account**: use Flutterwave's test account, Access Bank,
  account number `0690000031` (up to `0690000041`). The name is checked
  with Flutterwave and read back. Test transfers are sent so they succeed
  after about a minute.
* **Send to another tester**: say their name if they are a saved contact,
  or use their NairaVoice wallet number from their Account page with the
  bank "NairaVoice Wallet".
* **New wallets start with ₦50,000 of test credit** so people can try
  payments at once (`NV_WALLET_OPENING_BALANCE_KOBO`). Set it to `0` before
  any real money is involved.

## Going live

Live keys move real money and need a registered business (CAC documents)
verified by Flutterwave, a funded Flutterwave balance for payouts, and each
user's real BVN for their virtual account. Change the secret key to the live
one and set `NV_WALLET_OPENING_BALANCE_KOBO=0`; nothing else in the code
changes.

## Known limits

* Not yet checked against Flutterwave live: the integration follows the
  fields in Flutterwave's published v3 OpenAPI spec and is tested against a
  fake Flutterwave, but no test key was available while building it. Try one
  transfer and one name check after adding your key.
* Whether a test virtual account can receive a simulated payment depends on
  Flutterwave's test mode; their documentation does not say how.
* Airtime still uses the ledger, not Flutterwave bill payments.
* The call to Flutterwave happens inside the database transaction that
  debits the wallet. If the database failed in the moment after Flutterwave
  accepted a transfer, the transfer would need reconciling by its reference.
  A production version would use an outbox and a reconciliation job.

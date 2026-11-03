# Becoming a real product: accounts, limits and billing

A plan, not built yet (3 Nov 2026). It starts with where things stand, then sets out what's missing in the order I'd build it, then records Chris's decisions.

## Where we are

**Guests**
- A guest gets a household (a kitchen, a cook called "You", their meals) tied to their browser session. Nothing asks them to sign up first.
- A guest can do everything an account can: plan meals, save their own recipes, share cook links, use the Sainsbury's list and the extension's basket check.
- The chat allows 300,000 tokens a day per household (about 15–20 messages), resetting at UK midnight (`assistant/limits.py`, decision 48).
- **The guest limit is easy to get round.** Clearing cookies or opening a private window gives a new household with a fresh allowance. The only real backstop is the $5-a-day spending cap across everyone.
- **That cap is shared.** If guests use it up, the chat stops for everyone, including people with accounts.
- Guest households are never cleaned up.

**Accounts**
- Sign-up takes a username and password (`web/views.py`). There's no email address, so:
  - no password reset (PROGRESS.md already flags this)
  - no verified contact
  - no receipts or reminders
- Signing up or logging in moves a guest's work into the account, if the account doesn't already have some.
- Accounts get 2 million tokens a day.
- There's no account page: no changing a password or name, no deleting an account, and no downloading your data.

**Nudges to sign up**
- There are two: a "Sign up" link in the top bar, and "sign up for more" under the chat allowance.
- Nothing nudges at the moments people would care: saving a recipe, sending a list to Sainsbury's, or coming back on another device.

**Billing:** nothing. No plans, prices, Stripe or tiers.

**Running it for real**
- It runs on Django's development server, with a debug default and a development secret key as fallbacks.
- There's no email sending.
- Logins have no rate limit, so password guessing isn't throttled.
- There's no error monitoring, no backups, no terms, no privacy policy, and no cookie notice.

## What's missing, in the order I'd build it

### 1. Proper accounts (built 3 Nov, decisions 142–148)
- **Log in with an email address**, verified by a link. Keep usernames working for the few existing local accounts, or move them over.
- **Password reset by email**, using Django's built-in reset views and an email provider (decision B).
- **An account page:** name, email, change password, plan and billing (once Stripe is in), download my data, and delete my account. Deleting removes the household and everything in it, and cancels any subscription.
- **"Sign in with Google" and "Sign in with Apple"**, which take the friction out of signing up on a phone (decision C).
- **Slow down repeated failed logins** (for example django-axes or a simple per-IP limit).

### 2. One place that says who can do what
- **One file, say `core/plans.py`, lists what each tier can do:** chat allowance, saving recipes, the Sainsbury's basket, and how many saved meals. Everything checks it, so changing what's paid is a one-line edit.
- **Checks go in the shared actions (`core/actions.py`, `meals/actions.py`)**, so the screens, the chat and the extension all follow the same rules. The chat then says "that needs an account" in its own words instead of failing.
- **The basket goes behind an account**, as you suggested. "Send to Sainsbury's" and the extension's basket check need Plus (decision A). The extension can't use the share token alone any more: it gets its own sign-in, or a link token tied to the account.
- **Saving recipes goes behind an account.** A guest can still plan with library dishes and tweak a meal's own steps. Saving a dish to "My recipes" asks them to sign up, and the work they've done comes with them.

### 3. Fairer limits
- **Count per person, not per browser session:** guests by session plus IP address (a small cap per IP each day), accounts by account.
- **Guest allowance:** a few chats, then "sign up to keep going". The work so far is kept.
- **Paid accounts get their own spending headroom**, so a burst of guests can't switch the chat off for them. Split the $5 overall cap into a guest pot and an account pot, with paid accounts only limited per person.
- **Show allowances as messages left, not percentages of tokens.**
- **Consider a monthly allowance for paid plans**, so a big Christmas planning session isn't cut off at midnight.

### 4. Stripe
- **Stripe Checkout for signing up to a plan**, and the **Stripe Customer Portal** for changing card, seeing invoices and cancelling. No card forms of our own.
- **A webhook (signed, and safe to receive twice) keeps a subscription record on the account up to date:** status, plan, renewal date. Entitlements read that record.
- **£2.99 a month or £24 a year, with a 14-day trial, card taken up front** (decision D).
- **Stripe Tax for UK VAT** once registered. Prices shown including VAT.
- **What happens when a payment fails or a plan is cancelled:** keep everything saved, and drop back to the free tier's limits at the end of the paid period.
- **Test mode end to end before any real card is taken.**

### 5. Guest housekeeping
- **Delete guest households idle for 30 days** (a daily management command), so the database doesn't fill with abandoned kitchens.
- **Tell guests their work is kept on this device for 30 days**, with a nudge to save it to an account.

### 6. Legal and trust
- **Terms of use and a privacy policy**, naming who handles the data: AWS Bedrock (EU) for the chat, Stripe for payments, and the email provider.
- **Cookie notice:** the session cookie is strictly necessary and needs no consent. Analytics would.
- **The UK data protection fee to the ICO**, if Wentworth isn't already registered.
- **The Sainsbury's extension:** check their terms before charging for it (decisions 126–129 kept it in the shopper's own browser). Gating it behind a paid plan makes that question more pressing.

### 7. Running it in public
- **Production setup:** gunicorn behind HTTPS, debug off, a real secret key (with no fallback when debug is off), secure cookies and allowed hosts.
- **Hosting and a domain** (decision E), with daily database backups.
- **Error monitoring** (Sentry or similar) and an uptime check.
- **Transactional emails:** verify email, reset password, receipt (Stripe sends its own), and "your trial ends soon".
- **A small admin view:** sign-ups, conversions, active subscriptions, chat spend per day, and the heaviest users (`llm_usage` already reports spend).
- **A support address**, linked from the account page.

### 8. Upsell moments (once 2 and 4 exist)
- **After the first plan:** "Save this meal to your account".
- **Saving a recipe:** "Sign up to keep your recipes".
- **"Send to Sainsbury's":** "Add everything to your basket with Roast Timer Plus".
- **Allowance running low:** say how many messages are left, and what a plan gives.
- **A simple pricing page** comparing Guest, Free and Plus.

## Decisions (Chris, 3 Nov)

- **A. Three tiers:**

| Tier | What it gets |
|---|---|
| **Guest** | Plan and chat a little; work kept on this device only |
| **Free account** | Meals and recipes saved everywhere; a bigger chat allowance |
| **Plus** | The Sainsbury's basket; the biggest chat allowance |

- **B. Email through Amazon SES.** The domain needs verifying, and SES needs taking out of its sandbox before it can email anyone.
- **C. Email and password, Google, and Apple, all from the start.** Apple needs a paid Apple Developer account (£79/$99 a year) and its own setup. Google needs a Google Cloud app and consent screen.
- **D. Plus costs £2.99 a month or £24 a year, with a 14-day trial, card taken up front.** Stripe's fee on £2.99 is about 24p (roughly 8%). The Plus chat allowance needs to keep a heavy user's model spend well under the price. That's worth checking against the real costs in `llm_usage` before launch.
- **E. Hosting on AWS in the EU,** next to Bedrock and SES: a small server or App Runner, with managed Postgres (RDS) and daily backups. **The name and domain are still open.**
- **F. Guests get about 10 chat messages**, plus a daily cap per IP address so private windows don't reset it. Editing by hand stays unlimited.

## Size

Rough order: 1 and 5 (accounts, housekeeping) first; then 2 and 3 (who can do what, limits); then 4 (Stripe); with 6 and 7 alongside; 8 last. Sections 1 to 3 are a few days of work. Stripe in test mode is about the same again. Legal and hosting depend on the decisions above more than on code.

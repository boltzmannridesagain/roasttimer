# Roast Timer: send to Sainsbury's (test)

A Chrome extension that adds a Roast Timer shopping list to your Sainsbury's basket in your own logged-in browser.
Roast Timer never sees your Sainsbury's login, and the extension only runs on sainsburys.co.uk.

**Load it (once):** Chrome → `chrome://extensions` → turn on **Developer mode** → **Load unpacked** → choose this
folder (`roasttimer/extension/sainsburys`; from Windows, `\\wsl$\Ubuntu\home\chris\wentworth\roasttimer\extension\sainsburys`).

**Use it:** log in at sainsburys.co.uk, then on a meal's **Shopping** tab in Roast Timer choose **Send to
Sainsbury's**. A panel in the corner shows each item being searched and added (the top result, skipping sponsored
ones), with Stop and Resume. It adds one of each; adjust amounts in the basket.

**Limits (it's a test):** it presses the site's own buttons, so a Sainsbury's redesign can break it (the selectors
are at the top of `content.js`). It picks the top search result, which isn't always what you'd choose. Desktop
Chrome only. Supermarkets' terms generally don't allow automated use; this runs in your own session at your request.

## How it chooses a product

Never a paid placement ("Featured" or "Sponsored"). Then one whose name has every word searched for, and the smallest
pack that covers the amount needed (the pack size is read from the name: 500g, 1.5kg, 1L, 4 pints). If nothing in
the search is in your basket yet, it adds one; if something is, it leaves that item alone. Check the picking with
`node extension/sainsburys/choose.test.mjs`.

## The check at the end (0.6.0)

When everything is added, the extension sends Roast Timer what was wanted, what it added and up to eight other
products from each search (`POST /api/basket-check`, using the meal's share link token, through `background.js`
because Sainsbury's pages can't call localhost). The model says which are wrong and which option to use instead.
For each one the extension goes back to that search, takes the wrong product out (Decrease, then Remove Item), adds
the better one and tops up the packs. Wrong items with no good option are flagged ⚠ in the panel. If Roast Timer
can't be reached, nothing is changed.

Tried live on 1 November 2026 with a two-item link that searched loosely on purpose (smoked paprika as "paprika",
unsalted butter as "butter"): both wrong picks were caught, taken out and replaced, in 19 seconds.

## First live test (1 November 2026, Chris's account)

Three items: carrots, milk, plain flour.
- **Carrots and flour:** added the right products (1 kg carrots, a 500 g bag of plain flour).
- **Milk:** added a sponsored chocolate milk, because only "Featured" was being skipped. Fixed since: paid results are
  skipped, and the name and pack size are matched. Checked against the real labels, but not run live again.
- **Login check:** wrongly stopped once, because Sainsbury's cookie box mentions signing in. Fixed: it now checks
  for the product's quantity counter.
- **Reloading the extension** clears a list in progress, so start it again from Roast Timer.
- **Second run (eggs, butter, rice):** Chrome was still running the old version (an unpacked extension only picks up
  changes when reloaded in `chrome://extensions`), so it chose sponsored products again: premium eggs, a butter-style
  spread instead of butter, and Tilda basmati. To try: reload the extension first, every time `content.js` changes.
- **Amounts:** one of each. It doesn't yet add several packs when one isn't enough.
- **Third run (cheddar, spaghetti, chopped tomatoes), with the new version loaded:**
  - No sponsored picks. Extra mature cheddar 400 g and spaghetti 500 g were right.
  - The tomatoes were a 4×400 g pack, because "4×" wasn't read. Fixed: multipacks count in full.

## The simpler route: Sainsbury's own list search

Sainsbury's website has **Search by list** (`/groceries/search-a-list-of-items`): paste items separated by commas and get
one results page with a tab for each item. The page's address carries the whole list, so a link opens it directly:

    https://www.sainsburys.co.uk/groceries/search?searchTerm=<first item>&searchList=<item>,<item>,...

Roast Timer's **Shop this list at Sainsbury's** now links there. It needs no extension and works on phones. The shopper
taps Add on each tab. If this extension is installed, it takes over from the same link and adds everything itself.
Sainsbury's also launched SmartLists (October 2026), an AI list tool in its app that maps a typed or photographed list
to products. It's app-only as reported, so there's nothing to link to from the web.

## Spike: calling Sainsbury's own services directly (1 November 2026)

Looked at the requests Sainsbury's own page makes, to see whether the extension could fill a basket in seconds.
- **Product search:** `GET /groceries-api/gol-services/product/v1/product?filter[keyword]=…&page_size=…`
  - Works from the shopper's tab and returns plain JSON (`product_uid`, `sainId`, `name`, prices) in about 0.5 s.
- **Adding to the basket:** the new site uses a Next.js server action: a POST to the search page with a `next-action`
  header (a 42-character ID that changes with every Sainsbury's release), `next-router-state-tree`, and a body of
  `[{sku, sainId, quantity, uom, selectedCatchweight, pickTime, storeNumber, slotBooked, isBasketCreated, telemetryJourney}]`.
  Replaying a captured Add for another product (with its `product_uid` and `sainId` from the search) was accepted
  (200, 0.5 s). Whether it reached the basket wasn't confirmed: see the next point.
- **The old basket service** (`/groceries-api/gol-services/basket/v2/basket`) shows an empty guest basket, and refuses
  the shopper's sign-in token (401). Baskets have moved to the server actions.
- **Bot protection:** the page sends usage telemetry to a scrambled address, and straight afterwards the session was
  signed out (sent to the login page). It may have been a timeout, but it's more likely Sainsbury's security reacting
  to the direct requests.

**Verdict:** possible in principle (search the products, then replay the site's own Add with each product's IDs, a few
seconds for ten items). But it's the most fragile route, it seems to trip Sainsbury's security, and it could get a
shopper's account flagged. Not recommended. The list search link is the safe route, and the button-pressing extension
(about a minute for ten items, or about 20 s if reworked to use the list search tabs) is the most automation worth
having.

## Timed run (version 0.3.0, 1 November 2026)

**5 items added in 31 seconds**, about 6 seconds each, so roughly a minute for ten. All five were the right product and
size: Greek yoghurt 500 g, orange juice 1 L, frozen peas 1.2 kg (the smallest bag covering 1 kg), stock cubes, and sliced
mushrooms 250 g.

Where the time goes, per item: about 2.5 s for Sainsbury's to serve the page (each list tab is a full page load), about
1–2 s for an Add to be confirmed, and about 1 s of settling and pause. The page load is the floor without the hidden
requests (ruled out above). Opening two or three tabs at once could roughly halve the total, but it's less like a
person shopping, so it would be more likely to trip Sainsbury's bot protection.

**Loading tip:** Chrome kept running an old copy until the extension was removed and loaded unpacked again from the WSL
folder. The panel title now shows the version, to make that obvious.

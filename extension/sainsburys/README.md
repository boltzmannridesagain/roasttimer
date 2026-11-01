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

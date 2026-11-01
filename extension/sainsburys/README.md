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

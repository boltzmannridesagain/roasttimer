# Private demo: from a chat to a Sainsbury's basket

For a close, private demo only (it uses Sainsbury's logo and an unofficial browser extension).

## Before the demo

1. **Empty the Sainsbury's basket.** The extension skips anything already in it.
2. **Log in at sainsburys.co.uk** in Chrome.
3. **Load the extension:**
   - `chrome://extensions` → **Load unpacked** → `\\wsl$\Ubuntu\home\chris\wentworth\roasttimer\extension\sainsburys`.
   - The card should say **0.6.0**, and the panel on Sainsbury's shows the version in its title. If it's older,
     remove it and load it again (0.6.0 asks for a new permission, to reach Roast Timer on localhost for the check).
4. **Start Roast Timer:** `docker compose up -d`, then http://localhost:8100. Use a fresh guest window, or delete old
   meals first.
5. **Check the chat allowance:** guests get 300,000 tokens a day, and cached prompt tokens count in full, so that's
   only about five or six chats. For demos, the local `.env` has `CHAT_GUEST_DAILY_TOKENS=2000000`. Restart with
   `docker compose up -d web` after changing it.
6. **Do one full rehearsal,** then empty the basket again.

## The script

1. **Home page:** type *"I want to do a spaghetti bolognese for four people on Tuesday at 8pm. I like to put dark
   chocolate and Lea & Perrins Worcestershire sauce in mine, and a splash of red wine."* and press **Plan it**.
2. **Chat:** it sets Tuesday 20:00 for 4 and adds the spaghetti bolognese meal (bolognese, pasta, garlic bread and a
   salad). Your extras appear as ✓ notes: dark chocolate, Lea & Perrins, red wine, and spaghetti instead of the
   recipe's dried pasta. Then the plan: start about 18:45.
3. **Plan:** the big moments and what happens when. **Timeline:** the chart.
4. **Shopping:**
   - Your extras are tagged **your extra**.
   - Cupboard staples (olive oil) sit under **You probably have these**, left out of the basket.
5. **Build my basket** (the Sainsbury's button):
   - Sainsbury's opens on its list search, with a tab per item, and the Roast Timer panel works through them.
   - It takes about 6 seconds an item, so roughly a minute for 12; speed this up in a recording.
   - It buys enough packs (two 400 g tins of tomatoes for 800 g).
   - **At the end it checks the basket:** the model reads what was wanted beside what was added, and swaps anything
     wrong for a better option from the same search (shown in green, with the reason). Anything it can't fix gets a ⚠.
     Tried live: it swapped plain paprika for smoked and salted butter for unsalted.
6. **Go to basket:** everything's there.

## Known limits

- **Picks:** it takes the best search match (never a sponsored one) and the smallest pack that covers the amount.
  It isn't always the brand you'd choose.
- **Fragile:** a Sainsbury's site change can break the extension.
- **The check** costs one small model call per basket and needs Roast Timer running (localhost:8100). If it can't
  reach it, the basket is left as picked and the panel says so.
- **Your extras:** if the chat picks an odd amount, change it in **Edit meal** under the dish (added ingredients).

## Rehearsals (1 November 2026)

1. **First rehearsal:** everything ran (15 items in 59 s), but six picks were wrong: crisps for Lea & Perrins,
   spring onions, spinach for salad leaves, three packs of celery, a four-pack of tomatoes, and garlic skipped.
   Fixed in 0.5.0.
2. **Second rehearsal (0.5.0):** 15 items in 61 s, every pick right except four small tins of tomatoes instead of two
   400 g ones, which 0.5.1 fixes (tested on the real labels, not yet live). Basket: 18 items, £27.90. Before this run
   the guest chat allowance had run out, hence the raised limit above.
3. **Basket check, tried on the first rehearsal's mistakes (0.6.0, before going live):** the model flagged all four
   wrong picks (Worcester sauce crisps, spring onions, spinach, chocolate milk), chose the right swap for each from
   the search, and left the three right ones alone. The swaps in the browser are not yet tried live.
4. **Third rehearsal (0.6.0, live):** 15 items in 60 s, then the check ran and found nothing wrong. Basket: 17
   items, £28.60. Every pick was sensible (spaghetti for dried pasta, Lea & Perrins, mixed leaf salad, brown onions
   1 kg, two 400 g tins). The chat didn't swap the pasta for spaghetti itself; the search happened to pick spaghetti.
   Swapping in the browser is still untried live, because nothing needed swapping. Both fixed since (see 6).
5. **Swap test (0.6.0, live):** a hand-made two-item link asked for smoked paprika and unsalted butter but searched
   only "paprika" and "butter", so the extension added plain paprika and salted butter. The check caught both and
   the extension swapped them (19 s in all). The basket then held only the smoked paprika and unsalted butter, the
   wrong ones taken out. These two are still in the basket (£31.60 total): empty it before the demo.
6. **Fixes after the third rehearsal:** the list says "1 Garlic bulb" and "1 Garlic baguette", and the chat now puts
   spaghetti on the list in place of dried pasta (checked with the real model, not yet in a browser rehearsal).

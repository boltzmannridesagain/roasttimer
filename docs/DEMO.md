# Private demo: from a chat to a Sainsbury's basket

For a close, private demo only (it uses Sainsbury's logo and an unofficial browser extension).

## Before the demo

1. **Empty the Sainsbury's basket.** The extension skips anything already in it.
2. **Log in at sainsburys.co.uk** in Chrome.
3. **Load the extension:**
   - `chrome://extensions` → **Load unpacked** → `\\wsl$\Ubuntu\home\chris\wentworth\roasttimer\extension\sainsburys`.
   - The card should say **0.4.0**, and the panel on Sainsbury's shows the version in its title. If it's older,
     remove it and load it again.
4. **Start Roast Timer:** `docker compose up -d`, then http://localhost:8100. Use a fresh guest window, or delete old
   meals first.
5. **Do one full rehearsal,** then empty the basket again.

## The script

1. **Home page:** type *"I want to do a spaghetti bolognese for four people on Tuesday at 8pm. I like to put dark
   chocolate and Lea & Perrins Worcestershire sauce in mine, and a splash of red wine."* and press **Plan it**.
2. **Chat:** it sets Tuesday 20:00 for 4 and adds the spaghetti bolognese meal (bolognese, pasta, garlic bread and a
   salad). Your extras appear as ✓ notes: dark chocolate, Lea & Perrins, red wine. Then the plan: start about 18:45.
3. **Plan:** the big moments and what happens when. **Timeline:** the chart.
4. **Shopping:**
   - Your extras are tagged **your extra**.
   - Cupboard staples (olive oil) sit under **You probably have these**, left out of the basket.
5. **Build my basket** (the Sainsbury's button):
   - Sainsbury's opens on its list search, with a tab per item, and the Roast Timer panel works through them.
   - It takes about 6 seconds an item, so roughly a minute for 12; speed this up in a recording.
   - It buys enough packs (two 400 g tins of tomatoes for 800 g).
6. **Go to basket:** everything's there.

## Known limits

- **Picks:** it takes the best search match (never a sponsored one) and the smallest pack that covers the amount.
  It isn't always the brand you'd choose.
- **Fragile:** a Sainsbury's site change can break the extension.
- **Your extras:** if the chat picks an odd amount, change it in **Edit meal** under the dish (added ingredients).

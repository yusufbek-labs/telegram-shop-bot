# Shop window (Telegram Mini App)

A static page that shows the bot's catalog as a photo grid: category tabs, search, a "+" on each photo
that turns into a counter, a product sheet (pull it down to close), a cart and Telegram's own main button
("Cart · total", then "Place order"). The page keeps its own colours in every Telegram theme and only
follows light or dark; it speaks the user's language and gives a light vibration on taps. Headings use
Cormorant Garamond from Google Fonts, with the system serif as a fallback.

Colours live at the top of `style.css` (`--paper`, `--ink`, `--btn` and the rest, once for light and once
for dark). To dress the window in a client's brand, change those values.

How an order flows:

1. The bot puts a "🛍 Browse and order" button under the message box (`/start`). It is a keyboard button
   on purpose: only windows opened that way may send data back to the bot.
2. The customer fills the cart in the window and taps "Place order". The window sends only product ids
   and quantities (`Telegram.WebApp.sendData`) and closes.
3. The bot checks that data strictly, prices every line from its own database, replaces the customer's
   cart with it and asks for name, phone and address in the chat, as usual.

Nothing in the window can change a price: an edited copy of the page still pays database prices.

## Files

| File | What it is |
|---|---|
| `index.html`, `style.css`, `app.js` | The page. No build step, no dependencies besides Telegram's `telegram-web-app.js` |
| `catalogs/<shop>.json` | The catalog for one bot, written by `python -m scripts.export_webapp` |
| `img/<shop>/` | Product photos that the admin uploaded to the bot (Telegram file ids cannot be shown on the web) |

## Set up

1. In the bot's `.env`, set `WEBAPP_URL` to the page address with the catalog name:
   `WEBAPP_URL=https://<user>.github.io/<repo>/?shop=myshop`
2. Export the catalog: `python -m scripts.export_webapp` (with `ENV_FILE=...` for a second bot).
3. Publish the `webapp` folder (below) and restart the bot.

After changing products or prices in the bot, run the export again and republish. Until then the window
shows the old catalog, but orders are still priced from the database and hidden products are left out.

## Publish on GitHub Pages (free)

The page lives on a `gh-pages` branch that holds only the contents of this folder:

```bash
git worktree add ../shop-pages gh-pages          # first time: git worktree add --orphan -b gh-pages ../shop-pages
cp -r webapp/* ../shop-pages/ && touch ../shop-pages/.nojekyll
cd ../shop-pages && git add -A && git commit -m "Update the shop window" && git push origin gh-pages
```

Turn Pages on once: repository Settings → Pages → Deploy from a branch → `gh-pages`, `/ (root)`.
The page appears at `https://<user>.github.io/<repo>/` within a minute or two.

When `app.js` or `style.css` change, bump the `?v=` number in `index.html` so Telegram does not keep an old copy.

## One cart with the chat (optional)

By default the window keeps its cart on the phone and hands it to the bot at checkout. With the cart API
(`app/api.py`) the window and the chat share one cart: the window reads the bot's cart when it opens or
comes back to the screen and saves every change a moment after the last tap. Each request carries
Telegram's signed launch data, which the bot checks with its token, so nobody can read or change another
person's cart. Prices still come only from the database.

The API needs a public https address. Without a server, a free Cloudflare quick tunnel will do:

```bash
python -m scripts.run_with_tunnel --env .env --port 8081 --cloudflared path/to/cloudflared.exe
```

It starts the tunnel, waits for its address and starts the bot with `API_PORT` and `API_PUBLIC_URL`
set. The address changes on every start; windows opened from an older button fall back to their own
cart until the customer sends /start. On a server with a domain, put a reverse proxy in front of
`API_PORT` and set `API_PUBLIC_URL` yourself.

## Try it in a browser

```bash
python -m http.server 8765 --directory webapp
```

Open `http://localhost:8765/?shop=myshop&lang=ru`. Outside Telegram the page draws its own button in place
of Telegram's main button and shows the data it would send instead of sending it.

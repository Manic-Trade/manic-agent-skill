# Manic API

Trade High/Low and Flash Options on [Manic](https://app.staging.manic.trade) from your own scripts or bots, over HTTPS with an API key.

- **High/Low** — will the price be higher or lower when the time is up?
- **Flash Options** — a leveraged bet on the price's move, with a liquidation price and a capped payout.

Orders are paid with the USDC in your Manic Account, and the server signs and sends the Solana transactions. Your script needs no wallet and no private key.

> Orders sent to this API are real-money orders.

## Contents

- [Quick start](#quick-start)
- [Authentication](#authentication)
- [Conventions](#conventions)
- [Limits](#limits)
- [When a result isn't clear](#when-a-result-isnt-clear)
- [Account and prices](#account-and-prices)
- [High/Low](#highlow)
- [Flash Options](#flash-options)
- [Errors](#errors)
- [Example in Python](#example-in-python)

## Quick start

1. Request access and, once approved, generate an API key at [app.staging.manic.trade/api](https://app.staging.manic.trade/api).
2. Make sure your Manic Account holds USDC.
3. Try the key:

```bash
export MANIC_API_KEY="sk-..."
export MANIC_API="https://bo-server-api-stg.manic.trade"

curl -s "$MANIC_API/agent/account" -H "Authorization: Bearer $MANIC_API_KEY"
```

**Trade High/Low:** open a 1-minute call on BTC for 10 USDC, then close it early with the `position_id` you got back.

```bash
curl -s -X POST "$MANIC_API/agent/open-position" \
  -H "Authorization: Bearer $MANIC_API_KEY" -H "Content-Type: application/json" \
  -d '{"asset": "btc", "side": "call", "amount": 10000000, "mode": {"type": "Single", "duration": 60}}'

curl -s -X POST "$MANIC_API/agent/close-position" \
  -H "Authorization: Bearer $MANIC_API_KEY" -H "Content-Type: application/json" \
  -d '{"position_id": "<position_id>", "asset": "btc"}'
```

**Trade Flash Options:** get a quote, open the order, then sell it with the `order_id` you got back.

```bash
curl -s "$MANIC_API/agent/leverage/quote?symbol=BTC&side=call&duration=60&amount=10000000" \
  -H "Authorization: Bearer $MANIC_API_KEY"

curl -s -X POST "$MANIC_API/agent/leverage/open" \
  -H "Authorization: Bearer $MANIC_API_KEY" -H "Content-Type: application/json" \
  -d '{"symbol": "BTC", "side": "call", "duration_sec": 60, "amount": "10000000", "client_order_id": "my-order-1"}'

curl -s -X POST "$MANIC_API/agent/leverage/sell" \
  -H "Authorization: Bearer $MANIC_API_KEY" -H "Content-Type: application/json" \
  -d '{"order_id": "<order_id>", "protect_amount": "0"}'
```

## Authentication

Base URL:

```
https://bo-server-api-stg.manic.trade
```

Send your API key with every request:

```
Authorization: Bearer sk-...
```

- An account can have up to 3 keys. They all trade with the same Manic Account and share its limits.
- A deleted key stops working at once, and so does the old secret of a regenerated one: requests get `401`.
- Keep your keys secret. Anyone who has one can trade with your balance.
- Set a `User-Agent` of your own, such as `my-bot/1.0`. The default one of some HTTP libraries, Python's `urllib` among them, is blocked before it reaches the API: a `403` with the text `error code: 1010`.

## Conventions

**Requests** with a body are JSON, with `Content-Type: application/json`. Allow at least 60 seconds for orders: they are answered once their transaction is confirmed.

**Amounts** are in USDC base units, with 6 decimals: `10000000` is 10 USDC. High/Low uses integers, Flash Options decimal strings (`"10000000"`).

**Prices** come in three forms:

| Where | Form | Example |
| --- | --- | --- |
| `/agent/asset/*`, position history | The price itself | `70506.00` |
| Answer of `/agent/open-position` | Integer; multiply by 10^`price_exponent` | `7050600000000`, `-8` → 70506.00 |
| Flash Options | Integer with 8 decimals | `8388400000000` → 83884.00 |

**Multiples** (`*_bps`) are in basis points: `10000` is 1x the stake.

**Times** are Unix seconds, or milliseconds where the name ends in `_ms`.

**Sides** are `call` (the price goes up) and `put` (the price goes down).

New fields can be added to an answer at any time; ignore the ones you don't know.

## Limits

### Volume

Each account can open a limited total through the API: **5,000 USDC** unless Manic has set another limit for it.

- It adds up the stakes of the orders opened through the API, not multiplied by leverage.
- High/Low and Flash Options count together, whichever key opened them.
- It is an all-time total. It doesn't start again after a day or a month, or with a new key.
- Closing, selling, quotes, prices and lists don't count, and keep working once the limit is reached.
- Orders you make on the Manic website don't count.
- An order that would pass the limit is refused whole with [`agent_volume_limit_reached`](#errors). A smaller one can still fit.
- The stake of an order that didn't open is given back. While it isn't known whether an order opened, its stake counts; this can take some minutes.

[app.staging.manic.trade/api](https://app.staging.manic.trade/api) shows how much you have used.

### Rate

Opening orders is limited to **30 per 5 seconds** and **300 per minute** for each account, both modes and all keys together. Refused orders count too. High/Low closes have the same limits, counted separately. Over the limit, requests get `429`: wait a few seconds.

## When a result isn't clear

If an open times out, loses its connection or gets a `5xx`, the order **may have opened all the same**. Don't just send it again. The one exception is [`delegate_signing_unavailable`](#any-order): nothing was sent.

- **Flash Options:** send the same request again with the same `client_order_id`. If the order exists you get it back, and a second one is never opened. If the answer is `open_failed`, it never opened: use a new id for the next order.
- **High/Low:** wait a few seconds, then look for the position in [`/agent/position-history`](#get-agentposition-history) before you open another.

A close or a sale can be sent again safely: a position or an order ends only once. Check the list to see how it ended.

---

## Account and prices

### GET /agent/account

The USDC balance of your Manic Account, and how the orders opened through the API did, High/Low and Flash Options together.

```json
{
  "api_key_name": "Key 1",
  "api_key_prefix": "sk-7bd971****",
  "balance": "89.5",
  "is_active": true,
  "created_at": "2026-12-20T10:00:00+00:00",
  "trading_stats": {
    "total_trades": 42,
    "wins": 25,
    "losses": 17,
    "win_rate": 0.595,
    "net_pnl": 15.5,
    "pnl_change_percent": 3.69,
    "total_volume": 420.0
  }
}
```

| Field | Description |
| --- | --- |
| `balance` | USDC, as a decimal string (not base units) |
| `created_at` | When the key was made |
| `win_rate` | 0 to 1 |
| `net_pnl`, `total_volume` | USDC |
| `pnl_change_percent` | `net_pnl` in percent of `total_volume`, or null |

### GET /agent/asset/prices

The latest price of every High/Low market, as an array of:

```json
{
  "asset": "btc",
  "symbol": "btc",
  "label": "BTC/USD",
  "price": "87654.32",
  "publish_time": 1798099999,
  "is_active": true,
  "can_trade": true,
  "pip_size": 2,
  "trading_schedule": {
    "timezone": "UTC",
    "current_status": "open",
    "regular_hours": "24/7 trading",
    "next_close_time": null,
    "next_open_time": null,
    "is_holiday": false
  },
  "price_source": "binance",
  "trading_period": "24x7"
}
```

| Field | Description |
| --- | --- |
| `asset` | The name to open positions with |
| `is_active` | The price is live |
| `can_trade` | The price is live and the market is in its trading hours |
| `trading_schedule` | The market's hours. US stocks have trading sessions, crypto trades around the clock |

The list can include markets that no longer take orders. Opening a position on one is refused with `403`.

### GET /agent/asset/price/{asset}

One market, in the same form. `{asset}` can be upper or lower case.

---

## High/Low

A `call` wins if the price ends above the entry price, a `put` if it ends below.

### POST /agent/open-position

```json
{
  "asset": "btc",
  "side": "call",
  "amount": 10000000,
  "mode": { "type": "Single", "duration": 60 }
}
```

| Field | Type | Description |
| --- | --- | --- |
| `asset` | string | In lower case, from [`/agent/asset/prices`](#get-agentassetprices) |
| `side` | string | `call` or `put` |
| `amount` | integer | Stake in base units. Below the smallest stake it is refused with `AMOUNT_BELOW_MINIMUM`, above the largest with `400`; the `message` gives the bound |
| `mode.type` | string | Always `Single` |
| `mode.duration` | integer | Seconds: `60`, `120`, `180`, `240` or `300` |

**Answer**, once the position is open:

```json
{
  "tx_hash": "5abcdef...",
  "position_id": "ApcTw29wn4UVPm5tpVZUi1Hqj8N59zAe2yvG368ydBo4",
  "asset": "btc",
  "side": "call",
  "position_mode": "single",
  "price": 7050600000000,
  "price_exponent": -8,
  "amount": 10000000
}
```

`price` is the entry price. The position settles by itself when its time is up, and a win is paid to your Manic Account.

### POST /agent/close-position

Closes a position before its time is up, at the current price. It works for any position opened with the USDC of your Manic Account, through the API or on the website. One opened with Bonus Credits or a Trial Fund can only be closed on the website.

```json
{
  "position_id": "ApcTw29wn4UVPm5tpVZUi1Hqj8N59zAe2yvG368ydBo4",
  "asset": "btc"
}
```

`asset` must be the one the position was opened with. Another asset, or a position not opened with USDC, gets `400`, and `message` says which.

**Answer**, once the position is closed:

```json
{
  "tx_hash": "5abcdef...",
  "position_id": "ApcTw29wn4UVPm5tpVZUi1Hqj8N59zAe2yvG368ydBo4",
  "asset": "btc"
}
```

A market can ask for a few seconds between opening and closing: too early gets `409` `POSITION_TOO_EARLY`, and `message` says how long to wait. A position that has already ended, or is in its last seconds, gets `409` `POSITION_ENDED`: see the history for how it ended and what it paid. If your Manic Account has no such position, the answer is `404` `POSITION_NOT_FOUND`.

### GET /agent/position-history

The positions opened through the API with any of your keys, open ones included, latest `end_time` first. Positions opened on the website aren't listed. A new position can take a few seconds to appear.

| Query | Description |
| --- | --- |
| `page` | From 1 |
| `limit` | Positions per page, up to 100 |

```json
{
  "page": 1,
  "total": 1,
  "nodes": [
    {
      "position_id": "ApcTw29wn4UVPm5tpVZUi1Hqj8N59zAe2yvG368ydBo4",
      "asset": "btc",
      "mode": "single",
      "side": "call",
      "amount": 10000000,
      "ui_amount": 10.0,
      "boundary_price": 70506.0,
      "final_price": 70512.4,
      "payout": 18500000,
      "status": "settled",
      "result": "Won",
      "close_type": "auto",
      "start_time": 1798100000,
      "end_time": 1798100060,
      "open_sig": "5abcdef...",
      "result_sig": "3fedcba...",
      "is_bonus_credit": false,
      "is_trial_fund": false
    }
  ]
}
```

| Field | Description |
| --- | --- |
| `amount`, `ui_amount` | Stake, in base units and in USDC |
| `boundary_price` | Entry price |
| `final_price` | Price it ended at. Absent while the position is open |
| `payout` | What it paid, in base units. `0` while it is open, and for a loss |
| `status` | `pending` while open, then `settled` (time was up), `closed` (closed early) or `refund` (stake returned) |
| `result` | `Won`, `Lose`, `Draw`, `Refund` or `Closed`. Absent while open |
| `close_type` | `auto`, or `manual` when closed early. Absent while open |
| `open_sig`, `result_sig` | The Solana transactions that opened and ended it |

A lost position can also carry `lossback`: the Bonus Credits you got back for it, which are for use on the website.

### GET /agent/position-history-cursor

The same positions, paged by the time they were opened.

| Query | Description |
| --- | --- |
| `limit` | Positions per page, 1 to 100 |
| `before_time` | Optional. Positions opened before this time, latest first |
| `after_time` | Optional. Positions opened after this time, earliest first |

```json
{
  "nodes": [],
  "cursor": { "oldest_time": 1798100000, "newest_time": 1798100000 },
  "has_more": false
}
```

For older positions, pass `oldest_time` as `before_time` while `has_more` is true. Positions opened in the same second always come on the same page, so a page can hold a few more than `limit`. The `payout` of a position closed early is its value before the closing fee here; `/agent/position-history` gives what was paid.

---

## Flash Options

A Flash Options order multiplies the price's move by its leverage.

- Payout = stake × (1 + leverage × the price's move in the order's direction), between 0 and the cap (`cap_bps`).
- An order that runs to its end in profit pays at least the floor (`floor_bps`).
- The cap and the floor differ by leverage and can change: take them from the [quote](#get-agentleveragequote).
- If the price touches `liq_price` before the end, the order is liquidated and the whole stake is lost.
- You can sell an order before its end. The sale is priced from the current price and the time left.
- A fee is taken from the profit (`winner_fee`), and another from an early sale (`fee_amount`).

Example: 10 USDC on a `call` at 1000x. If the price ends 0.1% higher, the order pays 10 × (1 + 1000 × 0.001) = 20 USDC before the fee.

**Payout queue.** If the pool can't pay a win in full at once, you get part of it and the rest waits in a queue. It is paid to your Manic Account by itself when its turn comes.

`symbol` is `BTC`, in upper case. Durations are `60`, `120`, `180`, `240` and `300` seconds.

### GET /agent/leverage/quote

The terms an order would get now. They are only indicative: an open locks its own terms, at its own price.

| Query | Description |
| --- | --- |
| `symbol` | `BTC` |
| `side` | `call` or `put` |
| `duration` | Seconds |
| `amount` | Stake in base units |
| `leverage` | Optional. The default is `default_leverage` in the answer |

```json
{
  "symbol": "BTC",
  "duration_sec": 60,
  "theta_e7": 3000,
  "vol_bin": 4,
  "sigma_t_bps": 2.9,
  "floor_bps": 15000,
  "cap_bps": 40000,
  "cap_lowered": false,
  "spot_price": 8388400000000,
  "liq_price": 8385883480000,
  "cap_price": 8413565200000,
  "min_stake": "10000000",
  "max_stake": "100000000",
  "queue_active": false,
  "params_version": 12,
  "leverage": 1000,
  "default_leverage": 1000,
  "leverages": [
    { "leverage": 1000, "real_enabled": true, "bc_enabled": true, "cap_max_bps": 40000, "sell_rule": null },
    { "leverage": 500, "real_enabled": true, "bc_enabled": true, "cap_max_bps": 25000, "sell_rule": null },
    { "leverage": 100, "real_enabled": true, "bc_enabled": true, "cap_max_bps": 20000, "sell_rule": null }
  ]
}
```

| Field | Description |
| --- | --- |
| `spot_price` | Current price |
| `liq_price` | Price that liquidates the order |
| `cap_price` | Price at which the payout reaches the cap |
| `floor_bps` | Smallest payout of an order that runs to its end in profit |
| `cap_bps` | Largest payout |
| `cap_lowered` | The cap is lower than usual because of the pool's size |
| `min_stake`, `max_stake` | Range of `amount` |
| `queue_active` | Payouts are waiting in the queue: a win may be paid later |
| `leverages` | The leverages on offer. Those with `real_enabled: true` take orders |

The other fields describe how the terms were worked out and what the website shows; you don't need them to trade.

### POST /agent/leverage/open

```json
{
  "symbol": "BTC",
  "side": "call",
  "duration_sec": 60,
  "amount": "10000000",
  "leverage": 1000,
  "client_order_id": "5f0c1a52-6a0e-4a4c-9c1c-0d6f5a1f2b3c"
}
```

| Field | Type | Description |
| --- | --- | --- |
| `symbol` | string | `BTC` |
| `side` | string | `call` or `put` |
| `duration_sec` | integer | Seconds |
| `amount` | string | Stake in base units, before leverage |
| `client_order_id` | string | Your own id for the order, 1 to 64 characters. Use a new one for every order, and the same one to [send an order again](#when-a-result-isnt-clear) |
| `leverage` | integer | Optional. One of the quote's `leverages`; the default is its `default_leverage` |

**Answer:**

```json
{
  "order_id": "7Qh3uYkq5rB1cV8nX2mZ4tL6wP9sD3fG5hJ7kM1nB2vC",
  "entry_price": 8388400000000,
  "entry_tick_at_ms": 1798100000123,
  "start_time": 1798100000,
  "end_time": 1798100060,
  "theta_e7": 3000,
  "vol_bin": 4,
  "sigma_t_bps": 2.9,
  "floor_bps": 15000,
  "cap_bps": 40000,
  "cap_lowered": false,
  "liq_price": 8385883480000,
  "cap_price": 8413565200000,
  "leverage": 1000,
  "open_sig": "5abcdef..."
}
```

The prices and multiples are the order's own from here on. `open_sig` is the Solana transaction that opened it; it can be null for an order you get back by its `client_order_id` before that transaction landed.

### POST /agent/leverage/sell

Sells an order before its end. It works for any USDC order of your Manic Account, opened through the API or on the website. The last seconds of an order can't be sold (`settling_soon`).

```json
{
  "order_id": "7Qh3uYkq5rB1cV8nX2mZ4tL6wP9sD3fG5hJ7kM1nB2vC",
  "protect_amount": "0"
}
```

| Field | Type | Description |
| --- | --- | --- |
| `order_id` | string | From the open's answer or the list |
| `protect_amount` | string | In base units. If the sale's `sell_amount` would be less, it is refused with `price_moved` and the order stays open. `"0"` sells at any price |

**Answer:**

```json
{
  "order_id": "7Qh3uYkq5rB1cV8nX2mZ4tL6wP9sD3fG5hJ7kM1nB2vC",
  "fill_price": 8390916520000,
  "fill_tick_at_ms": 1798100030000,
  "remaining_sec": 30.0,
  "valuation": "12500000",
  "sell_amount": "12250000",
  "fee_amount": "250000",
  "winner_fee": "45000",
  "paid_now": "12205000",
  "owed_amount": "0",
  "queued_amount": "0",
  "queue_no": null,
  "queue_position": null,
  "sig": "4abcdef..."
}
```

| Field | Description |
| --- | --- |
| `fill_price` | Price it was sold at |
| `valuation` | The order's value at that price |
| `fee_amount` | Early-sale fee |
| `sell_amount` | `valuation` less `fee_amount` |
| `winner_fee` | Fee on the profit |
| `paid_now` | What your Manic Account received |
| `owed_amount` | What waits in the payout queue. `"0"` when the sale was paid in full |
| `queued_amount` | What you will receive for `owed_amount`, after the fee |
| `queue_no`, `queue_position` | Its number in the queue, and its place: 1 is paid next. Null when nothing is owed |
| `sig` | The Solana transaction |

### GET /agent/leverage/orders

The orders opened through the API with any of your keys, newest first. Orders opened on the website aren't listed.

| Query | Description |
| --- | --- |
| `status` | `open`, `history` (ended) or `queued` (part of the payout still owed) |
| `limit` | Orders per page, 1 to 100 |
| `cursor` | Optional. `next_cursor` of the page before |

```json
{
  "nodes": [
    {
      "order_id": "7Qh3uYkq5rB1cV8nX2mZ4tL6wP9sD3fG5hJ7kM1nB2vC",
      "symbol": "BTC",
      "side": "call",
      "duration_sec": 60,
      "amount": "10000000",
      "leverage": 1000,
      "entry_price": 8388400000000,
      "liq_price": 8385883480000,
      "cap_price": 8413565200000,
      "floor_bps": 15000,
      "cap_bps": 40000,
      "start_time": 1798100000,
      "end_time": 1798100060,
      "status": "sold",
      "settle_price": null,
      "fill_price": 8390916520000,
      "liquidated_price": null,
      "payout": "12250000",
      "pnl_pct": 0.225,
      "winner_fee": "45000",
      "sell_fee": "250000",
      "payout_status": "paid",
      "paid_amount": "12205000",
      "owed_amount": "0",
      "repaid_amount": null,
      "queue_no": null,
      "queue_position": null,
      "owed_ahead": null,
      "queued_amount": null,
      "liquidated_at_sec": null,
      "expiry_price_after_liq": null,
      "settled_at": 1798100030,
      "is_bonus_credit": false,
      "is_tournament": false,
      "is_trial_fund": false,
      "close_sig": "4abcdef...",
      "theta_e7": 3000,
      "winner_fee_bps": 200
    }
  ],
  "next_cursor": "1798100000456_7Qh3uYkq5rB1cV8nX2mZ4tL6wP9sD3fG5hJ7kM1nB2vC",
  "has_more": false
}
```

For the next page, pass `next_cursor` as `cursor` while `has_more` is true.

| Field | Description |
| --- | --- |
| `status` | `opening`, `running` or `selling`, then `expired` (time was up), `sold` or `liquidated` |
| `settle_price`, `fill_price`, `liquidated_price` | The price it ended at: when its time was up, of its sale, or of its liquidation. The other two are null |
| `payout` | What it pays before `winner_fee`. For a sale, after `sell_fee` |
| `pnl_pct` | `payout` against the stake: `0.225` is a profit of 22.5%, `-1` the whole stake lost |
| `payout_status` | `none` (still open, liquidated, or its end isn't on chain yet), `paid`, `queued` (part still owed) or `repaid` (paid in full from the queue) |
| `paid_amount` | What your Manic Account received when it ended, after the fees. Null while `payout_status` is `none` |
| `owed_amount`, `repaid_amount` | Owed when it ended, and paid from the queue since |
| `queue_position`, `owed_ahead`, `queued_amount` | While queued: its place, what is owed before it, and what you will still receive |
| `settled_at` | When it ended |
| `close_sig` | The Solana transaction that ended it |

---

## Errors

Errors come with an HTTP status and a JSON body. `code` is a name for the errors a program may want to tell apart, and the HTTP status for the rest.

```json
{ "code": 401, "message": "Invalid API Key" }
```

```json
{
  "code": "agent_volume_limit_reached",
  "message": "This 10 USDC order would pass the account's API volume limit: 4995 of 5000 USDC used."
}
```

Go by the status and the `code`; the text of a `message` can change.

### Any request

| Status | `code` | Meaning | What to do |
| --- | --- | --- | --- |
| 400 | `400` | The body or the query can't be read, or a field is missing or out of range | Fix the request |
| 401 | `401` | The key is missing, wrong, deleted or regenerated, or your API access was removed | Check your keys at [app.staging.manic.trade/api](https://app.staging.manic.trade/api) |
| 403 | — | The text `error code: 1010`: your `User-Agent` is blocked | [Set your own](#authentication) |
| 500, 503 | `500`, `503` | Server error | For an order, see [When a result isn't clear](#when-a-result-isnt-clear). Otherwise try again |

### Any order

| Status | `code` | Meaning | What to do |
| --- | --- | --- | --- |
| 403 | `agent_api_not_approved` | The account isn't approved for the API | Request access at [app.staging.manic.trade/api](https://app.staging.manic.trade/api) |
| 403 | `agent_volume_limit_reached` | The order would pass your [volume limit](#volume) | Try a smaller stake, or ask Manic for a higher limit |
| 429 | `429` | Too many orders or closes | Wait a few seconds |
| 503 | `delegate_signing_unavailable` | The server couldn't sign for your Manic Account. Nothing was sent | Try again in a few seconds, a Flash Options open with a new `client_order_id`. If it keeps failing, log in again at [app.staging.manic.trade](https://app.staging.manic.trade) |

### High/Low

| Status | `code` | Meaning |
| --- | --- | --- |
| 400 | `400` | Not enough USDC, the stake is above the largest, the asset is unknown, the market is paused, or the price isn't fresh. For a close, `asset` isn't the position's, or the position wasn't opened with USDC. See `message` |
| 400 | `AMOUNT_BELOW_MINIMUM` | The stake is below the smallest |
| 403 | `403` | The market is closed or about to close, or doesn't take orders. See `message` |
| 404 | `404` | From `/agent/asset/price/{asset}`: the asset is known but has no market now. An unknown asset gets `400` |
| 404 | `POSITION_NOT_FOUND` | Your Manic Account has no position with this `position_id` |
| 409 | `POSITION_TOO_EARLY` | The position opened too recently to close. Wait as long as `message` says, then try again |
| 409 | `POSITION_ENDED` | The position has already ended, or is about to, so it can't be closed. Look it up in the history |

### Flash Options

| Status | `code` | Meaning | What to do |
| --- | --- | --- | --- |
| 400 | `invalid_request` | The symbol, duration, stake or another field isn't accepted. See `message` | Compare with the quote |
| 403 | `leverage_tier_disabled` | This leverage isn't on offer | Take one of the quote's `leverages` |
| 403 | `leverage_disabled` | Flash Options is off | Try later |
| 403 | `open_blocked` | Your Manic Account can't open new orders | Contact Manic |
| 403 | `delegate_policy_outdated` | The server isn't allowed to sign Flash Options orders for your Manic Account yet | Log in again at [app.staging.manic.trade](https://app.staging.manic.trade) |
| 409 | `insufficient_balance` | Not enough USDC | Deposit, or lower the stake |
| 409 | `payout_pool_full` | The payout pool can't take this order now | Lower the stake, or try later |
| 409 | `open_failed` | The order with this `client_order_id` never opened | Open again with a new id |
| 409 | `price_moved` | The sale would bring less than `protect_amount` | Lower it, or keep the order |
| 409 | `settling_soon` | The order is too close to its end to be sold | Let it settle |
| 409 | `order_not_open` | The order has ended, or isn't yours | Look it up in the list |
| 503 | `market_data_not_ready` | There is no fresh price, or the server didn't answer in time | Try again in a few seconds; for an open, with the same `client_order_id` |

---

## Example in Python

Opens and ends one order in each mode. Python 3.9 or later, no packages needed. **It trades 10 USDC twice, with real money.**

```python
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

BASE_URL = "https://bo-server-api-stg.manic.trade"
API_KEY = os.environ["MANIC_API_KEY"]


class Refused(Exception):
    """The server said no: nothing was opened, closed or sold."""


class Unclear(Exception):
    """No clear answer: the order may have gone through."""


def call(method, path, query=None, body=None):
    url = BASE_URL + path
    if query:
        url += "?" + urllib.parse.urlencode(query)
    request = urllib.request.Request(
        url,
        method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={
            "Authorization": f"Bearer {API_KEY}",
            "Content-Type": "application/json",
            "User-Agent": "my-bot/1.0",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=90) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        text = f"{error.code} {error.read().decode()}"
        raise (Unclear if error.code >= 500 else Refused)(text) from None
    except OSError as error:  # timeouts and lost connections
        raise Unclear(str(error)) from None


def open_flash(order, tries=3):
    """The same client_order_id every time, so it can't open twice."""
    order = {**order, "client_order_id": str(uuid.uuid4())}
    for left in reversed(range(tries)):
        try:
            return call("POST", "/agent/leverage/open", body=order)
        except Unclear:
            if not left:
                raise
            time.sleep(3)


print("Balance:", call("GET", "/agent/account")["balance"], "USDC")

# High/Low
position = call("POST", "/agent/open-position", body={
    "asset": "btc",
    "side": "call",
    "amount": 10_000_000,
    "mode": {"type": "Single", "duration": 60},
})
entry = position["price"] * 10 ** position["price_exponent"]
print("High/Low open:", position["position_id"], "at", entry)

time.sleep(10)
call("POST", "/agent/close-position", body={
    "position_id": position["position_id"],
    "asset": position["asset"],
})
print("High/Low closed")

# Flash Options
terms = {"symbol": "BTC", "side": "call", "amount": "10000000"}
quote = call("GET", "/agent/leverage/quote", query={**terms, "duration": 60})
print(f"Flash {quote['leverage']}x: price {quote['spot_price'] / 1e8}, "
      f"liquidated at {quote['liq_price'] / 1e8}")

order = open_flash({**terms, "duration_sec": 60, "leverage": quote["leverage"]})
print("Flash open:", order["order_id"], "at", order["entry_price"] / 1e8)

time.sleep(5)
try:
    sale = call("POST", "/agent/leverage/sell", body={
        "order_id": order["order_id"],
        "protect_amount": "0",
    })
    print("Flash sold for", int(sale["paid_now"]) / 1e6, "USDC")
except Refused as error:  # it may have been liquidated by then
    print("Flash not sold:", error)
```

---
name: manic-agent-skill
description: Trade High/Low and Flash Options on the Manic platform (Solana) with an API key. Use this skill when a user wants to check crypto or US stock prices, open or close High/Low positions, quote, open or sell leveraged Flash Options orders, or view the balance, stats and history of their Manic API trading.
metadata:
  author: Manic-Trade
  version: "2.0.0"
  platform: manic.trade
  chain: solana
---

# Manic Agent Skill

Trade on [Manic](https://app.staging.manic.trade/), deployed on Solana. Orders are signed and sent by the server — no client-side wallet signing required.

There are two trading modes, each with its own commands:

| Mode | What it is | Commands |
|------|------------|----------|
| **High/Low** | Will the price be higher or lower when the time is up? | `open-position`, `close-position`, `position-history`, `position-history-cursor` |
| **Flash Options** | A leveraged bet on the price's move, with a liquidation price and a capped payout | `flash-quote`, `flash-open`, `flash-sell`, `flash-orders` |

If the user asks for leverage (100x, 500x, 1000x) or for "Flash", use Flash Options. If they ask for a plain call/put or up/down, use High/Low. If it isn't clear, ask.

## Environment Setup

The API is open to approved accounts only. The user requests access and generates an API key at https://app.staging.manic.trade/api, then sets it:

```
MANIC_API_KEY=sk-<your-api-key>
```

Orders are paid with the USDC in the user's Manic Account. Bonus Credits and Trial Funds can't be used through the API.

## Shared Commands

All commands are executed via:
```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/manic_agent_api.py <command> [options]
```

**Get USDC balance and trading stats** (stats count only the orders opened through the API, both modes together):
```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/manic_agent_api.py get-account
```

**Get market prices:**
```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/manic_agent_api.py get-prices
python3 ${CLAUDE_SKILL_DIR}/scripts/manic_agent_api.py get-price --asset btc
```

## High/Low

`call` wins if the price ends above the entry price, `put` if it ends below.

**Assets:** any asset in `get-prices` whose `can_trade` is `true`, for example `btc`, `eth`, `sol`. US stocks trade only in their market hours: see `trading_schedule`. `get-prices` can also show markets that no longer take orders; opening one is refused.

**Open a position:**
```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/manic_agent_api.py open-position \
  --asset btc --side call --amount 10000000 --duration 60
```

| Parameter | Required | Description |
|-----------|----------|-------------|
| `--asset` | Yes | See above |
| `--side` | Yes | `call` (price goes up) or `put` (price goes down) |
| `--amount` | Yes | Stake in base units (10000000 = 10 USDC) |
| `--duration` | No | Seconds: 60, 120, 180, 240, 300 (default: 60) |

The command checks the price and that the asset can be traded before it sends the order.

**Close a position early:**
```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/manic_agent_api.py close-position \
  --position-id <position_id> --asset btc
```

**List the positions opened through the API**, open and settled:
```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/manic_agent_api.py position-history --page 1 --limit 10
python3 ${CLAUDE_SKILL_DIR}/scripts/manic_agent_api.py position-history-cursor --limit 10
```
The cursor variant also takes `--before-time <unix_ts>` or `--after-time <unix_ts>`.

**Errors:**

| Status | Meaning | What to do |
|--------|---------|------------|
| `400` | A parameter is wrong (an unknown asset, or one that isn't the position's), the balance is too low, the market is paused, or the position to close wasn't opened with USDC | Tell the user the `message` |
| `400` `AMOUNT_BELOW_MINIMUM` | The stake is under the minimum given in `message` (in base units) | Ask the user for a larger stake |
| `403` | The market is closed or about to close, or the asset no longer takes orders | Tell the user the `message`, or pick another from `get-prices` |
| `404` | The asset is known but has no market now | Pick another from `get-prices` |
| `404` `POSITION_NOT_FOUND` | The Manic Account has no position with this id | Check the id in `position-history` |
| `409` `POSITION_TOO_EARLY` | The position opened too recently to close | Wait as long as `message` says, then close it again |
| `409` `POSITION_ENDED` | The position has already ended, or is in its last seconds | Don't retry; look up its result in `position-history` |

## Flash Options

A Flash Options order multiplies the price's move by its leverage:

- Payout = stake × (1 + leverage × price move in the order's direction), between 0 and the cap (`cap_bps`).
- An order that runs to its end in profit pays at least the floor (`floor_bps`).
- The cap and the floor differ by leverage and can change. Always take them from the quote for that leverage: 10000 is 1x the stake, so 25000 is 2.5x.
- If the price touches `liq_price` before the end, the order is liquidated and the whole stake is lost. At high leverage this takes only a very small move.

**Assets:** `btc`. Any other asset is refused with `invalid_request`.

**Get a quote** — liquidation price, cap, smallest and largest stake, and the leverages on offer:
```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/manic_agent_api.py flash-quote \
  --asset btc --side call --amount 10000000 --duration 60 --leverage 500
```

**Open an order:**
```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/manic_agent_api.py flash-open \
  --asset btc --side call --amount 10000000 --duration 60 --leverage 500
```

| Parameter | Required | Description |
|-----------|----------|-------------|
| `--asset` | Yes | `btc` |
| `--side` | Yes | `call` (price goes up) or `put` (price goes down) |
| `--amount` | Yes | Stake in base units, before leverage (10000000 = 10 USDC) |
| `--duration` | No | Seconds: 60, 120, 180, 240, 300 (default: 60) |
| `--leverage` | No | One of the quote's `leverages` with `real_enabled: true`, for example 100, 500, 1000 (default: the quote's `default_leverage`) |
| `--client-order-id` | No | `flash-open` only. An id for the order, up to 64 characters (default: a new one, returned as `_client_order_id`) |

**Sell an order early:**
```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/manic_agent_api.py flash-sell --order-id <order_id>
```

| Parameter | Required | Description |
|-----------|----------|-------------|
| `--order-id` | Yes | `order_id` from `flash-open` or `flash-orders` |
| `--protect-amount` | No | Refuse the sale if it would bring less than this, in base units (default: 0, sell at whatever the price gives) |

The answer's `paid_now` is what the user received. If `owed_amount` isn't `"0"`, the rest waits in the payout queue and is paid later.

**List the orders opened through the API:**
```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/manic_agent_api.py flash-orders --status open
```
`--status` is `open` (default), `history` (ended) or `queued` (payout still owed). Also: `--limit` (default 10, max 100) and `--cursor` (`next_cursor` of the previous page).

**Errors:**

| Code | Status | Meaning | What to do |
|------|--------|---------|------------|
| `invalid_request` | 400 | Asset, duration, stake or another parameter isn't accepted | Tell the user the `message`; check the stake against the quote's `min_stake` and `max_stake` |
| `insufficient_balance` | 409 | Not enough USDC in the Manic Account | Ask the user to deposit or lower the stake |
| `leverage_tier_disabled` | 403 | This leverage isn't on offer | Pick one from the quote's `leverages` |
| `leverage_disabled` | 403 | Flash Options is off right now | Try later |
| `open_blocked` | 403 | The Manic Account can't open new Flash Options orders right now | Don't retry. Tell the user to contact Manic |
| `delegate_policy_outdated` | 403 | Manic needs the user's permission to sign Flash Options orders | Ask the user to log in again at https://app.staging.manic.trade |
| `market_data_not_ready` | 503 | No fresh price | Try again in a few seconds |
| `payout_pool_full` | 409 | The pool can't take this order now | Lower the stake or try later |
| `open_failed` | 409 | The order with this client order id failed and never opened | Open again with a new client order id |
| `price_moved` | 409 | The sale would bring less than `--protect-amount` | Ask the user, then sell with a lower one |
| `settling_soon` | 409 | Too close to the end to sell | Wait for it to settle |
| `order_not_open` | 409 | The order has ended or isn't this account's | Look it up in `flash-orders --status history` |

## Errors in Both Modes

| Code | Status | Meaning | What to do |
|------|--------|---------|------------|
| — | 401 | The API key is missing, wrong, deleted or replaced, or the account's API access was removed | Ask the user to check their key at https://app.staging.manic.trade/api |
| `agent_api_not_approved` | 403 | The account isn't approved for the API | Tell the user to request access at https://app.staging.manic.trade/api. Don't retry |
| `agent_volume_limit_reached` | 403 | The order would pass the account's API volume limit; `message` says how much is used | Don't retry the same stake. Tell the user; a smaller stake may still fit, and Manic can raise the limit |
| `delegate_signing_unavailable` | 503 | Manic couldn't sign for the account. Nothing was sent | Run the command again after a few seconds (`flash-open` without the old `--client-order-id`). If it keeps failing, ask the user to log in again at https://app.staging.manic.trade |
| — | 429 | Too many orders or closes | Wait a few seconds |
| — | 500, 503 | Any other server error | See "If an order's result isn't clear" |

**API volume limit.** Each account can open a limited total through the API, 5,000 USDC by default. It adds up the stakes (not multiplied by leverage) of every order ever opened through the API, High/Low and Flash Options together; it doesn't start again after a day or a month. Closing, selling, quotes and queries don't count and keep working after the limit is reached. Orders made on the Manic website don't count.

**Rate limit.** 30 orders per 5 seconds and 300 per minute for each account, both modes and all keys together.

## Trading Workflow

1. **Check balance** — `get-account`
2. **Open** — High/Low: `open-position`. Flash Options: `flash-quote`, tell the user the liquidation price, then `flash-open`
3. **Monitor** — `position-history` or `flash-orders`
4. **Get out early** (optional) — `close-position` or `flash-sell`

## Key Rules

- **These are real-money orders.** Only open, close or sell what the user asked for, with the stake they gave.
- **Amounts are in base units.** USDC has 6 decimals: 1000000 = 1 USDC, 10000000 = 10 USDC.
- **Prices.** `get-prices` gives the price itself. The `price` of an opened High/Low position is raw: multiply by 10^`price_exponent`. Every price of Flash Options is raw with 8 decimals: divide by 100000000.
- **If an order's result isn't clear** (a timeout, a lost connection, or a 500 or 503 other than `delegate_signing_unavailable`), it may have been opened. Never just send it again:
  - High/Low: wait a few seconds and look for it in `position-history` first.
  - Flash Options: repeat `flash-open` with the same parameters and `--client-order-id` set to the `_client_order_id` it returned. That returns the order if it exists and never opens a second one.
- **Retired options.** `--target-multiplier`, `--mode` (`single`, `batch`) and `--end-time` were removed in 2.0.0 and are refused with an error.

## References

See `references/trading-api.md` for the complete API documentation with request/response examples.

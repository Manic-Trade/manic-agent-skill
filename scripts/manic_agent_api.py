#!/usr/bin/env python3
"""
Manic API - CLI tool for AI agents to trade High/Low and Flash Options on Manic.

Usage:
    python manic_agent_api.py <command> [options]

Environment:
    MANIC_API_KEY   - API key of an approved account (required)
    MANIC_API_URL   - API base URL (optional, default: staging)
"""

import argparse
import json
import os
import sys
import urllib.request
import urllib.error
import urllib.parse
import uuid


DEFAULT_API_URL = "https://bo-server-api-stg.manic.trade"

DURATIONS = [60, 120, 180, 240, 300]

# Options of 1.x that 2.0.0 no longer takes.
RETIRED_OPTIONS = {
    "--target-multiplier": "High/Low no longer has a target multiplier. Leave it out. For leverage, use flash-open --leverage.",
    "--mode": "The single and batch modes are gone. Leave it out: every High/Low position runs for --duration seconds.",
    "--end-time": "Batch mode is gone, and its settlement time with it. Use --duration.",
}


def get_config():
    api_key = os.environ.get("MANIC_API_KEY")

    if not api_key:
        print(json.dumps({"error": "MANIC_API_KEY environment variable is required"}))
        sys.exit(1)

    api_url = os.environ.get("MANIC_API_URL") or DEFAULT_API_URL
    return api_key, api_url.rstrip("/")


def api_request(method, path, data=None, params=None):
    api_key, api_url = get_config()
    url = f"{api_url}{path}"

    if params:
        query_string = urllib.parse.urlencode(params)
        url = f"{url}?{query_string}"

    headers = {
        "Authorization": api_key,
        "Content-Type": "application/json",
        "Accept": "application/json, text/plain, */*",
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        "Accept-Language": "en-US,en;q=0.9",
    }

    body = None
    if data is not None:
        body = json.dumps(data).encode("utf-8")

    timeout = 60 if method == "POST" else 30

    try:
        req = urllib.request.Request(url, data=body, headers=headers, method=method)
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            resp_body = resp.read().decode("utf-8")
            try:
                return json.loads(resp_body)
            except ValueError:
                return {"raw_response": resp_body}

    except urllib.error.HTTPError as e:
        resp_body = e.read().decode("utf-8")
        try:
            result = json.loads(resp_body)
        except ValueError:
            result = {"raw_response": resp_body}
        result["_status_code"] = e.code
        return result
    except urllib.error.URLError as e:
        return {"error": f"Failed to connect to {api_url}: {e.reason}"}
    except TimeoutError:
        return {"error": "Request timed out"}
    except Exception as e:
        return {"error": str(e)}


# ─── Market Data Commands ────────────────────────────────────────────────────

def cmd_get_prices(args):
    """Get real-time prices for all trading pairs."""
    result = api_request("GET", "/agent/asset/prices")
    print(json.dumps(result, indent=2))


def cmd_get_price(args):
    """Get real-time price for a specific trading pair."""
    result = api_request("GET", f"/agent/asset/price/{args.asset.lower()}")
    print(json.dumps(result, indent=2))


# ─── Account Commands ────────────────────────────────────────────────────────

def cmd_get_account(args):
    """Get the Manic Account's USDC balance and the stats of the orders opened through the API."""
    result = api_request("GET", "/agent/account")
    print(json.dumps(result, indent=2))


# ─── High/Low Commands ───────────────────────────────────────────────────────

def cmd_open_position(args):
    """Open a High/Low position. Automatically checks price and tradability before placing the order."""
    asset = args.asset.lower()

    # Auto-check price and tradability
    price_result = api_request("GET", f"/agent/asset/price/{asset}")
    if "error" in price_result or "_status_code" in price_result:
        print(json.dumps({"error": f"Failed to fetch price for {asset}", "details": price_result}, indent=2))
        sys.exit(1)

    if not price_result.get("can_trade", False):
        print(json.dumps({"error": f"{asset} is not tradable right now", "trading_schedule": price_result.get("trading_schedule")}, indent=2))
        sys.exit(1)

    data = {
        "amount": args.amount,
        "asset": asset,
        "side": args.side,
        "mode": {"type": "Single", "duration": args.duration},
    }

    result = api_request("POST", "/agent/open-position", data=data)
    result["_price_at_open"] = price_result.get("price")
    print(json.dumps(result, indent=2))


def cmd_close_position(args):
    """Close a High/Low position before it settles."""
    data = {
        "position_id": args.position_id,
        "asset": args.asset.lower(),
    }
    result = api_request("POST", "/agent/close-position", data=data)
    print(json.dumps(result, indent=2))


def cmd_position_history(args):
    """Get the High/Low positions opened through the API (paginated)."""
    params = {
        "page": args.page,
        "limit": args.limit,
    }
    result = api_request("GET", "/agent/position-history", params=params)
    print(json.dumps(result, indent=2))


def cmd_position_history_cursor(args):
    """Get the High/Low positions opened through the API (cursor)."""
    params = {"limit": args.limit}
    if args.before_time:
        params["before_time"] = args.before_time
    if args.after_time:
        params["after_time"] = args.after_time

    result = api_request("GET", "/agent/position-history-cursor", params=params)
    print(json.dumps(result, indent=2))


# ─── Flash Options Commands ───────────────────────────────────────────────────

def cmd_flash_quote(args):
    """Get the terms a Flash Options order would open on now."""
    params = {
        "symbol": args.asset.upper(),
        "side": args.side,
        "amount": args.amount,
        "duration": args.duration,
    }
    if args.leverage is not None:
        params["leverage"] = args.leverage
    result = api_request("GET", "/agent/leverage/quote", params=params)
    print(json.dumps(result, indent=2))


def cmd_flash_open(args):
    """Open a Flash Options order."""
    client_order_id = args.client_order_id or str(uuid.uuid4())
    data = {
        "symbol": args.asset.upper(),
        "side": args.side,
        "duration_sec": args.duration,
        "amount": str(args.amount),
        "client_order_id": client_order_id,
    }
    if args.leverage is not None:
        data["leverage"] = args.leverage
    result = api_request("POST", "/agent/leverage/open", data=data)
    # Sent again with the same id, the order isn't opened twice.
    result["_client_order_id"] = client_order_id
    print(json.dumps(result, indent=2))


def cmd_flash_sell(args):
    """Sell a Flash Options order before it ends."""
    data = {
        "order_id": args.order_id,
        "protect_amount": str(args.protect_amount),
    }
    result = api_request("POST", "/agent/leverage/sell", data=data)
    print(json.dumps(result, indent=2))


def cmd_flash_orders(args):
    """Get the Flash Options orders opened through the API."""
    params = {"status": args.status, "limit": args.limit}
    if args.cursor:
        params["cursor"] = args.cursor
    result = api_request("GET", "/agent/leverage/orders", params=params)
    print(json.dumps(result, indent=2))


# ─── CLI Setup ────────────────────────────────────────────────────────────────

def refuse_retired_options(argv):
    for arg in argv:
        option = arg.split("=", 1)[0]
        if option in RETIRED_OPTIONS:
            print(json.dumps({"error": f"{option} was retired in 2.0.0. {RETIRED_OPTIONS[option]}"}, indent=2))
            sys.exit(1)


def add_flash_terms(p):
    p.add_argument("--asset", required=True, help="Asset (btc)")
    p.add_argument("--side", required=True, choices=["call", "put"], help="call (price goes up) or put (price goes down)")
    p.add_argument("--amount", required=True, type=int, help="Stake in base units, before leverage (e.g. 10000000 = 10 USDC)")
    p.add_argument("--duration", type=int, default=60, choices=DURATIONS, help="Duration in seconds (default: 60)")
    p.add_argument("--leverage", type=int, default=None, help="Leverage, one of the quote's leverages (default: the quote's default_leverage)")


def main():
    refuse_retired_options(sys.argv[1:])

    parser = argparse.ArgumentParser(
        description="Manic API - trade High/Low and Flash Options with an API key"
    )
    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # get-prices
    subparsers.add_parser("get-prices", help="Get all trading pair prices")

    # get-price
    p = subparsers.add_parser("get-price", help="Get single trading pair price")
    p.add_argument("--asset", required=True, help="Asset name, as get-prices lists it (btc, eth, sol, etc.)")

    # get-account
    subparsers.add_parser("get-account", help="Get the account's USDC balance and API trading stats")

    # open-position
    p = subparsers.add_parser("open-position", help="High/Low: open a position")
    p.add_argument("--asset", required=True, help="Asset, as get-prices lists it (btc, eth, sol, etc.)")
    p.add_argument("--side", required=True, choices=["call", "put"], help="call (price goes up) or put (price goes down)")
    p.add_argument("--amount", required=True, type=int, help="Stake in base units (e.g. 10000000 = 10 USDC)")
    p.add_argument("--duration", type=int, default=60, choices=DURATIONS, help="Duration in seconds (default: 60)")

    # close-position
    p = subparsers.add_parser("close-position", help="High/Low: close a position early")
    p.add_argument("--position-id", required=True, help="Position ID to close")
    p.add_argument("--asset", required=True, help="Asset (btc, eth, sol, etc.)")

    # position-history
    p = subparsers.add_parser("position-history", help="High/Low: positions opened through the API (paginated)")
    p.add_argument("--page", type=int, default=1, help="Page number (default: 1)")
    p.add_argument("--limit", type=int, default=10, help="Items per page (default: 10, max: 100)")

    # position-history-cursor
    p = subparsers.add_parser("position-history-cursor", help="High/Low: positions opened through the API (cursor)")
    p.add_argument("--limit", type=int, default=10, help="Items per page (default: 10, max: 100)")
    p.add_argument("--before-time", type=int, default=None, help="Return items before this Unix timestamp")
    p.add_argument("--after-time", type=int, default=None, help="Return items after this Unix timestamp")

    # flash-quote
    p = subparsers.add_parser("flash-quote", help="Flash Options: get the terms an order would open on")
    add_flash_terms(p)

    # flash-open
    p = subparsers.add_parser("flash-open", help="Flash Options: open an order")
    add_flash_terms(p)
    p.add_argument("--client-order-id", default=None, help="Your id for the order, up to 64 characters; repeat it to retry safely (default: a new one)")

    # flash-sell
    p = subparsers.add_parser("flash-sell", help="Flash Options: sell an order early")
    p.add_argument("--order-id", required=True, help="Order ID to sell")
    p.add_argument("--protect-amount", type=int, default=0, help="Refuse the sale if it would bring less than this, in base units (default: 0, sell at any price)")

    # flash-orders
    p = subparsers.add_parser("flash-orders", help="Flash Options: orders opened through the API")
    p.add_argument("--status", default="open", choices=["open", "history", "queued"], help="open, history (ended), or queued (payout still owed) (default: open)")
    p.add_argument("--limit", type=int, default=10, help="Items per page (default: 10, max: 100)")
    p.add_argument("--cursor", default=None, help="next_cursor of the previous page")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(1)

    commands = {
        "get-prices": cmd_get_prices,
        "get-price": cmd_get_price,
        "get-account": cmd_get_account,
        "open-position": cmd_open_position,
        "close-position": cmd_close_position,
        "position-history": cmd_position_history,
        "position-history-cursor": cmd_position_history_cursor,
        "flash-quote": cmd_flash_quote,
        "flash-open": cmd_flash_open,
        "flash-sell": cmd_flash_sell,
        "flash-orders": cmd_flash_orders,
    }

    handler = commands.get(args.command)
    if handler:
        handler(args)
    else:
        print(json.dumps({"error": f"Unknown command: {args.command}"}))
        sys.exit(1)


if __name__ == "__main__":
    main()

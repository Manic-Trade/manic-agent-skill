# manic-agent-skill

AI agent skill for trading High/Low and Flash Options on [Manic](https://app.staging.manic.trade/), deployed on Solana.

## Install

```bash
npx skills add Manic-Trade/manic-agent-skill

# Claude Code
npx skills add Manic-Trade/manic-agent-skill --agent claude-code -y
```

Or manually clone into your skills directory:

```bash
# Claude Code
git clone https://github.com/Manic-Trade/manic-agent-skill.git ~/.claude/skills/manic-agent-skill

# Other agents (.agents/skills)
git clone https://github.com/Manic-Trade/manic-agent-skill.git .agents/skills/manic-agent-skill
```

## Setup

The API is open to approved accounts. Request access and generate an API key at https://app.staging.manic.trade/api, then set it:

```bash
export MANIC_API_KEY="sk-your-api-key"
```

Orders use the USDC in your Manic Account. Each account can open up to 5,000 USDC in total through the API by default, High/Low and Flash Options together.

Python 3.9+ is required (no third-party dependencies).

## Usage

Once installed, the skill is automatically available to your AI agent. Ask it to:

- "What's the current BTC price?"
- "Check my account balance"
- "Open a 60 second High/Low call on BTC for 10 USDC"
- "Close position ApcTw29..."
- "Quote a 500x Flash Options put on BTC for 10 USDC"
- "Open a 1 minute 500x Flash call on BTC for 10 USDC, then sell it"
- "Show my open Flash orders"

Or use the CLI directly:

```bash
# Both modes
python3 scripts/manic_agent_api.py get-account
python3 scripts/manic_agent_api.py get-prices
python3 scripts/manic_agent_api.py get-price --asset btc

# High/Low
python3 scripts/manic_agent_api.py open-position --asset btc --side call --amount 10000000 --duration 60
python3 scripts/manic_agent_api.py close-position --position-id <id> --asset btc
python3 scripts/manic_agent_api.py position-history --page 1 --limit 10

# Flash Options
python3 scripts/manic_agent_api.py flash-quote --asset btc --side call --amount 10000000 --duration 60 --leverage 500
python3 scripts/manic_agent_api.py flash-open --asset btc --side call --amount 10000000 --duration 60 --leverage 500
python3 scripts/manic_agent_api.py flash-sell --order-id <id>
python3 scripts/manic_agent_api.py flash-orders --status open
```

## API Documentation

Writing your own script or bot? You don't need this skill: see [references/trading-api.md](references/trading-api.md) for the whole HTTP API, with examples.

## Trading Modes

| Mode | Assets | Durations | Leverage |
|------|--------|-----------|----------|
| High/Low | Crypto and US stocks, as listed by `get-prices` | 1–5 minutes | — |
| Flash Options | BTC | 1–5 minutes | The quote's `leverages`, for example 100x, 500x, 1000x |

## Upgrading from 1.x

- Keys made before 2.0.0 no longer work. Generate a new one at https://app.staging.manic.trade/api.
- Orders now trade from your Manic Account.
- `--target-multiplier`, `--mode` (`single`, `batch`) and `--end-time` are retired and return an error. The 30 second duration is gone.

## Structure

```
manic-agent-skill/
├── SKILL.md               # Skill definition (auto-loaded by agents)
├── scripts/
│   └── manic_agent_api.py # CLI entry point
├── references/
│   └── trading-api.md     # Complete API documentation
└── README.md
```

## License

MIT

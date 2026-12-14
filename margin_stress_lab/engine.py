from .pricing import mark, number, positive


def validate_grid(grid, symbols, currencies, allow_fx):
    if not grid or "base" in grid:
        raise ValueError("use non-empty named shocks, base is reserved")
    factors = {"price": symbols, "vol": symbols}
    if allow_fx:
        factors["fx"] = currencies
    for shock in grid.values():
        for factor, changes in shock.items():
            for key, change in changes.items():
                if key not in factors[factor]:
                    raise ValueError(f"unknown {factor} factor: {key}")
                number(change)
                if factor != "vol":
                    positive(1 + change)


def values(positions, *shocks):
    return {p["id"]: number(p["qty"]) * positive(p["multiplier"]) * mark(p, shocks)
            for p in positions}


def money(x):
    return round(number(x), 2) or 0.0


def account_report(account, positions, scenario, scans):
    currency = account["currency"]
    fx = positive(account["fx"]) * (1 + scenario.get("fx", {}).get(currency, 0))
    cash = number(account["equity"])
    initial = values(positions)
    stressed = values(positions, scenario)
    attribution = {k: stressed[k] - initial[k] for k in initial}
    pnl = sum(attribution.values())
    equity = cash + pnl
    losses = {}
    for name, shock in scans.items():
        shifted = values(positions, scenario, shock)
        losses[name] = sum(stressed[k] - shifted[k] for k in stressed)
    worst = max(losses, key=losses.get)
    required = max(0, losses[worst]) + number(account.get("add_on", 0), 0)
    shortfall = max(0, required - equity)
    translated = pnl * fx + cash * (fx - account["fx"])
    detail = dict(currency=currency, equity=money(equity), local_pnl=money(pnl),
                  pnl_by_id={k: money(v) for k, v in attribution.items()},
                  scan_loss={k: money(v) for k, v in losses.items()},
                  binding_scan=worst if losses[worst] > 0 else None,
                  required=money(required), shortfall=money(shortfall),
                  shortfall_base=money(shortfall * fx), pnl_base=money(translated))
    return detail, translated, shortfall * fx, (equity - required) * fx


def run(data):
    accounts = data["accounts"]
    positions = data["positions"]
    if not accounts or not positions:
        raise ValueError("empty portfolio")
    groups = {name: [] for name in accounts}
    symbols = set()
    ids = set()
    rates = {}
    for a in accounts.values():
        currency = a["currency"]
        if rates.setdefault(currency, a["fx"]) != a["fx"]:
            raise ValueError("inconsistent FX rates")
        if currency == data["base_currency"] and a["fx"] != 1:
            raise ValueError("invalid base FX rate")
    for p in positions:
        if p["id"] in ids:
            raise ValueError("duplicate position")
        ids.add(p["id"])
        symbols.add(p["underlying"])
        groups[p["account"]].append(p)
    validate_grid(data["scenarios"], symbols, set(rates) - {data["base_currency"]}, True)
    validate_grid(data["scans"], symbols, set(), False)
    results = {}
    for name, shock in {"base": {}, **data["scenarios"]}.items():
        details = {}
        total = funding = pooled = 0
        for key, account in accounts.items():
            detail, pnl, gap, surplus = account_report(account, groups[key], shock, data["scans"])
            details[key] = detail
            total += pnl
            funding += gap
            pooled += surplus
        results[name] = dict(accounts=details, pnl=money(total), funding=money(funding),
                             funding_if_pooled=money(max(0, -pooled)))
    return dict(base_currency=data["base_currency"], scenarios=results,
                largest_funding_scenario=max(results, key=lambda k: results[k]["funding"]))

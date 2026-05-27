"""Stream stock prices and enrich them with calculable portfolio prices.

Usage:
    python portfolio_simulator.py

By default this reads ``portfolios.csv`` and ``prices.csv`` from the current
directory and writes ``portfolio_prices.csv``.
"""

from __future__ import annotations

import argparse
import csv
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import DefaultDict, Iterable, Union


Holdings = dict[str, float]
PriceUpdate = tuple[str, float, str]
OutputPrice = Union[str, float]


@dataclass(frozen=True)
class PortfolioBook:
    order: list[str]
    expanded_holdings: dict[str, Holdings]
    portfolios_by_stock: dict[str, list[str]]


def read_portfolios(path: Path) -> tuple[list[str], dict[str, Holdings]]:
    """Read portfolio definitions, preserving definition order."""
    order: list[str] = []
    definitions: dict[str, Holdings] = {}
    current_portfolio: str | None = None

    with path.open(newline="") as file:
        for row in csv.DictReader(file):
            name = row["NAME"]
            shares = row["SHARES"]

            if shares == "":
                current_portfolio = name
                order.append(name)
                definitions[current_portfolio] = defaultdict(float)
                continue

            if current_portfolio is None:
                raise ValueError(f"Constituent {name!r} appears before a portfolio name")

            definitions[current_portfolio][name] += float(shares)

    return order, {name: dict(holdings) for name, holdings in definitions.items()}


def build_portfolio_book(order: list[str], definitions: dict[str, Holdings]) -> PortfolioBook:
    """Expand nested portfolios into terminal stock holdings."""
    expanded_cache: dict[str, Holdings] = {}
    depth_cache: dict[str, int] = {}

    def expand(name: str, stack: tuple[str, ...] = ()) -> Holdings:
        if name in expanded_cache:
            return expanded_cache[name]
        if name in stack:
            cycle = " -> ".join((*stack, name))
            raise ValueError(f"Portfolio cycle detected: {cycle}")

        expanded: DefaultDict[str, float] = defaultdict(float)
        for constituent, shares in definitions[name].items():
            if constituent in definitions:
                for stock, nested_shares in expand(constituent, (*stack, name)).items():
                    expanded[stock] += shares * nested_shares
            else:
                expanded[constituent] += shares

        expanded_cache[name] = dict(expanded)
        return expanded_cache[name]

    def depth(name: str, stack: tuple[str, ...] = ()) -> int:
        if name in depth_cache:
            return depth_cache[name]
        if name in stack:
            cycle = " -> ".join((*stack, name))
            raise ValueError(f"Portfolio cycle detected: {cycle}")

        nested_depths = [
            depth(constituent, (*stack, name))
            for constituent in definitions[name]
            if constituent in definitions
        ]
        depth_cache[name] = 1 + max(nested_depths, default=0)
        return depth_cache[name]

    expanded_holdings = {name: expand(name) for name in order}
    portfolio_depths = {name: depth(name) for name in order}

    stocks_to_portfolios: DefaultDict[str, list[str]] = defaultdict(list)
    order_index = {name: index for index, name in enumerate(order)}
    for portfolio, holdings in expanded_holdings.items():
        for stock in holdings:
            stocks_to_portfolios[stock].append(portfolio)

    portfolios_by_stock = {
        stock: sorted(portfolios, key=lambda name: (portfolio_depths[name], order_index[name]))
        for stock, portfolios in stocks_to_portfolios.items()
    }

    return PortfolioBook(order, expanded_holdings, portfolios_by_stock)


def enrich_prices(
    portfolio_book: PortfolioBook,
    prices: Iterable[PriceUpdate],
) -> Iterable[tuple[str, OutputPrice]]:
    """Yield input prices plus any newly calculable affected portfolio prices."""
    stock_prices: dict[str, float] = {}
    portfolio_values = {name: 0.0 for name in portfolio_book.order}
    missing_counts = {
        name: len(holdings)
        for name, holdings in portfolio_book.expanded_holdings.items()
    }

    for stock, price, raw_price in prices:
        yield stock, raw_price

        old_price = stock_prices.get(stock)
        stock_prices[stock] = price
        if old_price == price:
            continue

        for portfolio in portfolio_book.portfolios_by_stock.get(stock, []):
            shares = portfolio_book.expanded_holdings[portfolio][stock]
            if old_price is None:
                missing_counts[portfolio] -= 1
                portfolio_values[portfolio] += shares * price
            else:
                portfolio_values[portfolio] += shares * (price - old_price)

            if missing_counts[portfolio] == 0:
                yield portfolio, portfolio_values[portfolio]


def stream_price_rows(path: Path) -> Iterable[PriceUpdate]:
    with path.open(newline="") as file:
        for row in csv.DictReader(file):
            yield row["NAME"], float(row["PRICE"]), row["PRICE"]


def write_portfolio_prices(
    portfolios_path: Path,
    prices_path: Path,
    output_path: Path,
) -> None:
    order, definitions = read_portfolios(portfolios_path)
    portfolio_book = build_portfolio_book(order, definitions)

    with output_path.open("w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["NAME", "PRICE"])
        writer.writerows(enrich_prices(portfolio_book, stream_price_rows(prices_path)))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--portfolios", type=Path, default=Path("portfolios.csv"))
    parser.add_argument("--prices", type=Path, default=Path("prices.csv"))
    parser.add_argument("--output", type=Path, default=Path("portfolio_prices.csv"))
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    write_portfolio_prices(args.portfolios, args.prices, args.output)


if __name__ == "__main__":
    main()

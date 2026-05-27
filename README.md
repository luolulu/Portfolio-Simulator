# Portfolio Simulator

This solution reads portfolio definitions from `portfolios.csv`, streams stock
prices from `prices.csv`, and writes the enriched stream to
`portfolio_prices.csv`.

Run it from the project directory:

```bash
python3 portfolio_simulator.py
```

Optional paths can be supplied explicitly:

```bash
python3 portfolio_simulator.py --portfolios portfolios.csv --prices prices.csv --output portfolio_prices.csv
```

Run the tests with the standard library:

```bash
python3 -m unittest -v
```

## Approach

Nested portfolios are expanded once into effective terminal stock holdings. For
example, if `INDUSTRIALS` owns `2` shares of `TECH`, and `TECH` owns `100`
shares of `AAPL`, then `INDUSTRIALS` is treated as owning `200` shares of
`AAPL`.

While streaming prices, the program keeps the latest stock prices and each
portfolio's running value. A stock update only touches portfolios that contain
that stock, and a portfolio is emitted only after all of its underlying stock
prices are known.

## Implementation Process

1. Parsed `portfolios.csv` with Python's `csv.DictReader`, preserving portfolio
   definition order and aggregating duplicate constituent rows.
2. Built a portfolio dependency model by recursively expanding nested
   portfolios into terminal stock holdings.
3. Added cycle detection for invalid nested definitions, which prevents
   recursion from running forever if portfolios reference each other.
4. Indexed portfolios by stock symbol, so each incoming stock price update only
   recalculates affected portfolios instead of scanning every portfolio.
5. Streamed `prices.csv` row by row, preserving the original input price text in
   the output stream.
6. Tracked each portfolio's running value and missing underlying stock count.
   A portfolio is emitted only after all required stock prices have appeared.
7. Added unit tests using Python's standard `unittest` module so the project can
   be verified without installing third-party packages.

## Complexity

Let `H` be the total number of expanded stock holdings across all portfolios,
and let `A(s)` be the number of portfolios affected by stock `s`.

- Portfolio setup: `O(H)` after recursive expansion and indexing.
- Each streamed price update for stock `s`: `O(A(s))`.
- The price file is streamed, so memory usage does not grow with the size of
  `prices.csv`.

This is designed for very large `prices.csv` files and portfolios with many
constituents.

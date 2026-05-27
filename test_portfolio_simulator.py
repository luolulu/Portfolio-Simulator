import csv
import tempfile
import unittest
from pathlib import Path

from portfolio_simulator import (
    build_portfolio_book,
    enrich_prices,
    read_portfolios,
    write_portfolio_prices,
)


def write_csv(path: Path, rows: list[list[object]]) -> None:
    with path.open("w", newline="") as file:
        csv.writer(file).writerows(rows)


def read_csv(path: Path) -> list[list[str]]:
    with path.open(newline="") as file:
        return list(csv.reader(file))


class PortfolioSimulatorTests(unittest.TestCase):
    def test_enriches_example_stream(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            tmp_path = Path(directory)
            portfolios = tmp_path / "portfolios.csv"
            prices = tmp_path / "prices.csv"
            output = tmp_path / "portfolio_prices.csv"

            write_csv(
                portfolios,
                [
                    ["NAME", "SHARES"],
                    ["TECH", ""],
                    ["AAPL", 100],
                    ["MSFT", 200],
                    ["NVDA", 300],
                ],
            )
            write_csv(
                prices,
                [
                    ["NAME", "PRICE"],
                    ["AAPL", 173],
                    ["MSFT", 425],
                    ["NVDA", 880],
                    ["AAPL", 174],
                ],
            )

            write_portfolio_prices(portfolios, prices, output)

            self.assertEqual(
                read_csv(output),
                [
                    ["NAME", "PRICE"],
                    ["AAPL", "173"],
                    ["MSFT", "425"],
                    ["NVDA", "880"],
                    ["TECH", "366300.0"],
                    ["AAPL", "174"],
                    ["TECH", "366400.0"],
                ],
            )

    def test_nested_portfolios_are_flattened_and_updated_in_definition_order(self) -> None:
        order = ["TECH", "AUTOS", "INDUSTRIALS"]
        definitions = {
            "TECH": {"AAPL": 100, "MSFT": 200, "NVDA": 300},
            "AUTOS": {"FORD": 100, "TSLA": 200, "BMW": 200},
            "INDUSTRIALS": {"TECH": 2, "AUTOS": 3},
        }
        book = build_portfolio_book(order, definitions)

        rows = list(
            enrich_prices(
                book,
                [
                    ("AAPL", 173, "173"),
                    ("MSFT", 425, "425"),
                    ("NVDA", 880, "880"),
                    ("FORD", 12, "12"),
                    ("TSLA", 185, "185"),
                    ("BMW", 95, "95"),
                    ("TSLA", 190, "190"),
                ],
            )
        )

        self.assertEqual(
            rows,
            [
                ("AAPL", "173"),
                ("MSFT", "425"),
                ("NVDA", "880"),
                ("TECH", 366300.0),
                ("FORD", "12"),
                ("TSLA", "185"),
                ("BMW", "95"),
                ("AUTOS", 57200.0),
                ("INDUSTRIALS", 904200.0),
                ("TSLA", "190"),
                ("AUTOS", 58200.0),
                ("INDUSTRIALS", 907200.0),
            ],
        )

    def test_duplicate_rows_are_aggregated_while_reading(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            portfolios = Path(directory) / "portfolios.csv"
            write_csv(
                portfolios,
                [
                    ["NAME", "SHARES"],
                    ["DUP", ""],
                    ["AAPL", 1],
                    ["AAPL", 4],
                ],
            )

            order, definitions = read_portfolios(portfolios)

            self.assertEqual(order, ["DUP"])
            self.assertEqual(definitions, {"DUP": {"AAPL": 5.0}})

    def test_duplicate_constituents_are_aggregated_after_expansion(self) -> None:
        book = build_portfolio_book(
            ["A", "B", "COMBINED"],
            {
                "A": {"AAPL": 1},
                "B": {"AAPL": 4},
                "COMBINED": {"A": 2, "B": 3},
            },
        )

        self.assertEqual(book.expanded_holdings["COMBINED"], {"AAPL": 14.0})
        self.assertEqual(
            list(enrich_prices(book, [("AAPL", 10, "10")])),
            [("AAPL", "10"), ("A", 10.0), ("B", 40.0), ("COMBINED", 140.0)],
        )

    def test_nested_portfolios_emit_components_before_containers(self) -> None:
        book = build_portfolio_book(
            ["COMBINED", "A"],
            {
                "COMBINED": {"A": 2},
                "A": {"AAPL": 3},
            },
        )

        self.assertEqual(
            list(enrich_prices(book, [("AAPL", 10, "10")])),
            [("AAPL", "10"), ("A", 30.0), ("COMBINED", 60.0)],
        )

    def test_cycle_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "Portfolio cycle detected"):
            build_portfolio_book(["A", "B"], {"A": {"B": 1}, "B": {"A": 1}})


if __name__ == "__main__":
    unittest.main()

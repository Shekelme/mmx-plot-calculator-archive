import unittest
from decimal import Decimal

import mmx_plot_calc


class ParseKSizesTests(unittest.TestCase):
    def test_accepts_and_sorts_selected_sizes(self):
        self.assertEqual(mmx_plot_calc.parse_k_sizes("31,29,32,31"), [29, 31, 32])

    def test_rejects_unsupported_size(self):
        with self.assertRaises(Exception):
            mmx_plot_calc.parse_k_sizes("28,30")

    def test_rejects_empty_selection(self):
        with self.assertRaises(Exception):
            mmx_plot_calc.parse_k_sizes("")


class PackingTests(unittest.TestCase):
    def test_finds_best_fit_without_exceeding_capacity(self):
        counts, used = mmx_plot_calc.solve_unbounded_knapsack(
            available_bytes=10 * mmx_plot_calc.MIB,
            plot_sizes_gib={
                29: Decimal(4) * Decimal(mmx_plot_calc.MIB) / Decimal(mmx_plot_calc.GIB),
                30: Decimal(6) * Decimal(mmx_plot_calc.MIB) / Decimal(mmx_plot_calc.GIB),
            },
        )
        self.assertLessEqual(used, 10 * mmx_plot_calc.MIB)
        self.assertEqual(used, 10 * mmx_plot_calc.MIB)
        self.assertEqual(counts[29], 2)
        self.assertEqual(counts[30], 0)

    def test_returns_zero_when_no_plot_fits(self):
        counts, used = mmx_plot_calc.solve_unbounded_knapsack(
            available_bytes=1,
            plot_sizes_gib={29: Decimal("1")},
        )
        self.assertEqual(used, 0)
        self.assertEqual(counts[29], 0)


if __name__ == "__main__":
    unittest.main()

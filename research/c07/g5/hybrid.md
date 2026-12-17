## G5-11 and G5-12

Run from the checkout with the test dependencies and `C07_CACHE` pointing to a directory containing the published `hybrid/` tree.

```sh
python -m pytest -q tests/test_c07_hybrid.py
node --test tests/c07_hybrid.test.cjs
python -m research.c07.g5.hybrid_spot
```

Daily ρ shifts uses all eligible Fisher comparisons before either relatedness or the top 50 filter. BH assumes independent or suitably positively dependent tests. BY allows arbitrary dependence between tests but still needs valid marginal p-values. Both are screens. Clustered returns and small samples can distort Fisher inference.

The stress check draws pooled blocks of already paired returns, synchronously across all instruments on their common interval grid. It compares 1, 5 and 10 session blocks. It recomputes both corrections on every draw, without joining price levels from different blocks. Its smaller, complete-case panel differs from the production pairwise family. The fresh-source check reports vintage differences from the branch and retains no vendor series.

The two timing checks always step back one adjacent return within the same window. Both use the same end dates as the adjacent-only baseline. The main estimates retain every eligible paired interval. Shared-component filtering uses the production spread declarations, operates on retained rows before display or balancing and never changes the published relatedness decisions.

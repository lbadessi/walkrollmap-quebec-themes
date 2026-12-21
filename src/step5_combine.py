"""Step 5d (L5): combine methods and flag disagreements for human review.

L5_combined : themes, main theme and point of view from L4 (Claude agents); the 3 flags from
              L1 (keywords), which scored higher on flags on dev (0.75 vs 0.56). Chosen by the
              user before the test scores of L5 were seen.
Review flag : a report is flagged when L4 and L1 disagree on any of the 11 labels.
              Writes cache/L5_review_flags.csv (id, n_disagree, labels in disagreement).

Run:  python -m src.step5_combine   (then python -m src.step5_evaluate)
"""
from __future__ import annotations

import pandas as pd

from src.step5_common import ALL, FLAGS, ROOT, load_pred, save_pred


def main() -> None:
    l4, l1 = load_pred("L4_claude_agent"), load_pred("L1_keywords")
    ids = l4.index.intersection(l1.index)
    out = l4.loc[ids].copy()
    out[FLAGS] = l1.loc[ids, FLAGS]
    save_pred("L5_combined", out)
    dis = (l4.loc[ids, ALL] != l1.loc[ids, ALL])
    flags = pd.DataFrame({"n_disagree": dis.sum(axis=1),
                          "labels": dis.apply(lambda r: ";".join(r.index[r]), axis=1)})
    flags.rename_axis("id").to_csv(ROOT / "cache" / "L5_review_flags.csv", encoding="utf-8")
    print(f"{len(ids)} reports; flagged for review (>=1 disagreement): {(flags.n_disagree > 0).sum()}")


if __name__ == "__main__":
    main()

# Protected ladder circuits

A vertex is covered when its exterior input or one of its incident edge inputs is on. Each exterior input is an independently supplied bit. A binary AND or OR costs one gate. The upper witnesses use positive circuits. Lower certificates state whether a particular bound also permits free wire complements. The long-ladder certificates account for arbitrary sharing.

Run these from the indicated directory using Python 3.11 or newer. The commands are offline.

| Directory | Command | What it checks |
| --- | --- | --- |
| `round4` | `python -B check_ladder.py` | Exact 16-gate result for the 13-input cover function, including exhaustive evaluation on 8,192 masks |
| `round5` | `python -B verify.py` | Lower certificates of 9, 16 and 23 binary gates with free complements |
| `round6` | `python -B recheck.py` and `python -B upper.py` | Independent 30-gate lower threshold and an upper circuit checked on all 8,388,608 masks |
| `pendant8` | `python -B witness.py` | BDD equivalence of the 50-, 54- and 58-gate positive circuits to their graph functions |
| `lean` | `lean LadderUpper.lean` | Lean 4 proof, for every length k ≥ 1, that a 7k − 5 gate positive formula computes the ladder cover function (upper bound only) |

For the nine-rung lower bound, compile `c++ -O2 -std=c++20 certificate.cpp -o certificate` inside `pendant8`, then run `python -B verify_threshold.py proof58.json.gz --width 9 --lower 58`. The independent reader checks 145,183 states and 2,379,392 signed choices. The six-through-eight rung search code and certificates are in `round7`. The file naming follows the earlier research rounds so existing relative imports work.

Numbers for a protected ladder and a whole Boolean cube refer to different functions. The exact nine-rung result establishes a finite case. A formula for the optimum at every length remains open.

# One Knob, Three Readings

These files accompany [Algebraic Independence with One Adjustable Parameter](https://kupitzc.github.io/blog/e20-one-knob.html). Extract the archive first. Both the experiment and the checks run offline.

## Try the two rounds

Open [one-knob-lab.html](one-knob-lab.html) in a browser with JavaScript enabled. Leave the scaled distance at 1.00, reveal the readings, then unlock frequency and move the ratio to 1.20. The simulated probe moves to keep the first reading fixed. The predictions stay where they were.

| Frequency ratio | Scaled distance | A₁ | A₂ | A₃ |
| ---: | ---: | ---: | ---: | ---: |
| 1.00 | 1.00000 | 0.17692121 | 0.02079623 | 0.00269575 |
| 1.20 | 1.08253 | 0.17692121 | 0.01607198 | 0.00172253 |

The table gives the simulated field amplitudes as fractions of their entrance values. The browser rounds them to fewer digits. The lab reports each percentage change relative to the original prediction.

## Run the checks

Open a terminal in the extracted folder. [check.py](check.py) uses only the Python 3 standard library. Run `python3 check.py` or, on Windows with the Python launcher, `py -3 check.py`. The script prints both rows above and runs six tests. A successful run ends with `OK`. Any failed check produces a nonzero exit status.

The script computes the model independently in Python. It does not execute the browser code.

- **Paper values.** Compare the forward calculation with the rounded entries in sections 2 and 6.
- **Full slider grid.** Cross 171 initial distances from 0.10 to 1.80 with 86 frequency ratios from 0.65 to 1.50, both in steps of 0.01. At each of the 14,706 settings, check the fixed first reading and the direction of any error in the two original predictions. Infer distance and frequency from A₁ and A₂ alone. Compare A₃ with two predictions, one using the recovered controls and one using the squared logarithms directly.
- **Rank.** Estimate the derivatives of log amplitude by central differences at 12 interior settings. Check the distance derivative and all three two-mode determinants against section 5. The frequency coordinate here is the **square** of the frequency ratio.
- **Limits of the inverse.** Verify that all three readings equal one at the entrance. Test that the inverse rejects that ambiguous pair and several physically incompatible pairs.
- **Prime selection.** Check distinct squarefree parts for the first 12 odd primes using integer arithmetic.
- **Mode thirteen.** Check the exact integer identity `675 = 15² × 3` and compare A₁₃ with A₁ raised to the fifteenth power at 181 nominal distances, including the entrance.

The floating-point comparisons use relative tolerances of 10⁻¹¹ for amplitudes and recovered controls and 10⁻⁷ for finite differences. These are numerical tolerances. A physical test needs its own calibration and error budget.

The script checks consistency within an ideal model. It supplies no measurement data or proof of algebraic independence. The paper gives the exact arguments in sections 2 and 3. Neither the lab nor the script depends on the conditional extension in section 4.

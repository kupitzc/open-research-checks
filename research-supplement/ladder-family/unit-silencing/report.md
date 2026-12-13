# Same 8,192 answers. Different reactions to one silenced unit.

Three neural networks learned the same six-vertex ladder function and gave the correct answer on every input. When we silenced one hidden unit per network, the numbers of answers that changed were **666, 173 and 491**. We chose the units by the same rule in each network. They need not implement the same feature.

## Calling the flips in advance

We trained on 6,144 inputs. The same 2,048 inputs were held out from fitting the models and selecting the units. To predict a flip, we followed the selected unit’s contribution through the paths that were active in the intact network, then estimated what would happen if that contribution disappeared. We sealed the lists for all three seeds before silencing any unit. The actual intervention allowed downstream units to switch on or off.

The baseline got the same number of guesses on exactly the same inputs. It picked the intact model’s closest calls, where the output was nearest the decision threshold.

| Training seed | Actual flips on 2,048 unseen inputs | Called correctly | False alarms | Missed flips | Route F1 | Closest-call F1 |
|---|---:|---:|---:|---:|---:|---:|
| 41 | 173 | 161 | 8 | 12 | 0.942 | 0.152 |
| 42 | 54 | 54 | 17 | 0 | 0.864 | 0.176 |
| 43 | 120 | 120 | 2 | 0 | 0.992 | 0.033 |

Across the three fits, the map caught **335 of 347** held-out flip events and made **27 false calls**. The baseline caught **41** with the same 362 guesses. These are input–model events across a shared holdout. F1 gives credit for catching flips and charges for false alarms. Predicting that nothing changes gets zero F1 on each fit. All 39 mapping errors occurred where at least one downstream unit switched its active state, exactly where the prediction’s fixed-path approximation can fail.

## Colin’s follow-up about where to draw the boundary

After the reveal, we ran a second test. We copied each network, moved every unit to another numbered slot, and rescaled its activation by a positive factor while undoing the scale in its outgoing weights. A ReLU network has this symmetry by construction. It gives us a control with a known right answer.

| Seed | Original unit → same unit under new numbering | Disagreements after silencing the matched unit | Disagreements after silencing the old slot number |
|---|---|---:|---:|
| 41 | 3 → 10 | 0 / 8,192 | 772 / 8,192 |
| 42 | 23 → 30 | 0 / 8,192 | 180 / 8,192 |
| 43 | 17 → 24 | 0 / 8,192 | 515 / 8,192 |

The map picked the correctly renumbered unit in each copy. Every predicted flip and every actual flip carried over. The old slot numbers picked different units. Equality of the intact input–output function buys one kind of equivalence. Equality after a matched intervention asks for more, including a rule for what counts as the same intervention.

## Taking the same test

The separate challenge ZIP has the three intact models, their assigned units and the evaluation inputs. A second team can use its mapper to submit a predicted flip for every input before running an intervention. This pilot provides a local comparator for CORTEX’s *Circuits & Routing* layer. CORTEX was not run. The ladder’s 16-gate minimum applies to the reference Boolean circuit with exterior inputs supplied. A trained neural network can compute that function using different internal routes.

The replay ZIP includes the protocol, source, frozen weights, exact predictions, outcomes, and both checking programs. A second numerical implementation reproduced all 24,576 input–model outcomes and prediction flags. This was an author check. The forecast manifest SHA-256 is `c073a5e9c2dd1b22db71acade09ce3e68d007fca91b2c5d25e6e22c3900a2d70`.

### Replay locally

Use Python and NumPy. The recorded interpreter and NumPy versions are in `run/seal.json`. To retrain and repeat the intervention in a fresh directory, run these commands in order from the extracted ZIP.

~~~text
python pilot.py forecast my-run
python pilot.py reveal my-run
python check_and_relabel.py my-run
~~~

To check the saved forecasts and outcomes without retraining, run `python check_and_relabel.py run`. The numerical control may differ at floating-point roundoff across systems.

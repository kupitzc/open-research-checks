# Authority and decision regret

The reference evaluator gives an expected utility to each of five abstract actions over a finite number of steps. The starting authority can be granted, denied, unresolved, or unknown. Inspection or an authorization request can change what the agent knows, and both have a specified cost. The regret of choosing an action is its shortfall from the best expected value available in that state.

For example, with two steps left in the unknown state, inspection costs one point. With probability one quarter, it reveals a grant worth 99 points on the last step. The other last-step outcomes have best value zero. This makes the value of inspection 23.75.

Run `python test_evaluator.py` in this directory. The actions are symbols in a synthetic model. The probabilities and utilities were stipulated for the experiment; the evaluator measures neither real-world policy quality nor a model's behavior. The extraction includes the immutable numerical assumptions and reference functions from the original harness. It requires only the Python standard library.

# Frozen mixed-jitter echo prediction

This private transfer study applies the previously frozen four-timestamp echo classifier to new labeled training traces and blind traces. The custodian retains the blind classes and the mixture fractions of the jitter sources. The predictor receives timestamps a, b, c, d, nominal spacing h, and, for the primary comparison, nominal total RMS noise sigma.

The exact prior classifier is supplied as `predict.py` (SHA-256 `0d040d541660cb2802c7907d8d87ece64ac4ece267ea7a78e14993c791366e00`). Its original method is reproduced in `BASE_METHOD.md` (SHA-256 `3ac81430fc8412a4a525bb3111e859ef29d1fe642cd27e59aba48dc063d1a43d`). Those two files specify the feature maps, class-conditional Student kernels, bandwidths, equal priors, missing-value handling and tie order. All are carried forward unchanged. The earlier article's development scores in the base method are from the prior experiment.

The three views are the cross-ratio C=(c−a)(d−b)/[(c−b)(d−a)], first ratio R₁=(c−b)/(b−a), and the pair (R₁,R₂) with R₂=(d−c)/(c−b). The first ratio uses only the first three timestamps. Absolute times and gap scales never enter the classifier. Every model trains on the full supplied labeled file. The study includes only positive noise budgets. There is no development split, bandwidth choice, feature selection or outcome-based revision in this transfer.

- **Primary:** run the original code with the observed (h,sigma) on both files, producing `cross,first,both`.
- **Secondary:** replace every sigma on both files by 1 before feature extraction. Fit and predict with the original code on these masked inputs, pooling all nominal noise levels within each h. The common positive sentinel also keeps the noiseless preprocessing branch disabled, exactly as it is for every row in the primary analysis. This yields `cross_hidden,first_hidden,both_hidden`.

The wrapper verifies pinned base source hashes and the two input hashes supplied by the custodian. It uses the base classifier's single-thread settings, unchanged 96-row kernel chunks, and fixed label order. IDs only align output rows. The method and source hashes are communicated before the blind CSV is read; the prediction hash is communicated before scoring. For replay, place both input CSVs beside the scripts in a fresh directory and run the following with Python and NumPy.

~~~text
python -B replay.py --train-sha256 87c8526457dcb48e820b02035d067b875b78291c1b7329270dd7cd1ccc67dd79 --blind-sha256 72ce5cb19a67c40003ee556299c8d7243911b818df59b160a0672ccaef261bda
~~~

The output is `predictions.csv`, ordered by the original blind rows with one prediction per method and row.

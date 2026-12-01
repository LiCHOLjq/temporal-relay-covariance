# External temporal motif comparison

The test uses the [TemporalRI authors' published matcher](https://github.com/GMicale/TemporalRI) and a directed path on three distinct vertices. Obtain the authors' TemporalRI.jar from that repository. The script checks its SHA-256 before execution. A Java runtime compatible with the upstream binary, Python, and the five source archives listed in the main data manifest are required.

From the checkout root, run:

~~~sh
python supplemental/motif/contrast_motifs.py --jar /path/to/TemporalRI.jar --data artifact/experiments/data --out counts-replayed.json
~~~

For each trace, the 32 most populated occupied hours are selected by descending contact count and ascending hour index, after removing self-contacts. Distinct vertex labels per hour prevent cross-hour matches. Within each hour, integer ranks preserve a specified order and separate duplicate contacts. One order follows native time and file position, another reverses file position within tied timestamps, and a third reverses the first order completely. Averaging the first two counts implements half credit for a native tie. The first and third counts sum to the number of eligible pairs. These comparisons check counts for given orders.

Four separate synthetic configurations allow exhaustive checks of the distribution. Each labelled order receives its own vertex labels. TemporalRI emits its matched paths, which the script groups by order and by middle vertex before checking every mean and covariance entry in exact rational arithmetic. The package includes the adapter and aggregate counts. The upstream binary is obtained separately from its authors.

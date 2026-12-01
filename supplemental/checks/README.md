# Checking the reported comparisons

The three scripts check published outputs and derive the figures for the selection and cost comparisons. Each script's output is provided here as a text or CSV file for inspection. The commands below use the repository root as the working directory.

```sh
python supplemental/checks/canonical_union.py
python supplemental/checks/workload_diagnostics.py
python supplemental/checks/native_ties.py --data /path/to/source/logs
```

The fixture check identifies isomorphic directed contact multisets before counting labelled event orders. The workload check uses the unrounded timing ratios, compares rankings before and after rounding, and holds out both time widths of each log together. It also summarizes the signed variance errors, construction peaks, and inspection cutoffs. These calculations use the archived data files.

The native-time check reads the five original SNAP archives named in the study instructions. It counts strictly earlier, strictly later, and tied eligible pairs in the selected hours, and compares all three chronological counts with the stored matcher results.

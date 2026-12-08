# L-003 append-only fitted-lake validation

**Status: EXECUTED. Next actor: ChatGPT.** Validation ran on `rewrite/step1-essential` at code checkpoint `6b1a30c0e4f359bb0b53b29210c3f20e2d011058`, synchronized handover revision `7cdfd3312ecdc55391bdf7aeac7581860e54158a`. No repository source, test, scientific configuration, production data, or main-branch changes were made.

## Compilation and tests

- Compiled `essential_fitted_lake.py`, the canonical Task 4 entry point, and both shared tests with `/home/mingo/mingo-computing/.venv/bin/python -m py_compile` — exit 0. Log: `/home/mingo/l003-append-lake-validation-20261208/compile.log`.
- Ran the same three L-002 focused suites with one BLAS/MKL/OMP thread: `test_essential_fitted_lake.py`, `test_essential_task4.py`, and `test_task4_fit_closure.py` — **38 passed in 4.66 s**, exit 0. The suite exercised distinct synthetic appends, concurrent duplicate collision, unmarked/foreign-station/orphan rejection, injected interrupted publication, and the actual Task 4 append CLI. Log: `/home/mingo/l003-append-lake-validation-20261208/focused_tests.log`.

## Pinned real and simulated artifacts

All eight source files below were hashed before and after validation and remained unchanged:

| Input | SHA-256 |
|---|---|
| L-002 real fitted product, `/home/mingo/l002-direct-lake-validation-20261208/lake/FITTED_LAKE/fitted_mi0126317171353.parquet` | `65e66ebc004ab12e810dd616270879d280ded9e227a47f67b9720b835fa1bae9` |
| L-002 manifest, same directory, `fitted_mi0126317171353.complete.json` | `f6acd6839d9b4666600a87d9049221c7c6dff1d1fc2fdc01593d2159fac967fa` |
| E009-R same-name, different-generation baseline Parquet, `/home/mingo/e009-task4-essential-20261208/output/fitted_mi0126317171353.parquet` | `0cb450f5971aa9ce3c7712b6bfae6dcfe29542710b1708589d41693336043457` |
| E009-R manifest, `/home/mingo/e009-task4-essential-20261208/output/complete.json` | `fe8237a3ebaf72b7970d47a5a597dec05405eedfebdc3a3cb2347b95c42b164a` |
| S003 no-slew station 0 fitted Parquet, `/home/mingo/s003-geometry-truth-20261208/no_slew/lake/FITTED_LAKE/fitted_mi0000001000000.parquet` | `2463f15ba117f080c25fc755ed1cbde24b2f4d0a7abbe42088b3e2d0a573ca8b` |
| S003 no-slew manifest, same directory, `fitted_mi0000001000000.complete.json` | `23052f3d1aa61607bda49af0f29f9046c0f7a21481a162a9ea6dfaa244d5e3af` |
| S003 rounded-slew station 0 fitted Parquet, `/home/mingo/s003-geometry-truth-20261208/rounded_slew/lake/FITTED_LAKE/fitted_mi0000001000000.parquet` | `de258d9691c64b4a53592581282aaed58382fa51d6a480dc69252e64090b9235` |
| S003 rounded-slew manifest, same directory, `fitted_mi0000001000000.complete.json` | `fe734d6e486d3a69bbd5dae1199702f525534481870af2fe395339fd681d3819` |

## Publication and rejection results

Initialized two fresh, separate scratch roots under `/home/mingo/l003-append-lake-validation-20261208/` using the existing publisher. `real_station1` was initialized from the L-002 real fitted product; `simulated_station0` from the S003 no-slew product. Each root has a marker bound to its canonical root, station (`1` or `0`), contract `essential-fitted-scratch-v1`, and executing checkout `/home/mingo/mingo-step1-essential`; each has a lock file and exactly one matching Parquet/manifest pair. Both copied Parquet and manifest files are byte-identical to their source.

The E009-R product has the same acquisition filename but a different Task 4 generation; append was rejected with `FileExistsError`. The rounded-slew simulation has the same station-0 basename as no-slew but a different `param_hash`; append was rejected with `FileExistsError`. Appending the station-0 no-slew source to the station-1 real lake was rejected with `ValueError: Scratch lake station or checkout mismatch`. The old unmarked L-002 root was rejected by `require_scratch_lake` with `ValueError: Require an initialized experimental scratch lake`. Original sources remained unchanged; target lake file hashes/layouts and marker bindings remained as expected after rejections.

The first local verification helper exited 1 because its assertion compared the caught exception-name string against an exception class object. The underlying duplicate attempt had already raised the required `FileExistsError`; both initial publications and their byte checks had completed. This was a verifier defect, not a product failure. The corrected resume verifier checked the retained copies and remaining cases, exited 0, and did not repeat the duplicate attempt. The captured initial failure transcript is `/home/mingo/l003-append-lake-validation-20261208/append_validation_initial_failure.txt`; the corrected resume output is `/home/mingo/l003-append-lake-validation-20261208/append_validation.log`. Both verifier scripts are retained in that scratch directory. Strict aggregate evidence: [L-003 machine evidence](L003_APPEND_ONLY_FITTED_LAKE_EVIDENCE.json).

This establishes the specified Linux scratch-lake initialization, byte-preserving publication, station/root binding, and fail-closed collision behavior for the tested artifacts. It does not establish crash-durable fsync semantics, protection from adversarial writers that ignore the lock, production migration, or a full Task 5 workflow. No original source or target was replaced. No scientific discrepancy or remaining blocker was observed.

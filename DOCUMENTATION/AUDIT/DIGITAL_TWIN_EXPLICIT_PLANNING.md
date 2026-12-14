# Experimental explicit simulation planning

The production Digital Twin is unchanged. The new pure
`MASTER_STEPS/STEP_SHARED/simulation_plan.py` is a small prototype, not a second
scheduler or a replacement for STEP_FINAL. Its purpose is to test the identity
model before modifying execution.

## Contract

A request explicitly supplies the selected STEP 0 row values and a stable
request ID. Numeric legacy step IDs, row position, publication ID and date are
not used for identity. One batch contains an explicit implementation/environment
identity, master seed, and ten caller-resolved computation configurations.
The selected row provides flux, angular exponent, track count, geometry,
efficiencies and triggers at their respective stages. Other settings, including
effective runtime controls, must be supplied by the caller. STEP 8 requires a
calibration content SHA-256 if its inverse calibration model/path is selected.
The planner validates supported fields using existing config validators but
does not infer defaults, resolve external assets or certify completeness.

A node key hashes its stage, parent **planned node** ID, configuration, seed,
implementation, batch and sharing scope. Identical compatible prefixes within
an explicit share group are represented once. Requests are private by default;
new batches have distinct keys. Fixed seeds are preserved, missing seeds
resolved. Shared Monte Carlo samples are correlated by design. Distinct scopes
are not proof of statistical independence, especially with fixed seeds.

The result is canonical serialized JSON with a plan ID, node mapping and request
targets. It is not a product manifest. Before caching or running real products,
an executor must bind each node to the actual committed parent product and
record its own realization identity. No directory is trusted just because a
planned key exists. No physical hash, final DAT, CSV or publication contract
changes. Do not mix this experimental identity into the final parameter hash.

## Invocation

From the repository root, an explicit JSON specification can be rendered to
stdout without writing or executing any simulation:

```bash
python -m PIPELINE.MINGO_DIGITAL_TWIN.MASTER_STEPS.STEP_SHARED.simulation_plan --spec /absolute/plan_spec.json
```

The specification contains `batch_id`, `implementation_id`, `master_seed`,
`stage_configs` (keys "1" through "10"), and `requests` (each with
`request_id`, `row`, optionally `share_group`). The existing tests include a
small synthetic example of all fields. This is not yet a production YAML/CSV
resolver or an execution-ready scientific configuration.

## Next bounded development

The existing configuration loader and selected pending mesh rows now feed the
planner through the read-only adapter below. Extend the bounded reference
execution from STEP 2 to subsequent scientific stages, then compare the full
seeded chain against the existing path. Only after numerical parity
and measured I/O/runtime benefit, replace selection logic incrementally. Do not
expand legacy mesh repair. P018 remains the sole local execution packet.


## Repository configuration adapter and first numerical execution

The adapter uses the existing YAML loader for all ten stages, discards named
legacy routing/plot controls, preserves chunk size and normalization, and loads
the selected STEP 8 calibration with the existing calibration reader. Its
content hash is captured; kernel defaults and other external dependencies are
not certified by this adapter. Row selection is explicit; published or
assigned rows are rejected. The caller supplies stable request names and an
implementation/environment label. Example (only read the selected CSV):

```bash
python -m PIPELINE.MINGO_DIGITAL_TWIN.MASTER_STEPS.STEP_SHARED.simulation_plan_from_mesh \
  --mesh /absolute/param_mesh.csv --request A=0 --request B=1 \
  --batch-id demo --implementation-id verified-code-and-environment \
  --master-seed 42 --share-group geometry-study
```

The `simulation_reference_prefix.run_prefix(plan_json)` function calls the
existing generation and crossing kernels and returns ephemeral DataFrames
keyed by planned node ID. It uses no registry, directory search or simulation
selection. Each shared generation is computed once; each geometry consumes
its explicit parent. The hard bound of 100,000 total requested generation
plus crossing-input rows keeps it a small reference experiment, not a
production path. It preserves the final-second removal, active-area crossing,
geometry normalization and stage pruning. Tests compare its actual generated
and crossed frames with direct existing-kernel calls using seeded inputs.
The adapter and reference prefix do not write DAT, CSV, or intermediate
products. Persistent product identities, full-chain parity, and execution
integration remain future work.

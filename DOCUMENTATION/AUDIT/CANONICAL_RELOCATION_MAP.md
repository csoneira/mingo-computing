# Canonical Step 1 relocation map

## Historical test target after repository-wide CI review

The original canonical Task 0–4 scripts were copied byte-for-byte from parent
`42d4e85a07a18037d26ba3f78c3434a3e1068ee6` into
`STAGES/STAGE_1/EVENT_DATA/legacy/COIN_TRIGGER/TASK_N/script_N_*.py`.
`git hash-object` matched each original blob ID in the table below: all five
checks passed. The original Task 2 calibration subsample and runtime plot
configs are also preserved under `legacy/CONFIG/TASK_2`. Historical AST and
numerical counterexample tests now target those copied originals. Accepted
Step 1 tests continue to import the canonical Task 0–4 scripts. The legacy
copies have no executable bit, are not imported by the canonical guide and
have no active cron route. This preserves historical regression coverage
without asking the new compact science implementation to implement the
retired wide-schema functions.

Original and accepted candidate blobs are preserved at immutable parent revision `42d4e85a07a18037d26ba3f78c3434a3e1068ee6` and its ancestors. This map identifies the source replaced at each canonical path. Blob IDs use Git SHA-1; a dash means the path did not exist in the parent. Current IDs include only explicit path/default-reference changes. Historical data and manifests were not moved.

| Class | Canonical path | Original canonical blob | Accepted candidate blob | Relocated working blob |
|---|---|---|---|---|
| task source | `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/COIN_TRIGGER/TASK_0/script_0_acq_to_raw.py` | `5336c4ca5a9018360fe344cb81f20253dcc26458` | `599ea392d8be5e4e3fe8563d9c918b71c9ef643c` | `fc6bb6a4fba0a82cba80575cbafe4ad3f9afdb0a` |
| task source | `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/COIN_TRIGGER/TASK_1/script_1_raw_to_clean.py` | `8e6b6425667f8153211ecab28c2d235f761ea8e4` | `62c1f6e76a7644b49dcfe50b3997f60b85e96d62` | `79c688f706858e5fa59e24aa442ff6683b77edcd` |
| task source | `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/COIN_TRIGGER/TASK_2/script_2_clean_to_cal.py` | `bed9e7a2f0f7f1cf1a3356526973c0fad89dbb78` | `51ee77fb9f64ff7e9ff6cf470b64fe7b0f0d3e28` | `53f6b1a4e3dd663976825b813bb5cbc7e8ed789b` |
| task source | `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/COIN_TRIGGER/TASK_3/script_3_cal_to_list.py` | `bc5c822423cd849a8e201d21845f271f2253e734` | `c5ac79a1499015f98da318b2c1abe6073594ad27` | `3720537a6bf7ec69a8f57c926a63a83a81328ac7` |
| task source | `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/COIN_TRIGGER/TASK_4/script_4_list_to_fit.py` | `0ec801c32e0d939b1fe05cd96e8bbb167529e1e0` | `1c682da0cbbc4f06fcd2ccb1ecdf4cd17b81fdbf` | `0ad1d0b63a28519560185ea953961c5f4c4f0d12` |
| guide/ingress | `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/guide_step1.py` | `—` | `9304bff042849e5882017af93638436c15218aed` | `cb79e4129a6705bbc929c6dce1cf6f224a1ca4a5` |
| guide/ingress | `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/ingest_step1.py` | `—` | `4481a5f3d05f91c91ed52161c7633b088380634b` | `199aeb5ac38c629f3f92c8ea6a2da5d11dfb8d44` |
| configuration | `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/TASK_0/config_task_0.yaml` | `0ad7ecfbaded633f21b87fcc1c72b355132b94eb` | `20c97db1a4e046aac643e08995368e932a3976e2` | `20c97db1a4e046aac643e08995368e932a3976e2` |
| configuration | `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/TASK_1/config_filter_parameters_task_1.csv` | `5a9ce5b46ee25393f2abd30d541e5ed2c05f1049` | `5a9ce5b46ee25393f2abd30d541e5ed2c05f1049` | `5a9ce5b46ee25393f2abd30d541e5ed2c05f1049` |
| configuration | `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/TASK_1/config_parameters_task_1.csv` | `580d0d8535d6549b92c606355953b8efa171f6ec` | `580d0d8535d6549b92c606355953b8efa171f6ec` | `580d0d8535d6549b92c606355953b8efa171f6ec` |
| configuration | `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/TASK_2/config_calibration_subsample_task_2.yaml` | `8dfff6c937cc61337ede219edc5383bdebd23516` | `b9f09df2f000537547ed2f600c964d7610002732` | `b9f09df2f000537547ed2f600c964d7610002732` |
| configuration | `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/TASK_2/config_filter_parameters_task_2.csv` | `5b05d4b301b8da4058b0ce433a5abcb376b6b95c` | `5b05d4b301b8da4058b0ce433a5abcb376b6b95c` | `5b05d4b301b8da4058b0ce433a5abcb376b6b95c` |
| configuration | `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/TASK_2/config_parameters_task_2.csv` | `e1f928eb190b0cbdc8e9991b898ce99999d610d2` | `e1f928eb190b0cbdc8e9991b898ce99999d610d2` | `e1f928eb190b0cbdc8e9991b898ce99999d610d2` |
| configuration | `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/TASK_2/config_task_2.yaml` | `ca00906d520e58be79795086ec2b9c79cdb0d8d0` | `b56d82da66ba7224d0dd6c12d3bf71fbc2a4f5b7` | `33c23d35b8e498294beb0be64480b8c114c16039` |
| configuration | `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/TASK_3/config_filter_parameters_task_3.csv` | `e3eaaaeba273c565cab1c92db924d24d32b946fe` | `e3eaaaeba273c565cab1c92db924d24d32b946fe` | `e3eaaaeba273c565cab1c92db924d24d32b946fe` |
| configuration | `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/TASK_3/config_parameters_task_3.csv` | `710d06c138c1c65ed5788bd073240d7c61447d2a` | `710d06c138c1c65ed5788bd073240d7c61447d2a` | `710d06c138c1c65ed5788bd073240d7c61447d2a` |
| configuration | `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/TASK_3/config_task_3.yaml` | `db18ee68a283c41d912d6eb61605b71a80dc26a2` | `db18ee68a283c41d912d6eb61605b71a80dc26a2` | `db18ee68a283c41d912d6eb61605b71a80dc26a2` |
| configuration | `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/TASK_4/config_filter_parameters_task_4.csv` | `—` | `b601fee7cee84e88d5869349b9301b7a25e0d6dc` | `b601fee7cee84e88d5869349b9301b7a25e0d6dc` |
| configuration | `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/TASK_4/config_parameters_task_4.csv` | `5ac3920fb32a8296ef1a2a07dde85f8c9888f2ad` | `5ac3920fb32a8296ef1a2a07dde85f8c9888f2ad` | `5ac3920fb32a8296ef1a2a07dde85f8c9888f2ad` |
| configuration | `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/TASK_4/config_task_4.yaml` | `c2736306ed151a418d17f4dcf465e4ea1ed884f0` | `914eb587a69a3da01cc05cbc2194d65c86deb49c` | `914eb587a69a3da01cc05cbc2194d65c86deb49c` |
| configuration | `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/config_physics.yaml` | `—` | `3f248ec8c16e2c6052771f4b94fa8af21a02cd29` | `3f248ec8c16e2c6052771f4b94fa8af21a02cd29` |
| configuration | `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/config_step_1.yaml` | `ebf55c6513997a15819665a47ef57d29e169c03f` | `b82fe19a9419e2e4427dece4df3fd11226e0d901` | `b82fe19a9419e2e4427dece4df3fd11226e0d901` |

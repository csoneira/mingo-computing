# P030 execution — trace P029 probe losses through Tasks 0–3

- Agent: Codex; branch develop. Starting local revision b171c1d5e9771bd09c2d4923ebc9d3081c1eadb0, synchronized revision/source 2aed7d6974f6e5b57b9c5ad5fd405a035f37a6e5. Packet P030. Remote main 3aeb057e9ba5c96e717abb2c507926c99232e20e and test f5e0ef7745486d92ba5f8b3dcfbbe2718719b7c3 remained unchanged at postflight.
- Shared P022 CPython 3.12.3 used. Frozen lock SHA 41061c2f12a8a80d9e66427afe58104723c2352e9794e889c8a277e595fe8bd1; inventory exact 102-entry set match. A byte-order-sensitive cmp initially differed; no package/version differences. Workspace guard passed before and after; checkout clean including ignored files. P029 output hashes matched preflight snapshots; trace also recorded reader unchanged verification.
- Exact prior acquisitions/products: real mi0126317171353, 12,137 listed rows, product raw 9d3b4ccfc225c2d8454a878bfab5284b816fb648a8b2b1ce030513ac9e318c4f; cleaned 8b8015ad085aebea0324c4a4509372530433f595c4ab7bddd6c12bb466ba0e8d; calibrated 6f10cb7a6a6da3346a6c54a8d7e341a8f6c7734657cb0f9e2558ec658550ca2a; listed 52415b64fa6e88d1c1e9cc8e28e6d3cbeb7073be94abdd424e469fcb45272c09. MC mi0000001000000, 49,700 rows, raw 989a0841235b3d1bcb2b1508a34063f906ee5cb5693fa6aa3ca54a0093c88420; cleaned 8e213c5d7ee83eb6c9bbab7c0ceed84e0c91f07f0b7d674723b2f167c6f3e7ed; calibrated fa56157b91446bbc99b1fa4d4785f0adfd5de935af60fd892999d00bf2f73aa5; listed 313e28f39a5f435613f10d4ce6d1153ffb422fd734ca6c7adff4a824d58f5ec0. Exact P029 study/fits hashes and four per-acquisition product hashes are retained in external trace.json.
- Focused invocation: permanent interpreter, -B -m pytest -q -p no:cacheprovider --basetemp <external fresh path> PIPELINE/MINGO_COMPARISONS/MINGO_SIMULATION_VS_DATA/ANGULAR_EFFICIENCY_FIT/tests. Exit 0; 11 passed, pytest 2.89 s (command 3.669 s). Trace CLI exit 0 in 1.029 s. Outputs: /home/mingo/mingo-workspace/development/scratch/P030/run_001/trace/{probe_loss_trace.csv,trace.json}; logs, inventory and pre/post snapshots in run_001.
- Counts are denominator; each paired value is present PRE/POS:
  - real P1 n532: T0 495/495, T1 495/484, T2 470/320, T3 320/320; first loss T0 PRE 37; largest T2 POS 150.
  - real P2 n689: 670/670, 670/656, 629/436, 436/436; first T0 PRE 19; largest T2 POS 193.
  - real P3 n652: 627/627, 627/626, 610/446, 446/446; first T0 PRE 25; largest T2 POS 164.
  - real P4 n485: 393/393, 393/388, 377/265, 265/265; first T0 PRE 92; largest T2 POS 112.
  - MC P1 n807: 724/724, 723/723, 723/307, 307/307; first T0 PRE 83; largest T2 POS 416.
  - MC P2 n987: 945/945, 945/945, 943/409, 409/409; first T0 PRE 42; largest T2 POS 534.
  - MC P3 n930: 871/871, 871/871, 868/416, 416/416; first T0 PRE 59; largest T2 POS 452.
  - MC P4 n673: 508/508, 507/507, 505/256, 256/256; first T0 PRE 165; largest T2 POS 249.
- No unexplained denominator/numerator, local PRE&condition=POS, predecessor projection, task row identity, or Task3 probe-mask mismatch. Task0 PRE is finite nonzero recorded measurement occupancy, not true crossing. Most selected-population loss occurs at Task2 POS, but this is stage attribution only; no causal explanation within the filter and no inference about intrinsic detector efficiency. Real trigger/HV unknown. No truth matching, source edits, plots, production/reconstruction changes.
- Timing: tests 3.669 s command; trace 1.029 s; total agent overhead not separately measured. Next actor ChatGPT to review stage attribution and decide next qualified step.
- Handoff timestamp: 2026-12-15T13:26:45+02:00.

# Codex P038 result

Packet: [P038](../AUDIT/packets/P038.md). 2026-12-15T15:39:58+02:00; develop test source 3f9e7d91793ef46a92cc4452bb86b79b1eef795f. Modified-test exact-source Essential CI 49551795455 and Simulation CI 49551795332 passed; no local pytest. Reused P037/run_001 sweep (source 831ddbe43bf1104191ea0a9b94a6dd1e8e1e4a86), exit 0, 622 ms. Report SHA-256 c6dc3d81acca95f2650e5c983554efa1541ff31618e3f372eac3a71548b21413; stdout SHA-256 1e59c1c718c2ca72b7d5132d64c443cf3d0fc93912d5be5c9b951e68b8a9d098. Workspace guards pass; hashes unchanged. ```csv
dataset,station,acquisition,task,events,PRE_bits,POS_bits,fraction
real,1,mi0126317171353,0,12137,202489,202421,0.9996641792887515
real,1,mi0126317171353,1,12137,101206,89730,0.8866075133885343
real,1,mi0126317171353,2,12137,40451,25057,0.6194408049244765
real,1,mi0126317171353,3,12137,23975,23970,0.9997914494264859
real,1,mi0126317171353,4,12137,12055,12055,1.0
simulation,0,mi0000001000000,0,49700,1364825,1364825,1.0
simulation,0,mi0000001000000,1,49700,346081,346028,0.9998468566607239
simulation,0,mi0000001000000,2,49700,162740,83264,0.5116381958952931
simulation,0,mi0000001000000,3,49700,79853,79847,0.9999248619338034
simulation,0,mi0000001000000,4,49700,49694,49694,1.0
```
The new test asserts blank retention for pending and failed rows. A local comparison stopped on report-rounded versus log-full-precision ratios; original evidence is unchanged, and rows above are verbatim from stdout. Historical products only; no source or production edits. Next: ChatGPT review.

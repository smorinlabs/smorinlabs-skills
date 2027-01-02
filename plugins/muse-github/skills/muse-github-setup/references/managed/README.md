# Recognized Claude Action installations

`snapshots.json` records exact PR-review/follow-up/fix templates from Muse GitHub
0.5.0 (`091b70882f60144975fbc89f93fe3afd612bfa3e`), 0.5.1
(`529fbb842cec582e74f377efc39ac937ac981fd5`), 0.5.2
(`9e79c0e381aafae495ef32461acdabe2967ad309`), 0.6.0
(`3d74ee36978044e0f2aedd066e4d591415b8fe39`, prior `muse-spark-1.3-contributor`
default), the 0.7.0 `muse_ci.py` (`80deeb86733f4b16e9e0b6886cf31bcc5790bf83`), the
only one of these templates changed in 0.7.1, and the 0.7.1 `muse_ci.py` and
`policy.json` (`c607584`), the two changed in 0.8.0. `audit-triage.json` records exact
0.6.0 audit-triage templates and the 0.7.0 and 0.7.1 `runtime.py`, its copy of `muse_ci.py`.
Identical versions are stored once. The installer renders these with the
existing installation model and requested organization before comparing bytes.
Only exact matches may be updated. Local modifications still require reviewed
reconciliation. These are update baselines, not templates to install.

# StepVerify — source

| Field | Value |
|---|---|
| Dataset | https://huggingface.co/datasets/eth-nlped/stepverify (code: https://github.com/eth-lre/verify-then-generate) |
| Revision | `c80445dd89bb21fab744d6284ea28a2e0cf5791b` |
| Files | `stepverify.json` |
| License | Not stated on the dataset card (builds on MathDial, CC BY 4.0). Used for a student project; the user accepted this on 2026-11-29 |
| Downloaded | 2026-11-29 |
| Paper | Daheim, Macina, Kapur, Gurevych, Sachan — "Stepwise Verification and Remediation of Student Reasoning Errors with Large Language Model Tutors", EMNLP 2024 (arXiv 2407.09136) |
| Why | Phase-1/2 back-loop: replacement candidate for BRIDGE (BRIDGE drills mostly not diagnosable; data report Q14–Q16) |

Download (re-runnable):

```bash
curl -sfL -o data/raw/stepverify/stepverify.json \
  https://huggingface.co/datasets/eth-nlped/stepverify/resolve/c80445dd89bb21fab744d6284ea28a2e0cf5791b/stepverify.json
```

SHA-256:

```
335351285ae4b58176a671e6590d5ca29448df98f6b59c2ab8e5598cc8106cbf  stepverify.json
```

Citation:

```bibtex
@inproceedings{daheim-etal-2024-stepwise,
  title     = {Stepwise Verification and Remediation of Student Reasoning Errors with Large Language Model Tutors},
  author    = {Daheim, Nico and Macina, Jakub and Kapur, Manu and Gurevych, Iryna and Sachan, Mrinmaya},
  booktitle = {Proceedings of the 2024 Conference on Empirical Methods in Natural Language Processing},
  year      = {2024}
}
```

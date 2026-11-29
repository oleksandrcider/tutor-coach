# MathDial — source

| Field | Value |
|---|---|
| Repository | https://github.com/eth-nlped/mathdial (also https://huggingface.co/datasets/eth-nlped/mathdial) |
| Commit | `600350952cf11f9d7e745df059b4e5723b34aa6e` (2026-11-09) |
| Files | `data/train.jsonl`, `data/test.jsonl` |
| License | CC BY 4.0 (README "License" section; earlier README versions said CC BY-SA 4.0). Word problems from GSM8K (MIT) |
| Downloaded | 2026-11-29 |
| Paper | Macina et al., Findings of EMNLP 2023 — "MathDial: A Dialogue Tutoring Dataset with Rich Pedagogical Properties Grounded in Math Reasoning Problems" |
| Why | Phase-2 back-loop for slice S1: BRIDGE drills are mostly not diagnosable from their 4-turn context (data report Q14–Q15) |

Download (re-runnable):

```bash
B=https://raw.githubusercontent.com/eth-nlped/mathdial/600350952cf11f9d7e745df059b4e5723b34aa6e
for f in train test; do curl -sfL -o data/raw/mathdial/$f.jsonl "$B/data/$f.jsonl"; done
```

SHA-256:

```
d6135869c02dccf8d14756fa2f0367c5352922bb263ec22dc0eeace4da815d43  train.jsonl
3ec54ee8ab921dc6191bf5e2ee766d4e7916b4264394eb17a6be9b3fe486e50b  test.jsonl
```

Citation:

```bibtex
@inproceedings{macina-etal-2023-mathdial,
  title     = {MathDial: A Dialogue Tutoring Dataset with Rich Pedagogical Properties Grounded in Math Reasoning Problems},
  author    = {Macina, Jakub and Daheim, Nico and Chowdhury, Sankalan and Sinha, Tanmay and Kapur, Manu and Gurevych, Iryna and Sachan, Mrinmaya},
  booktitle = {Findings of the Association for Computational Linguistics: EMNLP 2023},
  pages     = {5602--5621},
  year      = {2023}
}
```

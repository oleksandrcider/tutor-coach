# BRIDGE — source

| Field | Value |
|---|---|
| Repository | https://github.com/rosewang2008/bridge |
| Commit | `a5b1d426ce517e0aeb4b7b2a64e842501c98e38f` (2024-07-21) |
| Files | `dataset/train.json`, `dataset/validation.json`, `dataset/test.json` |
| License | MIT (repository LICENSE) |
| Downloaded | 2026-11-29 |
| Paper | Wang et al., NAACL 2024 — "Bridging the Novice-Expert Gap via Models of Decision-Making: A Case Study on Remediating Math Mistakes" |

Download (re-runnable):

```bash
B=https://raw.githubusercontent.com/rosewang2008/bridge/a5b1d426ce517e0aeb4b7b2a64e842501c98e38f
for f in train validation test; do curl -sfL -o data/raw/bridge/$f.json "$B/dataset/$f.json"; done
```

SHA-256:

```
870fa10d299711d315718d1995f234988582d7168fa9c054c267ededd89ba260  train.json
1d87ffece5fba05b6f5e91a2bcd0e5d556afb00973dd47e09969c875576bf327  validation.json
7c1f5eccce6f635924ca495439c7a9d70885c73122dd4caf8ad9066c657265e9  test.json
```

Citation:

```bibtex
@inproceedings{wang-etal-2024-bridging,
    title = {Bridging the Novice-Expert Gap via Models of Decision-Making: A Case Study on Remediating Math Mistakes},
    author = {Wang, Rose E. and Zhang, Qingyang and Robinson, Carly and Loeb, Susanna and Demszky, Dorottya},
    booktitle = "Proceedings of the 2024 Conference of the North American Chapter of the Association for Computational Linguistics",
    month = jul,
    year = "2024",
    publisher = "Association for Computational Linguistics",
}
```

Files in this folder are read-only; never edit them. Cleaning happens in `scripts/prepare_data.py` → `data/processed/`.

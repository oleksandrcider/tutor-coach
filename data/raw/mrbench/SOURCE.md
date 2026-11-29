# MRBench — source

| Field | Value |
|---|---|
| Repository | https://github.com/kaushal0494/UnifyingAITutorEvaluation |
| Commit | `bbef521ddb875f2cc8a5ee798f4066965a7cfd8a` (2026-03-02) |
| Files | `MRBench/MRBench_V1.json`, `MRBench/MRBench_V2.json`, `BEA_Shared_Task_2025_Datasets/mrbench_v3_devset.json`, `BEA_Shared_Task_2025_Datasets/mrbench_v3_testset.json` |
| License | CC BY-SA 4.0 (stated in the repository README; no LICENSE file). Attribution required; derivative datasets must use the same license |
| Downloaded | 2026-11-29 |
| Paper | Maurya et al., NAACL 2025 — "Unifying AI Tutor Evaluation: An Evaluation Taxonomy for Pedagogical Ability Assessment of LLM-Powered AI Tutors" |

Versions (from the README): V1 = 192 dialogues, 8 dimensions (paper); V2 = 200 dialogues, 8 dimensions; V3 = 300 dialogues, includes V1/V2, the added examples annotated on 4 dimensions only (BEA 2025 shared task data).

Download (re-runnable):

```bash
M=https://raw.githubusercontent.com/kaushal0494/UnifyingAITutorEvaluation/bbef521ddb875f2cc8a5ee798f4066965a7cfd8a
curl -sfL -o data/raw/mrbench/MRBench_V1.json "$M/MRBench/MRBench_V1.json"
curl -sfL -o data/raw/mrbench/MRBench_V2.json "$M/MRBench/MRBench_V2.json"
curl -sfL -o data/raw/mrbench/mrbench_v3_devset.json "$M/BEA_Shared_Task_2025_Datasets/mrbench_v3_devset.json"
curl -sfL -o data/raw/mrbench/mrbench_v3_testset.json "$M/BEA_Shared_Task_2025_Datasets/mrbench_v3_testset.json"
```

SHA-256:

```
77a33ab81ca9c773d22faee2be7a7bb43b203a06497a5daa35d715f9ada3a6f3  MRBench_V1.json
a8792225075533d15c23e1c903d0c649f19708ee93f5c3d8267eaa6ab623aac1  MRBench_V2.json
a395feab801de50d44b73e1e9b88f84824a1f1d92e15ae86842d90c2b6dbf33c  mrbench_v3_devset.json
5a73434fd9e1dfc73026e146d3709f95f2483a51a5e5b354bc96d981448d92cd  mrbench_v3_testset.json
```

Citation:

```bibtex
@inproceedings{maurya-etal-2025-unifying,
    title = "Unifying {AI} Tutor Evaluation: An Evaluation Taxonomy for Pedagogical Ability Assessment of {LLM}-Powered {AI} Tutors",
    author = "Maurya, Kaushal Kumar and Srivatsa, Kv Aditya and Petukhova, Kseniia and Kochmar, Ekaterina",
    booktitle = "Proceedings of the 2025 Conference of the Nations of the Americas Chapter of the Association for Computational Linguistics: Human Language Technologies (Volume 1: Long Papers)",
    year = "2025",
    address = "Albuquerque, New Mexico",
    publisher = "Association for Computational Linguistics",
    url = "https://aclanthology.org/2025.naacl-long.57/",
    doi = "10.18653/v1/2025.naacl-long.57",
    pages = "1234--1251",
}
```

Files in this folder are read-only; never edit them. Cleaning happens in `scripts/prepare_data.py` → `data/processed/`.

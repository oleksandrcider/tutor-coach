"""Phase-2 audit of MRBench (data/raw/mrbench): V1, V2, BEA-2025 v3 dev and test. Read-only.

Run: uv run python scripts/audit_mrbench.py
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from audit_common import (
    FIGURES,
    RAW,
    describe,
    distribution,
    load_json,
    normalize,
    print_dist,
    save_stats,
    word_count,
)

FILES = {
    "V1": "MRBench_V1.json",
    "V2": "MRBench_V2.json",
    "v3_dev": "mrbench_v3_devset.json",
    "v3_test": "mrbench_v3_testset.json",
}
UUID_ID = re.compile(r"^\d+-[0-9a-f]{8}-")  # MathDial-style ids, e.g. "221-362eb11a-..."
TURN = re.compile(r"(?:^|\n)\s*(Tutor|Student)\s*:", re.IGNORECASE)
KEY_DIMS = ["Mistake_Identification", "Mistake_Location", "Providing_Guidance", "Actionability"]


def responses(record: dict) -> dict:
    """V1/V2 use 'anno_llm_responses', v3 uses 'tutor_responses'."""
    return record.get("anno_llm_responses") or record.get("tutor_responses") or {}


def source_of(record: dict) -> str:
    if record.get("Data"):
        return record["Data"]
    return "MathDial (inferred from id)" if UUID_ID.match(record["conversation_id"]) else "other source, not MathDial (inferred from id)"


def audit_version(name: str, data: list[dict]) -> dict:
    st: dict = {"file": FILES[name], "dialogs": len(data)}
    st["record_keys"] = dict(Counter(k for r in data for k in r))
    ids = Counter(r["conversation_id"] for r in data)
    st["unique_conversation_ids"] = len(ids)
    st["duplicate_ids"] = {k: v for k, v in ids.items() if v > 1}
    hist = Counter(normalize(r["conversation_history"]) for r in data)
    st["exact_duplicate_histories"] = sum(v - 1 for v in hist.values() if v > 1)
    st["source"] = dict(Counter(source_of(r) for r in data))
    if any("Split" in r for r in data):
        st["split_field"] = dict(Counter(r.get("Split") for r in data))
    st["history_turns"] = describe([len(TURN.findall(r["conversation_history"])) for r in data])
    st["history_words"] = describe([word_count(r["conversation_history"]) for r in data])

    resp = [(r, tutor, x) for r in data for tutor, x in responses(r).items()]
    st["responses"] = len(resp)
    st["responses_per_dialog"] = describe([len(responses(r)) for r in data])
    st["tutors"] = dict(Counter(t for _, t, _ in resp))
    st["response_words"] = describe([word_count(x.get("response", "")) for _, _, x in resp])
    st["responses_with_annotation"] = sum(1 for _, _, x in resp if x.get("annotation"))
    dims = Counter(k for _, _, x in resp for k in (x.get("annotation") or {}))
    st["annotation_dimensions"] = dict(dims)
    st["dims_per_annotated_response"] = dict(Counter(len(x["annotation"]) for _, _, x in resp if x.get("annotation")))
    st["label_distribution"] = {d: distribution([x["annotation"][d] for _, _, x in resp
                                                 if x.get("annotation") and d in x["annotation"]]) for d in dims}
    st["label_distribution_by_tutor_group"] = {}
    for group, members in {"Expert": {"Expert"}, "Novice": {"Novice"},
                           "LLMs": set(st["tutors"]) - {"Expert", "Novice"}}.items():
        st["label_distribution_by_tutor_group"][group] = {
            d: distribution([x["annotation"][d] for _, t, x in resp
                             if t in members and x.get("annotation") and d in x["annotation"]])
            for d in KEY_DIMS if d in dims
        }
    st["annotator_agreement"] = "not available: one gold label per response, no per-annotator labels in the files"
    return st


def compare_versions(data: dict[str, list[dict]]) -> dict:
    ids = {k: {r["conversation_id"] for r in v} for k, v in data.items()}
    out = {
        "V1_in_V2": len(ids["V1"] & ids["V2"]), "V1_size": len(ids["V1"]),
        "V2_in_v3_dev": len(ids["V2"] & ids["v3_dev"]), "V2_size": len(ids["V2"]),
        "v3_dev_in_v3_test": len(ids["v3_dev"] & ids["v3_test"]),
        "v3_dev_only": len(ids["v3_dev"] - ids["V2"]),
    }
    hist = {k: {normalize(r["conversation_history"]) for r in v} for k, v in data.items()}
    out["v3_dev_test_shared_histories"] = len(hist["v3_dev"] & hist["v3_test"])
    # do labels for the same (dialog, tutor, dimension) agree between V2 and v3_dev?
    v2 = {(r["conversation_id"], t): x.get("annotation", {}) for r in data["V2"] for t, x in responses(r).items()}
    same = diff = 0
    for r in data["v3_dev"]:
        for t, x in responses(r).items():
            old = v2.get((r["conversation_id"], t))
            if old is None:
                continue
            for d, v in (x.get("annotation") or {}).items():
                if d in old:
                    same += old[d] == v
                    diff += old[d] != v
    out["V2_vs_v3_dev_same_labels"] = {"same": same, "different": diff}
    return out


def main() -> None:
    data = {k: load_json(RAW / "mrbench" / f) for k, f in FILES.items()}
    stats = {"dataset": "MRBench", "source": "data/raw/mrbench", "versions": {}}
    for name, d in data.items():
        stats["versions"][name] = audit_version(name, d)
    stats["version_relations"] = compare_versions(data)

    # dialogs per source in v3_dev that have a Novice response (the only human novice replies)
    novice_by_source = defaultdict(int)
    for r in data["v3_dev"]:
        if "Novice" in responses(r):
            novice_by_source[source_of(r)] += 1
    stats["v3_dev_novice_dialogs_by_source"] = dict(novice_by_source)

    # the part this project uses: v3_dev MathDial dialogs (labelled, 4 key dimensions)
    md = [r for r in data["v3_dev"] if source_of(r).startswith("MathDial")]
    md_resp = [x for r in md for x in responses(r).values() if x.get("annotation")]
    stats["v3_dev_mathdial"] = {
        "dialogs": len(md), "responses": len(md_resp),
        "label_distribution": {d: distribution([x["annotation"][d] for x in md_resp if d in x["annotation"]])
                               for d in KEY_DIMS},
        "v2_mathdial_dialogs_with_revealing_answer": sum(
            1 for r in data["V2"] if source_of(r).startswith("MathDial")
            and any("Revealing_of_the_Answer" in (x.get("annotation") or {}) for x in responses(r).values())),
    }

    path = save_stats("mrbench", stats)

    # figure: key dimensions in v3_dev, Expert vs Novice vs LLMs
    FIGURES.mkdir(parents=True, exist_ok=True)
    v3 = stats["versions"]["v3_dev"]["label_distribution_by_tutor_group"]
    labels = ["Yes", "To some extent", "No"]
    fig, axes = plt.subplots(1, len(KEY_DIMS), figsize=(14, 3.2), sharey=True)
    for ax, dim in zip(axes, KEY_DIMS):
        groups = list(v3)
        bottom = [0.0] * len(groups)
        for lab, color in zip(labels, ["#3b6ea8", "#9ec1e6", "#d9d9d9"]):
            vals = [next((x["pct"] for x in v3[g][dim] if x["label"] == lab), 0.0) for g in groups]
            ax.bar(groups, vals, bottom=bottom, color=color, label=lab)
            bottom = [b + v for b, v in zip(bottom, vals)]
        ax.set_title(dim.replace("_", " "), fontsize=9)
    axes[0].set_ylabel("% of responses")
    handles, names = axes[-1].get_legend_handles_labels()
    fig.legend(handles, names, fontsize=8, loc="upper right", ncol=3, frameon=False)
    fig.suptitle("MRBench v3 dev: label shares by tutor group", fontsize=10)
    fig.tight_layout()
    fig.savefig(FIGURES / "mrbench_v3_dev_key_dims.png", dpi=130)
    plt.close(fig)

    for name, st in stats["versions"].items():
        print(f"\n===== {name}: {st['dialogs']} dialogs, {st['responses']} responses, "
              f"{st['responses_with_annotation']} annotated; source={st['source']}")
        print(f"  tutors={st['tutors']}")
        print(f"  dims={st['annotation_dimensions']} per-response={st['dims_per_annotated_response']}")
        print(f"  history_turns={st['history_turns']} history_words={st['history_words']}")
        print(f"  response_words={st['response_words']}; duplicate ids={len(st['duplicate_ids'])}, "
              f"duplicate histories={st['exact_duplicate_histories']}")
        if name == "v3_dev":
            for d, dist in st["label_distribution"].items():
                print_dist(f"  {d}", dist)
            for g, dd in st["label_distribution_by_tutor_group"].items():
                print(f"  {g}: " + "; ".join(f"{d}=" + ",".join(f"{x['label']}:{x['pct']}" for x in v)
                                             for d, v in dd.items()))
    print(f"\nVersion relations: {stats['version_relations']}")
    print(f"v3_dev Novice dialogs by source: {stats['v3_dev_novice_dialogs_by_source']}")
    print(f"\nStats -> {path}")


if __name__ == "__main__":
    main()

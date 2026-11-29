"""Phase-2 audit of BRIDGE (data/raw/bridge). Read-only; writes stats JSON and figures.

Run: uv run python scripts/audit_bridge.py
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from itertools import combinations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from audit_common import (
    FIGURES,
    RAW,
    describe,
    distribution,
    jaccard,
    load_json,
    normalize,
    print_dist,
    save_stats,
    word_count,
)

SPLITS = ["train", "validation", "test"]
LABEL_FIELDS = {"e": "error type", "z_what": "strategy", "z_why": "intention"}
CANONICAL = re.compile(r"^[a-z]+([_-][a-z]+)*$")  # e.g. "guess", "right-idea", "ask_question"

NO_MISTAKE = re.compile(r"(not|n't|no) (make |made )?(a |an )?(mistake|error)|no mistake|no error|is correct|"
                        r"not wrong|correct answer|answered question|understands|tutor (is incorrect|made)", re.IGNORECASE)
SESSION_END = re.compile(r"end|ending|stop|unresponsive|has to go|needs to go|had to go|leave|another language|"
                         r"didn't ask", re.IGNORECASE)
AFFIRMING_START = re.compile(r"^\s*(correct|that's (right|correct)|that is (right|correct)|yes|great job|"
                             r"good job|well done|excellent|perfect|you got it)\b", re.IGNORECASE)


def label_kind(value: str) -> str:
    return "canonical" if CANONICAL.match(value.strip()) else "free_text"


def free_text_category(value: str) -> str:
    """Heuristic grouping of free-text error labels (keyword rules; see report for the raw strings)."""
    if NO_MISTAKE.search(value):
        return "no_mistake"
    if SESSION_END.search(value):
        return "session_logistics"
    return "other"


def cohen_kappa(pairs: list[tuple[str, str]]) -> float | None:
    """Cohen's kappa over (annotation A, annotation B) pairs."""
    if not pairs:
        return None
    n = len(pairs)
    po = sum(a == b for a, b in pairs) / n
    ca, cb = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    pe = sum(ca[k] * cb.get(k, 0) for k in ca) / (n * n)
    return round((po - pe) / (1 - pe), 3) if pe < 1 else None


def turns_text(turns: list[dict]) -> str:
    return "\n".join(f"{t.get('user', '?')}: {t.get('text', '')}" for t in turns)


def load() -> list[dict]:
    rows = []
    for split in SPLITS:
        for r in load_json(RAW / "bridge" / f"{split}.json"):
            rows.append({**r, "_split": split})
    return rows


def main() -> None:
    rows = load()
    stats: dict = {"dataset": "BRIDGE", "source": "data/raw/bridge"}

    # --- size, ids, sessions --------------------------------------------------------------
    stats["rows_per_split"] = dict(Counter(r["_split"] for r in rows))
    stats["rows_total"] = len(rows)
    ids = Counter(r["c_id"] for r in rows)
    stats["unique_c_id"] = len(ids)
    stats["duplicate_c_id"] = {k: v for k, v in ids.items() if v > 1}
    sessions = defaultdict(set)
    for r in rows:
        sessions[r["c_id"].split("_")[0]].add(r["_split"])
    per_session = Counter(r["c_id"].split("_")[0] for r in rows)
    stats["sessions"] = {
        "unique_sessions": len(per_session),
        "items_per_session": describe(list(per_session.values())),
        "sessions_with_multiple_items": sum(1 for v in per_session.values() if v > 1),
        "sessions_spanning_splits": sum(1 for v in sessions.values() if len(v) > 1),
        "items_in_sessions_spanning_splits": sum(per_session[s] for s, v in sessions.items() if len(v) > 1),
    }

    # --- fields, nulls ---------------------------------------------------------------------
    fields = sorted({k for r in rows for k in r if not k.startswith("_")})
    stats["fields"] = fields
    stats["empty_per_field"] = {f: sum(1 for r in rows if r.get(f) in (None, "", [], {})) for f in fields}

    # --- lengths ---------------------------------------------------------------------------
    stats["lengths"] = {
        "c_h_turns": describe([len(r["c_h"]) for r in rows]),
        "c_h_words": describe([word_count(turns_text(r["c_h"])) for r in rows]),
        "c_r_turns": describe([len(r["c_r"]) for r in rows]),
        "c_r__turns": describe([len(r["c_r_"]) for r in rows]),
        "c_r__words": describe([word_count(turns_text(r["c_r_"])) for r in rows]),
    }
    stats["last_c_h_turn_by"] = dict(Counter(r["c_h"][-1].get("user") if r["c_h"] else None for r in rows))

    # --- labels ----------------------------------------------------------------------------
    stats["labels"] = {}
    for field, meaning in LABEL_FIELDS.items():
        values = [r[field] for r in rows]
        kinds = Counter(label_kind(v) for v in values)
        canonical = [v for v in values if label_kind(v) == "canonical"]
        free = [v for v in values if label_kind(v) == "free_text"]
        stats["labels"][field] = {
            "meaning": meaning,
            "canonical_vs_free_text": dict(kinds),
            "canonical_distribution": distribution(canonical),
            "canonical_distribution_by_split": {
                s: distribution([r[field] for r in rows if r["_split"] == s and label_kind(r[field]) == "canonical"])
                for s in SPLITS
            },
            "free_text_values": dict(Counter(free).most_common()),
        }
    free_e = [r["e"] for r in rows if label_kind(r["e"]) == "free_text"]
    stats["labels"]["e"]["free_text_categories"] = dict(Counter(free_text_category(v) for v in free_e))

    # items where all three labels are canonical = usable as drills with full expert decision
    usable = [r for r in rows if all(label_kind(r[f]) == "canonical" for f in LABEL_FIELDS)]
    stats["items_all_labels_canonical"] = {"count": len(usable),
                                           "by_split": dict(Counter(r["_split"] for r in usable))}

    # --- expert reply affirms the student (suggests no real mistake) ------------------------
    affirm = [r for r in usable if r["c_r_"] and AFFIRMING_START.search(r["c_r_"][0].get("text", ""))]
    stats["expert_reply_starts_affirming"] = {
        "count": len(affirm),
        "by_error_type": dict(Counter(r["e"] for r in affirm)),
        "by_strategy": dict(Counter(r["z_what"] for r in affirm)),
        "examples": [{"c_id": r["c_id"], "student": r["c_h"][-1]["text"], "expert": r["c_r_"][0]["text"]}
                     for r in affirm[:5]],
    }

    # --- cross-tabs ------------------------------------------------------------------------
    df = pd.DataFrame(usable)
    ct_e_what = pd.crosstab(df["e"], df["z_what"])
    ct_what_why = pd.crosstab(df["z_what"], df["z_why"])
    stats["crosstab_error_x_strategy"] = ct_e_what.to_dict(orient="index")
    stats["crosstab_strategy_x_intention"] = ct_what_why.to_dict(orient="index")
    # how concentrated is the expert strategy per error type? (top strategy share, number of strategies >=10%)
    stats["strategy_spread_per_error_type"] = {
        e: {"n": int(row.sum()), "top_strategy": row.idxmax(), "top_share_pct": float(round(100 * row.max() / row.sum(), 1)),
            "strategies_with_10pct_or_more": int((row / row.sum() >= 0.10).sum())}
        for e, row in ct_e_what.iterrows()
    }

    # --- repeated c_id: same conversation annotated more than once -------------------------
    groups = defaultdict(list)
    for r in rows:
        groups[r["c_id"]].append(r)
    repeated = {k: g for k, g in groups.items() if len(g) > 1}
    same_history = sum(1 for g in repeated.values()
                       if len({normalize(turns_text(r["c_h"])) for r in g}) == 1)
    agreement = {}
    for field in LABEL_FIELDS:
        pairs = [(a[field], b[field]) for g in repeated.values() for a, b in combinations(g, 2)
                 if label_kind(a[field]) == "canonical" and label_kind(b[field]) == "canonical"]
        mentions = Counter(x for p in pairs for x in p)
        agreed = Counter(a for a, b in pairs if a == b)
        agreement[field] = {
            "pairs": len(pairs),
            "percent_agreement": round(100 * sum(a == b for a, b in pairs) / len(pairs), 1) if pairs else None,
            "cohen_kappa": cohen_kappa(pairs),
            # when one annotation says X, share of pairs where the other also says X (specific agreement)
            "specific_agreement_pct": {k: round(100 * 2 * agreed[k] / mentions[k], 1) for k in mentions},
            "most_common_disagreements": [
                {"labels": list(k), "count": v}
                for k, v in Counter(tuple(sorted(p)) for p in pairs if p[0] != p[1]).most_common(10)
            ],
        }
    stats["repeated_c_id"] = {
        "groups": len(repeated),
        "rows_in_groups": sum(len(g) for g in repeated.values()),
        "group_sizes": dict(Counter(len(g) for g in repeated.values())),
        "groups_with_identical_history": same_history,
        "groups_spanning_splits": sum(1 for g in repeated.values() if len({r["_split"] for r in g}) > 1),
        "groups_with_different_expert_reply": sum(1 for g in repeated.values()
                                                  if len({normalize(turns_text(r["c_r_"])) for r in g}) > 1),
        "label_agreement_between_annotations": agreement,
    }

    # --- duplicates (by row, across different c_id) ------------------------------------------
    norm = [normalize(turns_text(r["c_h"])) for r in rows]
    by_hist = defaultdict(set)
    for r, h in zip(rows, norm):
        by_hist[h].add(r["c_id"])
    stats["identical_histories_with_different_c_id"] = sum(1 for v in by_hist.values() if len(v) > 1)
    uniq = {h: next(iter(ids_)) for h, ids_ in by_hist.items()}
    tokens = {h: set(h.split()) for h in uniq}
    near = [(uniq[a], uniq[b], round(jaccard(tokens[a], tokens[b]), 3)) for a, b in combinations(tokens, 2)
            if jaccard(tokens[a], tokens[b]) >= 0.9]
    stats["unique_histories"] = len(uniq)
    stats["near_duplicate_histories_jaccard_ge_0.9"] = {"pairs": len(near), "examples": near[:10]}
    last_student = Counter(normalize(r["c_h"][-1]["text"]) for r in rows if r["c_h"])
    stats["most_common_last_student_turns"] = last_student.most_common(15)

    # --- topics ----------------------------------------------------------------------------
    stats["grade_from_lesson_topic"] = dict(Counter(r["lesson_topic"][:1] for r in rows).most_common())
    stats["unique_lesson_topics"] = len({r["lesson_topic"] for r in rows})

    path = save_stats("bridge", stats)

    # --- figures ---------------------------------------------------------------------------
    FIGURES.mkdir(parents=True, exist_ok=True)
    for field, meaning in LABEL_FIELDS.items():
        dist = stats["labels"][field]["canonical_distribution"]
        free_n = stats["labels"][field]["canonical_vs_free_text"].get("free_text", 0)
        labels = [d["label"] for d in dist] + ["(free text)"]
        counts = [d["count"] for d in dist] + [free_n]
        fig, ax = plt.subplots(figsize=(7, 0.35 * len(labels) + 1))
        ax.barh(labels[::-1], counts[::-1], color=["#9aa0a6"] + ["#3b6ea8"] * len(dist))
        ax.set_title(f"BRIDGE {meaning} ({field}), n={len(rows)}")
        ax.set_xlabel("items")
        for i, c in enumerate(counts[::-1]):
            ax.text(c, i, f" {c}", va="center", fontsize=8)
        fig.tight_layout()
        fig.savefig(FIGURES / f"bridge_{field}.png", dpi=130)
        plt.close(fig)
    fig, ax = plt.subplots(figsize=(10, 4))
    im = ax.imshow(ct_e_what.values, cmap="Blues")
    ax.set_xticks(range(len(ct_e_what.columns)), ct_e_what.columns, rotation=45, ha="right", fontsize=8)
    ax.set_yticks(range(len(ct_e_what.index)), ct_e_what.index, fontsize=8)
    for i in range(ct_e_what.shape[0]):
        for j in range(ct_e_what.shape[1]):
            ax.text(j, i, int(ct_e_what.values[i, j]), ha="center", va="center", fontsize=7)
    ax.set_title(f"BRIDGE error type × expert strategy (items with canonical labels, n={len(usable)})")
    fig.colorbar(im, ax=ax, shrink=0.8)
    fig.tight_layout()
    fig.savefig(FIGURES / "bridge_error_x_strategy.png", dpi=130)
    plt.close(fig)

    # --- console summary -------------------------------------------------------------------
    print(f"BRIDGE rows: {stats['rows_per_split']} total={len(rows)} unique c_id={len(ids)}")
    print(f"Sessions: {stats['sessions']}")
    print(f"Empty per field: {stats['empty_per_field']}")
    print(f"Last c_h turn by: {stats['last_c_h_turn_by']}")
    for k, v in stats["lengths"].items():
        print(f"  {k}: {v}")
    for field, meaning in LABEL_FIELDS.items():
        lab = stats["labels"][field]
        print(f"\n{meaning} ({field}) kinds: {lab['canonical_vs_free_text']}")
        print_dist(f"{meaning} canonical distribution", lab["canonical_distribution"])
    print(f"\nFree-text error-label categories: {stats['labels']['e']['free_text_categories']}")
    print(f"Items with all 3 labels canonical: {stats['items_all_labels_canonical']}")
    print(f"Expert reply starts affirming: {stats['expert_reply_starts_affirming']['count']} "
          f"by e={stats['expert_reply_starts_affirming']['by_error_type']}")
    print("\nError type x strategy:\n" + ct_e_what.to_string())
    print("\nStrategy spread per error type:")
    for e, s in stats["strategy_spread_per_error_type"].items():
        print(f"  {e}: {s}")
    print(f"\nRepeated c_id: {stats['repeated_c_id']}")
    print(f"Unique histories: {stats['unique_histories']}; identical history, different c_id: "
          f"{stats['identical_histories_with_different_c_id']}; "
          f"near-duplicate pairs: {stats['near_duplicate_histories_jaccard_ge_0.9']['pairs']}")
    print(f"Grades: {stats['grade_from_lesson_topic']}; unique topics: {stats['unique_lesson_topics']}")
    print(f"\nStats -> {path}")


if __name__ == "__main__":
    main()

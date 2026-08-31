from pathlib import Path
import sys

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import mannwhitneyu, rankdata, wilcoxon


# ============================================================
# CONFIGURATION
# ============================================================

# Formal sample:
# P01-P04 + P06-P21 = 20 real participants.
# P05 was a synthetic/test session and is intentionally excluded.
FORMAL_IDS = (
    [f"P{i:02d}" for i in range(1, 5)]
    + [f"P{i:02d}" for i in range(6, 22)]
)

EXPECTED_COUNTS = {
    "pre": 6,
    "post": 6,
    "stage1": 5,
    "stage2": 10,
    "stage3": 1,
}

VALID_CONDITIONS = {"feedback", "reflection"}
VALID_FORMS = {"A", "B"}


# ============================================================
# HELPERS
# ============================================================

def to_bool(series):
    """Convert common CSV boolean representations to pandas BooleanDtype."""
    if pd.api.types.is_bool_dtype(series.dtype):
        return series.astype("boolean")

    mapping = {
        "true": True,
        "1": True,
        "yes": True,
        "false": False,
        "0": False,
        "no": False,
    }

    normalised = (
        series.astype("string")
        .str.strip()
        .str.lower()
    )
    return normalised.map(mapping).astype("boolean")


def mean_or_nan(series):
    series = pd.to_numeric(series, errors="coerce").dropna()
    return float(series.mean()) if len(series) else np.nan


def median_or_nan(series):
    series = pd.to_numeric(series, errors="coerce").dropna()
    return float(series.median()) if len(series) else np.nan


def sd_or_nan(series):
    series = pd.to_numeric(series, errors="coerce").dropna()
    return float(series.std(ddof=1)) if len(series) > 1 else np.nan


def q1_or_nan(series):
    series = pd.to_numeric(series, errors="coerce").dropna()
    return float(series.quantile(0.25)) if len(series) else np.nan


def q3_or_nan(series):
    series = pd.to_numeric(series, errors="coerce").dropna()
    return float(series.quantile(0.75)) if len(series) else np.nan


def paired_rank_biserial(pre, post):
    """
    Matched-pairs rank-biserial correlation.

    Positive values mean post-test tends to be higher than pre-test.
    Zero differences are excluded, matching the usual Wilcoxon treatment.
    """
    pre = np.asarray(pre, dtype=float)
    post = np.asarray(post, dtype=float)

    mask = ~(np.isnan(pre) | np.isnan(post))
    diff = post[mask] - pre[mask]
    diff = diff[~np.isclose(diff, 0)]

    if len(diff) == 0:
        return 0.0

    ranks = rankdata(np.abs(diff), method="average")
    positive = ranks[diff > 0].sum()
    negative = ranks[diff < 0].sum()

    denominator = positive + negative
    if denominator == 0:
        return 0.0

    return float((positive - negative) / denominator)


def run_wilcoxon(pre, post):
    """Two-sided Wilcoxon signed-rank test plus paired rank-biserial effect size."""
    pre = pd.to_numeric(pd.Series(pre), errors="coerce")
    post = pd.to_numeric(pd.Series(post), errors="coerce")

    mask = pre.notna() & post.notna()
    pre = pre[mask].to_numpy(dtype=float)
    post = post[mask].to_numpy(dtype=float)

    if len(pre) == 0:
        return np.nan, np.nan, np.nan

    diff = post - pre

    if np.allclose(diff, 0):
        return 0.0, 1.0, 0.0

    result = wilcoxon(
        post,
        pre,
        alternative="two-sided",
        zero_method="wilcox",
    )

    effect = paired_rank_biserial(pre, post)

    return float(result.statistic), float(result.pvalue), effect


def run_mann_whitney(feedback, reflection):
    """
    Two-sided Mann-Whitney U test.

    Rank-biserial effect:
      positive -> Feedback tends to have larger values
      negative -> Reflection tends to have larger values
    """
    feedback = pd.to_numeric(
        pd.Series(feedback), errors="coerce"
    ).dropna()

    reflection = pd.to_numeric(
        pd.Series(reflection), errors="coerce"
    ).dropna()

    if len(feedback) == 0 or len(reflection) == 0:
        return np.nan, np.nan, np.nan

    result = mannwhitneyu(
        feedback,
        reflection,
        alternative="two-sided",
        method="auto",
    )

    n1 = len(feedback)
    n2 = len(reflection)

    rank_biserial = (
        2 * float(result.statistic) / (n1 * n2)
    ) - 1

    return (
        float(result.statistic),
        float(result.pvalue),
        float(rank_biserial),
    )


def describe(series):
    series = pd.to_numeric(series, errors="coerce").dropna()

    return {
        "n": int(len(series)),
        "mean": mean_or_nan(series),
        "sd": sd_or_nan(series),
        "median": median_or_nan(series),
        "q1": q1_or_nan(series),
        "q3": q3_or_nan(series),
    }


def save_figure(fig, path):
    """Save each dissertation figure as both PNG and vector PDF."""
    fig.tight_layout()

    png_path = Path(path).with_suffix(".png")
    pdf_path = Path(path).with_suffix(".pdf")

    fig.savefig(
        png_path,
        dpi=300,
        bbox_inches="tight",
    )

    fig.savefig(
        pdf_path,
        bbox_inches="tight",
    )

    plt.close(fig)


def format_percent_axis(ax):
    ax.set_ylim(0, 103)
    ax.set_ylabel("Accuracy (%)")


# ============================================================
# INPUT PATHS
# ============================================================

if len(sys.argv) > 1:
    data_dir = Path(sys.argv[1])
else:
    data_dir = Path("formal_study_export_final")

assessment_path = data_dir / "assessment_attempts.csv"
training_path = data_dir / "training_attempts.csv"
feed_path = data_dir / "feed_attempts.csv"
content_path = data_dir / "content_creation_attempts.csv"

required_files = [
    assessment_path,
    training_path,
    feed_path,
    content_path,
]

missing_files = [path for path in required_files if not path.exists()]

if missing_files:
    print("\nERROR: Required CSV files were not found:")
    for path in missing_files:
        print(f"  - {path}")
    print("\nRun the export command first, then rerun this script.")
    sys.exit(1)


# ============================================================
# LOAD DATA
# ============================================================

assessment = pd.read_csv(assessment_path)
training = pd.read_csv(training_path)
feed = pd.read_csv(feed_path)
content = pd.read_csv(content_path)

print("\n" + "=" * 72)
print("FORMAL STUDY QUANTITATIVE ANALYSIS")
print("=" * 72)
print(f"Data directory: {data_dir.resolve()}")

print("\nRaw exported rows:")
print(f"  Assessment: {len(assessment)}")
print(f"  Stage 1:    {len(training)}")
print(f"  Stage 2:    {len(feed)}")
print(f"  Stage 3:    {len(content)}")


# ============================================================
# VALIDATE REQUIRED COLUMNS
# ============================================================

required_columns = {
    "assessment": {
        "participant_id",
        "phase",
        "form_version",
        "item_id",
        "is_misinformation",
        "intended_technique",
        "reliability_rating",
        "selected_as_misinformation",
        "classification_correct",
        "technique_correct",
    },
    "training": {
        "participant_id",
        "task_id",
        "item_difficulty",
        "level_before",
        "level_after",
        "score_after",
        "is_correct",
        "confidence",
        "training_mode",
        "submitted_at",
    },
    "feed": {
        "participant_id",
        "post_id",
        "post_code",
        "is_misinformation",
        "selected_as_misinformation",
        "is_correct",
        "confidence",
    },
    "content": {
        "participant_id",
        "selected_technique",
        "confidence",
    },
}

frames = {
    "assessment": assessment,
    "training": training,
    "feed": feed,
    "content": content,
}

for name, columns in required_columns.items():
    missing = columns - set(frames[name].columns)
    if missing:
        print(
            f"\nERROR: {name} CSV is missing columns: "
            + ", ".join(sorted(missing))
        )
        sys.exit(1)


# ============================================================
# FILTER TO FORMAL SAMPLE ONLY
# ============================================================

formal_id_set = set(FORMAL_IDS)

assessment = assessment[
    assessment["participant_id"].isin(formal_id_set)
].copy()

training = training[
    training["participant_id"].isin(formal_id_set)
].copy()

feed = feed[
    feed["participant_id"].isin(formal_id_set)
].copy()

content = content[
    content["participant_id"].isin(formal_id_set)
].copy()


# ============================================================
# DATA TYPES
# ============================================================

for column in [
    "is_misinformation",
    "selected_as_misinformation",
    "classification_correct",
    "technique_correct",
]:
    assessment[column] = to_bool(assessment[column])

for column in ["reliability_rating"]:
    assessment[column] = pd.to_numeric(
        assessment[column],
        errors="coerce",
    )

training["is_correct"] = to_bool(training["is_correct"])

for column in [
    "confidence",
    "item_difficulty",
    "level_before",
    "level_after",
    "score_after",
]:
    training[column] = pd.to_numeric(
        training[column],
        errors="coerce",
    )

training["submitted_at"] = pd.to_datetime(
    training["submitted_at"],
    errors="coerce",
)

for column in [
    "is_misinformation",
    "selected_as_misinformation",
    "is_correct",
]:
    feed[column] = to_bool(feed[column])

feed["confidence"] = pd.to_numeric(
    feed["confidence"],
    errors="coerce",
)

content["confidence"] = pd.to_numeric(
    content["confidence"],
    errors="coerce",
)


# ============================================================
# PARTICIPANT INTEGRITY CHECK
# ============================================================

integrity_rows = []

for pid in FORMAL_IDS:
    pre = assessment[
        (assessment["participant_id"] == pid)
        & (assessment["phase"] == "pre")
    ]

    post = assessment[
        (assessment["participant_id"] == pid)
        & (assessment["phase"] == "post")
    ]

    stage1 = training[
        training["participant_id"] == pid
    ]

    stage2 = feed[
        feed["participant_id"] == pid
    ]

    stage3 = content[
        content["participant_id"] == pid
    ]

    conditions = (
        stage1["training_mode"]
        .dropna()
        .astype(str)
        .str.strip()
        .str.lower()
        .unique()
        .tolist()
    )

    pre_forms = (
        pre["form_version"]
        .dropna()
        .astype(str)
        .str.strip()
        .unique()
        .tolist()
    )

    post_forms = (
        post["form_version"]
        .dropna()
        .astype(str)
        .str.strip()
        .unique()
        .tolist()
    )

    valid_condition = (
        len(conditions) == 1
        and conditions[0] in VALID_CONDITIONS
    )

    valid_forms = (
        len(pre_forms) == 1
        and len(post_forms) == 1
        and pre_forms[0] in VALID_FORMS
        and post_forms[0] in VALID_FORMS
        and pre_forms[0] != post_forms[0]
    )

    correct_counts = (
        len(pre) == EXPECTED_COUNTS["pre"]
        and len(post) == EXPECTED_COUNTS["post"]
        and len(stage1) == EXPECTED_COUNTS["stage1"]
        and len(stage2) == EXPECTED_COUNTS["stage2"]
        and len(stage3) == EXPECTED_COUNTS["stage3"]
    )

    complete = (
        correct_counts
        and valid_condition
        and valid_forms
    )

    integrity_rows.append({
        "participant_id": pid,
        "pre_count": len(pre),
        "post_count": len(post),
        "stage1_count": len(stage1),
        "stage2_count": len(stage2),
        "stage3_count": len(stage3),
        "condition": (
            conditions[0]
            if len(conditions) == 1
            else "INVALID"
        ),
        "pre_form": (
            pre_forms[0]
            if len(pre_forms) == 1
            else "INVALID"
        ),
        "post_form": (
            post_forms[0]
            if len(post_forms) == 1
            else "INVALID"
        ),
        "counterbalanced": valid_forms,
        "complete": complete,
    })

integrity = pd.DataFrame(integrity_rows)

print("\n" + "=" * 72)
print("1. PARTICIPANT INTEGRITY CHECK")
print("=" * 72)
print(integrity.to_string(index=False))

complete_ids = integrity.loc[
    integrity["complete"],
    "participant_id",
].tolist()

print(
    f"\nComplete formal participants: "
    f"{len(complete_ids)}/{len(FORMAL_IDS)}"
)

output_dir = data_dir / "analysis_results"
figure_dir = output_dir / "figures"

output_dir.mkdir(parents=True, exist_ok=True)
figure_dir.mkdir(parents=True, exist_ok=True)

integrity.to_csv(
    output_dir / "participant_integrity.csv",
    index=False,
    encoding="utf-8-sig",
)

if len(complete_ids) != len(FORMAL_IDS):
    print(
        "\nSTOPPED: The formal dataset is not complete."
        "\nCheck participant_integrity.csv before analysing results."
    )
    sys.exit(1)

print("All 20 intended formal participants passed the integrity check.")


# ============================================================
# ASSESSMENT SUMMARY PER PARTICIPANT
# ============================================================

assessment_rows = []

for pid in FORMAL_IDS:
    participant = assessment[
        assessment["participant_id"] == pid
    ]

    for phase in ["pre", "post"]:
        df = participant[
            participant["phase"] == phase
        ].copy()

        misinfo = df[
            df["is_misinformation"] == True
        ]

        reliable = df[
            df["is_misinformation"] == False
        ]

        classification_accuracy = mean_or_nan(
            df["classification_correct"].astype("Float64")
        )

        technique_accuracy = mean_or_nan(
            misinfo["technique_correct"].astype("Float64")
        )

        misinfo_reliability = mean_or_nan(
            misinfo["reliability_rating"]
        )

        reliable_reliability = mean_or_nan(
            reliable["reliability_rating"]
        )

        discernment = (
            reliable_reliability - misinfo_reliability
        )

        form_version = str(
            df["form_version"].iloc[0]
        ).strip()

        assessment_rows.append({
            "participant_id": pid,
            "phase": phase,
            "form_version": form_version,
            "classification_accuracy": classification_accuracy,
            "technique_accuracy": technique_accuracy,
            "misinfo_reliability": misinfo_reliability,
            "reliable_reliability": reliable_reliability,
            "discernment": discernment,
        })

assessment_summary = pd.DataFrame(assessment_rows)

pre = (
    assessment_summary[
        assessment_summary["phase"] == "pre"
    ]
    .set_index("participant_id")
)

post = (
    assessment_summary[
        assessment_summary["phase"] == "post"
    ]
    .set_index("participant_id")
)


# ============================================================
# STAGE 1 SUMMARY PER PARTICIPANT
# ============================================================

stage1_rows = []

for pid in FORMAL_IDS:
    df = training[
        training["participant_id"] == pid
    ].copy()

    df = df.sort_values(
        ["submitted_at", "record_id"]
        if "record_id" in df.columns
        else ["submitted_at"]
    )

    mode = (
        str(df["training_mode"].iloc[0])
        .strip()
        .lower()
    )

    final_attempt = df.iloc[-1]

    stage1_rows.append({
        "participant_id": pid,
        "condition": mode,
        "stage1_correct": int(
            df["is_correct"]
            .fillna(False)
            .astype(bool)
            .sum()
        ),
        "stage1_accuracy": mean_or_nan(
            df["is_correct"].astype("Float64")
        ),
        "stage1_mean_confidence": mean_or_nan(
            df["confidence"]
        ),
        "stage1_final_level": float(
            final_attempt["level_after"]
        ),
        "stage1_final_score": float(
            final_attempt["score_after"]
        ),
    })

stage1_summary = (
    pd.DataFrame(stage1_rows)
    .set_index("participant_id")
)


# ============================================================
# STAGE 2 SUMMARY PER PARTICIPANT
# ============================================================

stage2_rows = []

for pid in FORMAL_IDS:
    df = feed[
        feed["participant_id"] == pid
    ].copy()

    false_positive = (
        (df["is_misinformation"] == False)
        & (df["selected_as_misinformation"] == True)
    )

    missed_misinfo = (
        (df["is_misinformation"] == True)
        & (df["selected_as_misinformation"] == False)
    )

    misinfo_identified = (
        (df["is_misinformation"] == True)
        & (df["selected_as_misinformation"] == True)
    )

    reliable_recognised = (
        (df["is_misinformation"] == False)
        & (df["selected_as_misinformation"] == False)
    )

    stage2_rows.append({
        "participant_id": pid,
        "stage2_correct": int(
            df["is_correct"]
            .fillna(False)
            .astype(bool)
            .sum()
        ),
        "stage2_accuracy": mean_or_nan(
            df["is_correct"].astype("Float64")
        ),
        "stage2_mean_confidence": mean_or_nan(
            df["confidence"]
        ),
        "stage2_misinformation_identified": int(
            misinfo_identified.sum()
        ),
        "stage2_reliable_recognised": int(
            reliable_recognised.sum()
        ),
        "stage2_false_positives": int(
            false_positive.sum()
        ),
        "stage2_missed_misinformation": int(
            missed_misinfo.sum()
        ),
    })

stage2_summary = (
    pd.DataFrame(stage2_rows)
    .set_index("participant_id")
)


# ============================================================
# MASTER TABLE
# ============================================================

master = stage1_summary.copy()

master["pre_form"] = pre["form_version"]
master["post_form"] = post["form_version"]

for metric in [
    "classification_accuracy",
    "technique_accuracy",
    "misinfo_reliability",
    "reliable_reliability",
    "discernment",
]:
    master[f"pre_{metric}"] = pre[metric]
    master[f"post_{metric}"] = post[metric]
    master[f"{metric}_change"] = (
        master[f"post_{metric}"]
        - master[f"pre_{metric}"]
    )

master = master.join(stage2_summary)
master = master.reset_index()

# Preserve intended participant order
master["participant_id"] = pd.Categorical(
    master["participant_id"],
    categories=FORMAL_IDS,
    ordered=True,
)

master = (
    master.sort_values("participant_id")
    .reset_index(drop=True)
)

master["participant_id"] = master[
    "participant_id"
].astype(str)

master.to_csv(
    output_dir / "participant_master_table.csv",
    index=False,
    encoding="utf-8-sig",
)


# ============================================================
# OVERALL PRE/POST RESULTS
# ============================================================

overall_metrics = [
    (
        "Classification accuracy",
        "pre_classification_accuracy",
        "post_classification_accuracy",
    ),
    (
        "Technique-recognition accuracy",
        "pre_technique_accuracy",
        "post_technique_accuracy",
    ),
    (
        "Misinformation reliability rating",
        "pre_misinfo_reliability",
        "post_misinfo_reliability",
    ),
    (
        "Reliable-content reliability rating",
        "pre_reliable_reliability",
        "post_reliable_reliability",
    ),
    (
        "Discernment score",
        "pre_discernment",
        "post_discernment",
    ),
]

overall_rows = []

for label, pre_col, post_col in overall_metrics:
    pre_values = master[pre_col]
    post_values = master[post_col]
    change_values = post_values - pre_values

    pre_desc = describe(pre_values)
    post_desc = describe(post_values)
    change_desc = describe(change_values)

    W, p_value, effect = run_wilcoxon(
        pre_values,
        post_values,
    )

    overall_rows.append({
        "measure": label,
        "n": pre_desc["n"],
        "pre_mean": pre_desc["mean"],
        "pre_sd": pre_desc["sd"],
        "pre_median": pre_desc["median"],
        "pre_q1": pre_desc["q1"],
        "pre_q3": pre_desc["q3"],
        "post_mean": post_desc["mean"],
        "post_sd": post_desc["sd"],
        "post_median": post_desc["median"],
        "post_q1": post_desc["q1"],
        "post_q3": post_desc["q3"],
        "mean_change": change_desc["mean"],
        "median_change": change_desc["median"],
        "wilcoxon_W": W,
        "p_value": p_value,
        "paired_rank_biserial": effect,
    })

overall_results = pd.DataFrame(overall_rows)

overall_results.to_csv(
    output_dir / "overall_pre_post_results.csv",
    index=False,
    encoding="utf-8-sig",
)


# ============================================================
# CONDITION DESCRIPTIVE RESULTS
# ============================================================

condition_rows = []

for condition in ["feedback", "reflection"]:
    df = master[
        master["condition"] == condition
    ]

    row = {
        "condition": condition,
        "n": len(df),
    }

    for column in [
        "pre_classification_accuracy",
        "post_classification_accuracy",
        "classification_accuracy_change",
        "pre_technique_accuracy",
        "post_technique_accuracy",
        "technique_accuracy_change",
        "pre_discernment",
        "post_discernment",
        "discernment_change",
        "stage1_accuracy",
        "stage1_mean_confidence",
        "stage1_final_level",
        "stage1_final_score",
        "stage2_accuracy",
        "stage2_mean_confidence",
        "stage2_false_positives",
        "stage2_missed_misinformation",
    ]:
        desc = describe(df[column])
        row[f"{column}_mean"] = desc["mean"]
        row[f"{column}_sd"] = desc["sd"]
        row[f"{column}_median"] = desc["median"]
        row[f"{column}_q1"] = desc["q1"]
        row[f"{column}_q3"] = desc["q3"]

    condition_rows.append(row)

condition_descriptive = pd.DataFrame(condition_rows)

condition_descriptive.to_csv(
    output_dir / "condition_descriptive_results.csv",
    index=False,
    encoding="utf-8-sig",
)


# ============================================================
# FEEDBACK VS REFLECTION: CHANGE SCORES
# ============================================================

comparison_metrics = [
    (
        "Classification accuracy change",
        "classification_accuracy_change",
    ),
    (
        "Technique-recognition accuracy change",
        "technique_accuracy_change",
    ),
    (
        "Discernment change",
        "discernment_change",
    ),
]

condition_comparison_rows = []

for label, column in comparison_metrics:
    feedback = master.loc[
        master["condition"] == "feedback",
        column,
    ]

    reflection = master.loc[
        master["condition"] == "reflection",
        column,
    ]

    feedback_desc = describe(feedback)
    reflection_desc = describe(reflection)

    U, p_value, effect = run_mann_whitney(
        feedback,
        reflection,
    )

    condition_comparison_rows.append({
        "measure": label,
        "feedback_n": feedback_desc["n"],
        "feedback_mean": feedback_desc["mean"],
        "feedback_sd": feedback_desc["sd"],
        "feedback_median": feedback_desc["median"],
        "feedback_q1": feedback_desc["q1"],
        "feedback_q3": feedback_desc["q3"],
        "reflection_n": reflection_desc["n"],
        "reflection_mean": reflection_desc["mean"],
        "reflection_sd": reflection_desc["sd"],
        "reflection_median": reflection_desc["median"],
        "reflection_q1": reflection_desc["q1"],
        "reflection_q3": reflection_desc["q3"],
        "mann_whitney_U": U,
        "p_value": p_value,
        "rank_biserial": effect,
    })

condition_comparison = pd.DataFrame(
    condition_comparison_rows
)

condition_comparison.to_csv(
    output_dir / "condition_comparison_results.csv",
    index=False,
    encoding="utf-8-sig",
)


# ============================================================
# STAGE 1 RESULTS
# ============================================================

stage1_result_rows = []

for group_name, df in [
    ("overall", master),
    (
        "feedback",
        master[master["condition"] == "feedback"],
    ),
    (
        "reflection",
        master[master["condition"] == "reflection"],
    ),
]:
    row = {
        "group": group_name,
        "n": len(df),
    }

    for column in [
        "stage1_accuracy",
        "stage1_mean_confidence",
        "stage1_final_level",
        "stage1_final_score",
    ]:
        desc = describe(df[column])
        row[f"{column}_mean"] = desc["mean"]
        row[f"{column}_sd"] = desc["sd"]
        row[f"{column}_median"] = desc["median"]
        row[f"{column}_q1"] = desc["q1"]
        row[f"{column}_q3"] = desc["q3"]

    stage1_result_rows.append(row)

stage1_results = pd.DataFrame(stage1_result_rows)

stage1_results.to_csv(
    output_dir / "stage1_results.csv",
    index=False,
    encoding="utf-8-sig",
)


# ============================================================
# STAGE 2 RESULTS
# ============================================================

stage2_result_rows = []

for group_name, df in [
    ("overall", master),
    (
        "feedback",
        master[master["condition"] == "feedback"],
    ),
    (
        "reflection",
        master[master["condition"] == "reflection"],
    ),
]:
    row = {
        "group": group_name,
        "n": len(df),
    }

    for column in [
        "stage2_accuracy",
        "stage2_mean_confidence",
        "stage2_misinformation_identified",
        "stage2_reliable_recognised",
        "stage2_false_positives",
        "stage2_missed_misinformation",
    ]:
        desc = describe(df[column])
        row[f"{column}_mean"] = desc["mean"]
        row[f"{column}_sd"] = desc["sd"]
        row[f"{column}_median"] = desc["median"]
        row[f"{column}_q1"] = desc["q1"]
        row[f"{column}_q3"] = desc["q3"]

    stage2_result_rows.append(row)

stage2_results = pd.DataFrame(stage2_result_rows)

stage2_results.to_csv(
    output_dir / "stage2_results.csv",
    index=False,
    encoding="utf-8-sig",
)


# ============================================================
# PRE-TEST FORM A/B CHECK
# ============================================================

pre_assessment = assessment[
    assessment["phase"] == "pre"
].copy()

pre_form_participant_rows = []

for pid in FORMAL_IDS:
    df = pre_assessment[
        pre_assessment["participant_id"] == pid
    ]

    form = str(
        df["form_version"].iloc[0]
    ).strip()

    misinfo = df[
        df["is_misinformation"] == True
    ]

    pre_form_participant_rows.append({
        "participant_id": pid,
        "form_version": form,
        "classification_accuracy": mean_or_nan(
            df["classification_correct"].astype("Float64")
        ),
        "technique_accuracy": mean_or_nan(
            misinfo["technique_correct"].astype("Float64")
        ),
    })

pre_form_participant = pd.DataFrame(
    pre_form_participant_rows
)

form_rows = []

for form in ["A", "B"]:
    df = pre_form_participant[
        pre_form_participant["form_version"] == form
    ]

    class_desc = describe(
        df["classification_accuracy"]
    )
    tech_desc = describe(
        df["technique_accuracy"]
    )

    form_rows.append({
        "form_version": form,
        "n": len(df),
        "classification_mean": class_desc["mean"],
        "classification_sd": class_desc["sd"],
        "classification_median": class_desc["median"],
        "technique_mean": tech_desc["mean"],
        "technique_sd": tech_desc["sd"],
        "technique_median": tech_desc["median"],
    })

form_results = pd.DataFrame(form_rows)

form_results.to_csv(
    output_dir / "form_pretest_results.csv",
    index=False,
    encoding="utf-8-sig",
)


# ============================================================
# TECHNIQUE-LEVEL PRE/POST RESULTS
# ============================================================

technique_data = assessment[
    assessment["is_misinformation"] == True
].copy()

technique_level = (
    technique_data
    .groupby(
        ["phase", "intended_technique"],
        dropna=False,
    )
    .agg(
        n=("technique_correct", "size"),
        technique_accuracy=(
            "technique_correct",
            lambda x: mean_or_nan(
                x.astype("Float64")
            ),
        ),
        classification_accuracy=(
            "classification_correct",
            lambda x: mean_or_nan(
                x.astype("Float64")
            ),
        ),
        mean_reliability=(
            "reliability_rating",
            "mean",
        ),
    )
    .reset_index()
)

technique_level.to_csv(
    output_dir / "technique_level_results.csv",
    index=False,
    encoding="utf-8-sig",
)


# ============================================================
# ASSESSMENT ITEM-LEVEL RESULTS
# ============================================================

assessment_item_results = (
    assessment
    .groupby(
        [
            "phase",
            "form_version",
            "item_id",
            "is_misinformation",
            "intended_technique",
        ],
        dropna=False,
    )
    .agg(
        n=("participant_id", "size"),
        classification_accuracy=(
            "classification_correct",
            lambda x: mean_or_nan(
                x.astype("Float64")
            ),
        ),
        technique_accuracy=(
            "technique_correct",
            lambda x: mean_or_nan(
                x.astype("Float64")
            ),
        ),
        mean_reliability=(
            "reliability_rating",
            "mean",
        ),
    )
    .reset_index()
)

assessment_item_results.to_csv(
    output_dir / "assessment_item_results.csv",
    index=False,
    encoding="utf-8-sig",
)


# ============================================================
# STAGE 2 ITEM-LEVEL RESULTS
# ============================================================

stage2_item_results = (
    feed
    .groupby(
        [
            "post_id",
            "post_code",
            "is_misinformation",
        ],
        dropna=False,
    )
    .agg(
        n=("participant_id", "size"),
        accuracy=(
            "is_correct",
            lambda x: mean_or_nan(
                x.astype("Float64")
            ),
        ),
        mean_confidence=(
            "confidence",
            "mean",
        ),
        selected_as_misinformation_rate=(
            "selected_as_misinformation",
            lambda x: mean_or_nan(
                x.astype("Float64")
            ),
        ),
    )
    .reset_index()
)

stage2_item_results.to_csv(
    output_dir / "stage2_item_results.csv",
    index=False,
    encoding="utf-8-sig",
)


# ============================================================
# FIGURE 1: CLASSIFICATION PRE VS POST
# ============================================================

paired_rng = np.random.default_rng(42)
participant_jitter = {
    pid: paired_rng.normal(0, 0.018)
    for pid in master["participant_id"]
}

fig, ax = plt.subplots(figsize=(6.5, 5.2))

x_pre = 0
x_post = 1

for _, row in master.iterrows():
    values = [
        row["pre_classification_accuracy"] * 100,
        row["post_classification_accuracy"] * 100,
    ]

    jitter = participant_jitter[row["participant_id"]]

    ax.plot(
        [x_pre + jitter, x_post + jitter],
        values,
        marker="o",
        alpha=0.25,
        linewidth=0.9,
        markersize=4,
    )

pre_mean = (
    master["pre_classification_accuracy"].mean()
    * 100
)
post_mean = (
    master["post_classification_accuracy"].mean()
    * 100
)

ax.scatter(
    [x_pre, x_post],
    [pre_mean, post_mean],
    marker="D",
    s=80,
    label="Mean",
)

ax.set_xticks([x_pre, x_post])
ax.set_xticklabels(["Pre-test", "Post-test"])
format_percent_axis(ax)
# ax.set_title("Classification Accuracy Before and After Training")
ax.legend()
ax.grid(axis="y", alpha=0.25)

save_figure(
    fig,
    figure_dir / "classification_pre_post.png",
)


# ============================================================
# FIGURE 2: TECHNIQUE PRE VS POST
# ============================================================

fig, ax = plt.subplots(figsize=(6.5, 5.2))

for _, row in master.iterrows():
    values = [
        row["pre_technique_accuracy"] * 100,
        row["post_technique_accuracy"] * 100,
    ]

    jitter = participant_jitter[row["participant_id"]]

    ax.plot(
        [x_pre + jitter, x_post + jitter],
        values,
        marker="o",
        alpha=0.25,
        linewidth=0.9,
        markersize=4,
    )

pre_mean = (
    master["pre_technique_accuracy"].mean()
    * 100
)
post_mean = (
    master["post_technique_accuracy"].mean()
    * 100
)

ax.scatter(
    [x_pre, x_post],
    [pre_mean, post_mean],
    marker="D",
    s=80,
    label="Mean",
)

ax.set_xticks([x_pre, x_post])
ax.set_xticklabels(["Pre-test", "Post-test"])
format_percent_axis(ax)
# ax.set_title(
#     "Technique-Recognition Accuracy Before and After Training"
# )
ax.legend()
ax.grid(axis="y", alpha=0.25)

save_figure(
    fig,
    figure_dir / "technique_pre_post.png",
)


# ============================================================
# FIGURE 3: DISCERNMENT PRE VS POST
# ============================================================

fig, ax = plt.subplots(figsize=(6.5, 5.2))

for _, row in master.iterrows():
    values = [
        row["pre_discernment"],
        row["post_discernment"],
    ]

    jitter = participant_jitter[row["participant_id"]]

    ax.plot(
        [x_pre + jitter, x_post + jitter],
        values,
        marker="o",
        alpha=0.25,
        linewidth=0.9,
        markersize=4,
    )

pre_mean = master["pre_discernment"].mean()
post_mean = master["post_discernment"].mean()

ax.scatter(
    [x_pre, x_post],
    [pre_mean, post_mean],
    marker="D",
    s=80,
    label="Mean",
)

ax.axhline(0, linewidth=1, alpha=0.4)
ax.set_xticks([x_pre, x_post])
ax.set_xticklabels(["Pre-test", "Post-test"])
ax.set_ylabel("Discernment score")
# ax.set_title("Discernment Before and After Training")
ax.legend()
ax.grid(axis="y", alpha=0.25)

save_figure(
    fig,
    figure_dir / "discernment_pre_post.png",
)


# ============================================================
# FIGURES 4-5: CHANGE BY CONDITION
# ============================================================

rng = np.random.default_rng(42)

def condition_change_figure(column, ylabel, filename):
    feedback = (
        master.loc[
            master["condition"] == "feedback",
            column,
        ]
        .dropna()
        .to_numpy(dtype=float)
        * 100
    )

    reflection = (
        master.loc[
            master["condition"] == "reflection",
            column,
        ]
        .dropna()
        .to_numpy(dtype=float)
        * 100
    )

    fig, ax = plt.subplots(figsize=(6.5, 5.2))

    ax.boxplot(
        [feedback, reflection],
        tick_labels=[
            f"Feedback\n(n={len(feedback)})",
            f"Reflection\n(n={len(reflection)})",
        ],
        widths=0.5,
        showfliers=False,
    )

    for x_position, values in [
        (1, feedback),
        (2, reflection),
    ]:
        jitter = rng.normal(
            loc=0,
            scale=0.035,
            size=len(values),
        )

        ax.scatter(
            np.full(len(values), x_position) + jitter,
            values,
            alpha=0.7,
            s=35,
        )

    ax.axhline(0, linewidth=1, alpha=0.4)
    ax.set_ylabel(ylabel)
    # ax.set_title(title)
    ax.grid(axis="y", alpha=0.25)

    save_figure(
        fig,
        figure_dir / filename,
    )


condition_change_figure(
    "classification_accuracy_change",
    "Change in classification accuracy (percentage points)",
    # "Classification Accuracy Change by Training Condition",
    "classification_change_by_condition.png",
)

condition_change_figure(
    "technique_accuracy_change",
    "Change in technique accuracy (percentage points)",
    # "Technique-Recognition Accuracy Change by Training Condition",
    "technique_change_by_condition.png",
)


# ============================================================
# HUMAN-READABLE TERMINAL SUMMARY
# ============================================================

print("\n" + "=" * 72)
print("2. SAMPLE SUMMARY")
print("=" * 72)

condition_counts = master[
    "condition"
].value_counts()

pre_form_counts = master[
    "pre_form"
].value_counts()

print(f"Formal N: {len(master)}")
print("\nTraining conditions:")
print(condition_counts.to_string())
print("\nPre-test forms:")
print(pre_form_counts.to_string())


print("\n" + "=" * 72)
print("3. OVERALL PRE/POST RESULTS")
print("=" * 72)

print(
    overall_results.round(4).to_string(index=False)
)


print("\n" + "=" * 72)
print("4. FEEDBACK VS REFLECTION CHANGE SCORES")
print("=" * 72)

print(
    condition_comparison.round(4).to_string(index=False)
)


print("\n" + "=" * 72)
print("5. STAGE 1 DESCRIPTIVE RESULTS")
print("=" * 72)

print(
    stage1_results.round(4).to_string(index=False)
)


print("\n" + "=" * 72)
print("6. STAGE 2 DESCRIPTIVE RESULTS")
print("=" * 72)

print(
    stage2_results.round(4).to_string(index=False)
)


# ============================================================
# WRITE TEXT SUMMARY
# ============================================================

summary_path = output_dir / "analysis_summary.txt"

with open(
    summary_path,
    "w",
    encoding="utf-8",
) as file:
    file.write("FORMAL STUDY QUANTITATIVE ANALYSIS\n")
    file.write("=" * 72 + "\n\n")

    file.write(f"Formal sample size: N = {len(master)}\n")
    file.write(
        "Feedback condition: "
        f"{int((master['condition'] == 'feedback').sum())}\n"
    )
    file.write(
        "Reflection condition: "
        f"{int((master['condition'] == 'reflection').sum())}\n\n"
    )

    file.write("OVERALL PRE/POST RESULTS\n")
    file.write("-" * 72 + "\n")
    file.write(
        overall_results
        .round(4)
        .to_string(index=False)
    )

    file.write("\n\nFEEDBACK VS REFLECTION\n")
    file.write("-" * 72 + "\n")
    file.write(
        condition_comparison
        .round(4)
        .to_string(index=False)
    )

    file.write("\n\nSTAGE 1\n")
    file.write("-" * 72 + "\n")
    file.write(
        stage1_results
        .round(4)
        .to_string(index=False)
    )

    file.write("\n\nSTAGE 2\n")
    file.write("-" * 72 + "\n")
    file.write(
        stage2_results
        .round(4)
        .to_string(index=False)
    )


# ============================================================
# FINISH
# ============================================================

print("\n" + "=" * 72)
print("ANALYSIS COMPLETE")
print("=" * 72)

print(f"\nResults saved to:\n  {output_dir.resolve()}")

print("\nMain output files:")
print("  participant_integrity.csv")
print("  participant_master_table.csv")
print("  overall_pre_post_results.csv")
print("  condition_descriptive_results.csv")
print("  condition_comparison_results.csv")
print("  stage1_results.csv")
print("  stage2_results.csv")
print("  form_pretest_results.csv")
print("  technique_level_results.csv")
print("  assessment_item_results.csv")
print("  stage2_item_results.csv")
print("  analysis_summary.txt")

print("\nFigures:")
print("  classification_pre_post.png")
print("  technique_pre_post.png")
print("  discernment_pre_post.png")
print("  classification_change_by_condition.png")
print("  technique_change_by_condition.png")

"""Every measure we log, what it answers for a patient, and which ones may decide.

Rule for picking a model: set the cut-off so that at least `target_sensitivity` of ill people are caught, and never above 50%,
then take the model with the best Brier score. It is the average error of the probability itself, so it rewards both telling
people apart and being honest about the risk. Accuracy and F1 are logged but never decide: Van Calster et al. (Lancet Digital
Health 2025) show that they can prefer the worse model at clinical cut-offs.
"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    balanced_accuracy_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    fbeta_score,
    log_loss,
    matthews_corrcoef,
    roc_auc_score,
)

DECIDER = "brier"


@dataclass(frozen=True)
class Measure:
    key: str
    name: str
    answers: str
    role: str
    better: Callable[[float], float] = float  # larger result = better model


MEASURES = (
    Measure("brier", "Brier score", "How far off is the probability a person sees?", "decides", lambda v: -v),
    Measure("sensitivity", "Sensitivity (recall)", "Of the ill people, how many are caught?", "cut-off and gate"),
    Measure("specificity", "Specificity", "Of the healthy people, how many are left in peace?", "gate"),
    Measure("roc_auc", "ROC AUC", "Does an ill person get a higher score than a healthy one?", "gate"),
    Measure("net_benefit", "Net benefit", "Cases caught, minus the harm of false alarms at this cut-off", "checked"),
    Measure("calibration_slope", "Calibration slope", "Are risks spread correctly? 1 is right", "checked", lambda v: -abs(v - 1)),
    Measure("expected_observed", "Expected / observed", "Is the overall risk right? 1 is right", "checked", lambda v: -abs(v - 1)),
    Measure("pr_auc", "PR AUC", "How clean are the alarms when the condition is rare?", "checked"),
    Measure("ppv", "Precision (PPV)", "If flagged, how likely is it true? Depends on how common the condition is", "logged"),
    Measure("npv", "NPV", "If cleared, how likely is that true? Depends on how common the condition is", "logged"),
    Measure("log_loss", "Log loss", "Like Brier, but punishes confident mistakes harder", "logged", lambda v: -v),
    Measure("f2", "F2", "Precision and recall, with recall counted more", "logged"),
    Measure("f1", "F1", "Precision and recall in one number. Ignores the healthy people cleared", "logged"),
    Measure("mcc", "MCC", "Agreement between flag and truth", "logged"),
    Measure("balanced_accuracy", "Balanced accuracy", "Average of sensitivity and specificity", "logged"),
    Measure("accuracy", "Accuracy", "Share of right answers. High for a rare condition even if everyone is cleared", "logged"),
)  # fmt: skip


def calibration(y: np.ndarray, p: np.ndarray) -> dict[str, float]:
    odds = np.log(np.clip(p, 1e-4, 1 - 1e-4) / np.clip(1 - p, 1e-4, 1 - 1e-4))
    slope = LogisticRegression(C=1e6, max_iter=1000).fit(odds[:, None], y).coef_[0, 0]
    return {"calibration_slope": round(float(slope), 3), "expected_observed": round(float(p.mean() / y.mean()), 3)}


def net_benefit(y: np.ndarray, flagged: np.ndarray, threshold: float) -> float:
    """Extra true finds per person, after paying for false alarms at the exchange rate the cut-off implies."""
    return float((flagged & (y == 1)).mean() - (flagged & (y == 0)).mean() * threshold / (1 - threshold))


def after_the_result(y: np.ndarray, flagged: np.ndarray) -> dict[str, Any]:
    """What a result means for the person holding it. Unlike sensitivity, this depends on how common the condition is."""
    (tn, fp), (fn, tp) = confusion_matrix(y, flagged, labels=[0, 1]).tolist()
    return {
        "ppv": round(tp / max(tp + fp, 1), 4),
        "npv": round(tn / max(tn + fn, 1), 4),
        "f1": round(float(f1_score(y, flagged)), 4),
        "f2": round(float(fbeta_score(y, flagged, beta=2)), 4),
        "mcc": round(float(matthews_corrcoef(y, flagged)), 4),
        "accuracy": round((tp + tn) / len(y), 4),
        "balanced_accuracy": round(float(balanced_accuracy_score(y, flagged)), 4),
        "confusion": {"true_positive": tp, "false_positive": fp, "false_negative": fn, "true_negative": tn},
    }


def measure(y: np.ndarray, p: np.ndarray, flagged: np.ndarray, threshold: float) -> dict[str, Any]:
    """All of `MEASURES`, and the counts behind them."""
    y, p, flagged = np.asarray(y), np.asarray(p, float), np.asarray(flagged, bool)
    brier = float(brier_score_loss(y, p))
    base = float(brier_score_loss(y, np.full_like(p, y.mean())))
    return {
        "roc_auc": round(float(roc_auc_score(y, p)), 4),
        "sensitivity": round(float(flagged[y == 1].mean()), 4),
        "specificity": round(float((~flagged[y == 0]).mean()), 4),
        "pr_auc": round(float(average_precision_score(y, p)), 4),
        **after_the_result(y, flagged),
        "brier": round(brier, 4),
        "brier_skill": round(1 - brier / base, 4),
        "log_loss": round(float(log_loss(y, np.clip(p, 1e-6, 1 - 1e-6))), 4),
        "net_benefit": round(net_benefit(y, flagged, threshold), 4),
        **calibration(y, p),
    }


def best_by_measure(rows: dict[str, dict[str, Any]]) -> dict[str, list[str]]:
    """Which candidates each measure would have picked. Shows how much the choice of measure matters."""
    found = {}
    for m in MEASURES:
        value = {name: m.better(r[m.key]) for name, r in rows.items()}
        found[m.key] = [n for n, v in value.items() if v == max(value.values())]
    return found

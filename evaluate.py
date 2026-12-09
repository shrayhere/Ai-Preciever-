import argparse
import os
import sys
import tempfile
from typing import Any, Dict, List, Tuple

ROOT_DIR = os.path.abspath(os.path.dirname(__file__))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from detectors.ai_detector import AIDetector
from detectors.forensics_detector import ForensicsDetector
from detectors.metadata_detector import MetadataDetector
from scoring.scorer import AuthenticityScorer

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}


class BaselineScorer:
    """Reproduces the pre-fix scorer.py thresholds for before/after comparison."""

    CATEGORY_AUTHENTIC = "Likely Authentic"
    CATEGORY_MANIPULATED = "Possibly Manipulated"
    CATEGORY_AI_GENERATED = "Likely AI-Generated"

    def evaluate(
        self,
        ai_results: Dict[str, Any],
        forensic_results: Dict[str, Any],
        metadata_results: Dict[str, Any],
    ) -> Dict[str, Any]:
        ai_score = float(ai_results.get("ai_score") or 0.0)
        forensic_score = float(forensic_results.get("forensic_score", 0.0))
        ela_score = float(forensic_results.get("ela_score", 0.0))
        fft_score = float(forensic_results.get("fft_score", 0.0))
        noise_score = float(forensic_results.get("noise_consistency_score", 0.0))
        metadata_flags = metadata_results.get("flags", [])

        ai_in_metadata = any("AI generator" in flag for flag in metadata_flags)
        editing_in_metadata = any("Editing software" in flag for flag in metadata_flags)

        if ai_score >= 0.50 or (ai_score >= 0.35 and fft_score >= 0.45) or ai_in_metadata:
            if (
                forensic_score < 0.20
                and fft_score < 0.30
                and ela_score < 0.30
                and not ai_in_metadata
                and ai_score < 0.85
            ):
                category = self.CATEGORY_AUTHENTIC
                confidence = (1.0 - max(ai_score * 0.1, forensic_score)) * 100.0
            else:
                category = self.CATEGORY_AI_GENERATED
                confidence = 88.0 if (ai_in_metadata and ai_score < 0.5) else max(ai_score * 100.0, 65.0)
        elif forensic_score >= 0.35 or ela_score >= 0.40 or noise_score >= 0.45 or editing_in_metadata:
            category = self.CATEGORY_MANIPULATED
            confidence = max(forensic_score * 100.0, ela_score * 100.0, noise_score * 100.0)
        else:
            category = self.CATEGORY_AUTHENTIC
            confidence = (1.0 - max(ai_score, forensic_score)) * 100.0

        return {
            "category": category,
            "confidence_score": round(min(99.9, max(5.0, confidence)), 1),
        }


def collect_images(folder: str) -> List[str]:
    if not os.path.isdir(folder):
        return []
    files = []
    for entry in sorted(os.listdir(folder)):
        full_path = os.path.join(folder, entry)
        ext = os.path.splitext(entry)[1].lower()
        if os.path.isfile(full_path) and ext in IMAGE_EXTENSIONS:
            files.append(full_path)
    return files


def compute_metrics(records: List[Dict[str, Any]], pred_key: str) -> Dict[str, Any]:
    tp = fp = tn = fn = 0
    category_counts = {
        "real": {
            AuthenticityScorer.CATEGORY_AUTHENTIC: 0,
            AuthenticityScorer.CATEGORY_MANIPULATED: 0,
            AuthenticityScorer.CATEGORY_AI_GENERATED: 0,
        },
        "ai": {
            AuthenticityScorer.CATEGORY_AUTHENTIC: 0,
            AuthenticityScorer.CATEGORY_MANIPULATED: 0,
            AuthenticityScorer.CATEGORY_AI_GENERATED: 0,
        },
    }

    for rec in records:
        actual = rec["actual"]
        pred_cat = rec[pred_key]["category"]
        category_counts[actual][pred_cat] = category_counts[actual].get(pred_cat, 0) + 1
        pred_ai = pred_cat == AuthenticityScorer.CATEGORY_AI_GENERATED
        if actual == "ai" and pred_ai:
            tp += 1
        elif actual == "ai" and not pred_ai:
            fn += 1
        elif actual == "real" and pred_ai:
            fp += 1
        else:
            tn += 1

    total = tp + fp + tn + fn
    accuracy = (tp + tn) / total if total else 0.0
    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    fpr = fp / (fp + tn) if (fp + tn) else 0.0

    return {
        "tp": tp,
        "fp": fp,
        "tn": tn,
        "fn": fn,
        "total": total,
        "accuracy": accuracy,
        "precision": precision,
        "recall": recall,
        "fpr": fpr,
        "category_counts": category_counts,
    }


def format_markdown_report(
    eval_dir: str,
    records: List[Dict[str, Any]],
    before_metrics: Dict[str, Any],
    after_metrics: Dict[str, Any],
) -> str:
    real_count = sum(1 for r in records if r["actual"] == "real")
    ai_count = sum(1 for r in records if r["actual"] == "ai")

    lines = [
        "# DeepVerify Evaluation Report",
        "",
        f"- **Dataset Directory:** `{eval_dir}`",
        f"- **Total Images:** {len(records)} (`real`: {real_count}, `ai`: {ai_count})",
        "",
        "## Before vs After Threshold Tuning",
        "",
        "| Metric | Before (Pre-Fix Thresholds) | After (Tuned Scorer) |",
        "| --- | ---: | ---: |",
        f"| Accuracy | {before_metrics['accuracy']:.1%} | {after_metrics['accuracy']:.1%} |",
        f"| Precision (AI) | {before_metrics['precision']:.1%} | {after_metrics['precision']:.1%} |",
        f"| Recall (AI) | {before_metrics['recall']:.1%} | {after_metrics['recall']:.1%} |",
        f"| False Positive Rate (Real flagged AI) | {before_metrics['fpr']:.1%} | {after_metrics['fpr']:.1%} |",
        f"| TP / FP / TN / FN | {before_metrics['tp']} / {before_metrics['fp']} / {before_metrics['tn']} / {before_metrics['fn']} | {after_metrics['tp']} / {after_metrics['fp']} / {after_metrics['tn']} / {after_metrics['fn']} |",
        "",
        "## Confusion Matrix (Tuned Scorer)",
        "",
        "| Actual \\ Predicted | Real (`Likely Authentic` / `Possibly Manipulated`) | AI (`Likely AI-Generated`) |",
        "| --- | ---: | ---: |",
        f"| **Actual Real** ({real_count}) | {after_metrics['tn']} | {after_metrics['fp']} |",
        f"| **Actual AI** ({ai_count}) | {after_metrics['fn']} | {after_metrics['tp']} |",
        "",
        "### Category Breakdown (Tuned Scorer)",
        "",
        "| Actual Class | Likely Authentic | Possibly Manipulated | Likely AI-Generated |",
        "| --- | ---: | ---: | ---: |",
        (
            f"| Real | {after_metrics['category_counts']['real'][AuthenticityScorer.CATEGORY_AUTHENTIC]} "
            f"| {after_metrics['category_counts']['real'][AuthenticityScorer.CATEGORY_MANIPULATED]} "
            f"| {after_metrics['category_counts']['real'][AuthenticityScorer.CATEGORY_AI_GENERATED]} |"
        ),
        (
            f"| AI | {after_metrics['category_counts']['ai'][AuthenticityScorer.CATEGORY_AUTHENTIC]} "
            f"| {after_metrics['category_counts']['ai'][AuthenticityScorer.CATEGORY_MANIPULATED]} "
            f"| {after_metrics['category_counts']['ai'][AuthenticityScorer.CATEGORY_AI_GENERATED]} |"
        ),
        "",
        "## Per-Image Results (Tuned Scorer)",
        "",
        "| File | Actual | Predicted | Confidence | AI Score | Forensic | ELA | FFT | Noise | Signals Agreed |",
        "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |",
    ]

    for rec in records:
        after = rec["after"]
        sub = after["sub_scores"]
        ai_str = f"{sub['ai_score']:.3f}" if sub["ai_score"] is not None else "Skipped"
        agreed = ", ".join(after.get("signals_agreed") or []) or "None"
        lines.append(
            f"| `{rec['name']}` | {rec['actual']} | {after['category']} | {after['confidence_score']:.1f}% | "
            f"{ai_str} | {sub['forensic_score']:.3f} | {sub['ela_score']:.3f} | {sub['fft_score']:.3f} | "
            f"{sub['noise_consistency_score']:.3f} | {agreed} |"
        )

    lines.append("")
    return "\n".join(lines)


def run_evaluation(eval_dir: str, output_md: str) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    real_dir = os.path.join(eval_dir, "real")
    ai_dir = os.path.join(eval_dir, "ai")
    real_files = collect_images(real_dir)
    ai_files = collect_images(ai_dir)

    if not real_files and not ai_files:
        raise FileNotFoundError(
            f"No evaluation images found in '{real_dir}' or '{ai_dir}'. "
            "Place JPG/PNG/WebP images in data/eval/real and data/eval/ai first."
        )

    ai_detector = AIDetector()
    forensics_detector = ForensicsDetector()
    metadata_detector = MetadataDetector()
    tuned_scorer = AuthenticityScorer()
    baseline_scorer = BaselineScorer()

    records: List[Dict[str, Any]] = []
    with tempfile.TemporaryDirectory(prefix="dv_eval_") as tmp_dir:
        for actual_label, paths in [("real", real_files), ("ai", ai_files)]:
            for img_path in paths:
                ai_res = ai_detector.analyze(img_path)
                forensic_res = forensics_detector.analyze(img_path, output_heatmap_dir=tmp_dir)
                metadata_res = metadata_detector.analyze(img_path)

                before_res = baseline_scorer.evaluate(ai_res, forensic_res, metadata_res)
                after_res = tuned_scorer.evaluate(ai_res, forensic_res, metadata_res)

                records.append(
                    {
                        "name": os.path.basename(img_path),
                        "actual": actual_label,
                        "before": before_res,
                        "after": after_res,
                    }
                )

    before_metrics = compute_metrics(records, "before")
    after_metrics = compute_metrics(records, "after")

    print("\n=== DeepVerify Evaluation Summary ===")
    print(f"Images evaluated: {len(records)} (real={len(real_files)}, ai={len(ai_files)})")
    print("\n-- Before (Pre-Fix Thresholds) --")
    print(f"Confusion Matrix: TP={before_metrics['tp']} FP={before_metrics['fp']} TN={before_metrics['tn']} FN={before_metrics['fn']}")
    print(
        f"Accuracy: {before_metrics['accuracy']:.1%} | "
        f"Precision: {before_metrics['precision']:.1%} | "
        f"Recall: {before_metrics['recall']:.1%} | "
        f"Real FPR: {before_metrics['fpr']:.1%}"
    )

    print("\n-- After (Tuned Scorer) --")
    print(f"Confusion Matrix: TP={after_metrics['tp']} FP={after_metrics['fp']} TN={after_metrics['tn']} FN={after_metrics['fn']}")
    print(
        f"Accuracy: {after_metrics['accuracy']:.1%} | "
        f"Precision: {after_metrics['precision']:.1%} | "
        f"Recall: {after_metrics['recall']:.1%} | "
        f"Real FPR: {after_metrics['fpr']:.1%}"
    )

    os.makedirs(os.path.dirname(os.path.abspath(output_md)), exist_ok=True)
    report_md = format_markdown_report(eval_dir, records, before_metrics, after_metrics)
    with open(output_md, "w", encoding="utf-8") as f:
        f.write(report_md)
    print(f"\nWrote evaluation report to {output_md}")

    return before_metrics, after_metrics


def main():
    parser = argparse.ArgumentParser(description="Evaluate DeepVerify pipeline on data/eval/real and data/eval/ai.")
    parser.add_argument("--eval-dir", default=os.path.join(ROOT_DIR, "data", "eval"), help="Evaluation root containing real/ and ai/")
    parser.add_argument("--output", default=os.path.join(ROOT_DIR, "docs", "evaluation.md"), help="Markdown report output path")
    args = parser.parse_args()

    try:
        run_evaluation(args.eval_dir, args.output)
    except FileNotFoundError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()

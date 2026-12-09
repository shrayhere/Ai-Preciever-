from typing import Any, Dict, List


class AuthenticityScorer:
    """
    Combines outputs from AIDetector, ForensicsDetector, and MetadataDetector
    into a calibrated confidence score, category, signal agreement summary,
    and plain-language explanation.
    """

    CATEGORY_AUTHENTIC = "Likely Authentic"
    CATEGORY_NO_EDITING_SIGNS = "No editing signs found"
    CATEGORY_MANIPULATED = "Likely Manipulated"
    CATEGORY_AI_GENERATED = "Likely AI-Generated"

    # Tunable decision thresholds (calibrated via evaluate.py)
    AI_STRONG_THRESHOLD = 0.54
    AI_MEDIUM_THRESHOLD = 0.45
    AI_LOW_THRESHOLD = 0.40

    FORENSIC_MANIP_THRESHOLD = 0.45
    ELA_MANIP_THRESHOLD = 0.50
    NOISE_MANIP_THRESHOLD = 0.55
    FFT_AI_THRESHOLD = 0.48

    # Confidence caps
    CAP_AI_SKIPPED = 65.0
    CAP_DISAGREEMENT = 70.0
    CAP_SINGLE_SIGNAL = 80.0

    def evaluate(
        self,
        ai_results: Dict[str, Any],
        forensic_results: Dict[str, Any],
        metadata_results: Dict[str, Any],
    ) -> Dict[str, Any]:
        ai_available = bool(ai_results.get("available", ai_results.get("ai_score") is not None))
        raw_ai_score = ai_results.get("ai_score")
        ai_score = float(raw_ai_score) if (ai_available and raw_ai_score is not None) else 0.0

        forensic_score = float(forensic_results.get("forensic_score", 0.0))
        ela_score = float(forensic_results.get("ela_score", 0.0))
        fft_score = float(forensic_results.get("fft_score", 0.0))
        noise_score = float(forensic_results.get("noise_consistency_score", 0.0))

        metadata_score = float(metadata_results.get("metadata_score", 0.0))
        metadata_flags = list(metadata_results.get("flags", []))
        c2pa_info = metadata_results.get("content_credentials") or {}
        c2pa_present = bool(c2pa_info.get("present"))
        c2pa_generator = c2pa_info.get("generator")
        c2pa_is_ai = bool(c2pa_info.get("is_ai"))

        ai_in_metadata = c2pa_is_ai or any("AI generator" in flag for flag in metadata_flags)
        editing_in_metadata = any("Editing software" in flag for flag in metadata_flags)
        has_camera_exif = bool(
            (metadata_results.get("camera_make") or metadata_results.get("camera_model"))
            and not ai_in_metadata
            and not editing_in_metadata
        )

        # 1. Classify each independent signal stance
        if not ai_available:
            ai_stance = "skipped"
        elif ai_score >= self.AI_STRONG_THRESHOLD:
            ai_stance = "ai"
        elif ai_score < self.AI_LOW_THRESHOLD:
            ai_stance = "authentic"
        else:
            ai_stance = "neutral"

        if fft_score >= self.FFT_AI_THRESHOLD:
            forensic_stance = "ai"
        elif (
            forensic_score >= self.FORENSIC_MANIP_THRESHOLD
            or ela_score >= self.ELA_MANIP_THRESHOLD
            or noise_score >= self.NOISE_MANIP_THRESHOLD
        ):
            forensic_stance = "manipulated"
        elif (
            forensic_score < 0.35
            and ela_score < 0.45
            and noise_score < 0.45
            and fft_score < 0.40
        ):
            forensic_stance = "authentic"
        else:
            forensic_stance = "neutral"

        if ai_in_metadata:
            metadata_stance = "ai"
        elif editing_in_metadata:
            metadata_stance = "manipulated"
        elif has_camera_exif:
            metadata_stance = "authentic"
        else:
            metadata_stance = "neutral"

        explanations: List[str] = []
        if c2pa_present and c2pa_generator:
            explanations.append(f"Content Credentials found: {c2pa_generator}.")

        # 2. Determine Verdict Category
        is_ai_verdict = False
        is_manip_verdict = False

        if ai_in_metadata:
            is_ai_verdict = True
        elif ai_available:
            if ai_score >= self.AI_STRONG_THRESHOLD:
                is_ai_verdict = True
            elif ai_score >= self.AI_MEDIUM_THRESHOLD:
                # Require corroborating forensic anomaly (FFT or overall forensic score)
                # so heavily compressed real photos (e.g. WhatsApp) with clean forensics are not misflagged
                if fft_score >= self.FFT_AI_THRESHOLD or forensic_score >= 0.35:
                    is_ai_verdict = True
        else:
            # Forensic-only fallback when AI model is skipped
            if fft_score >= 0.55 and forensic_score >= self.FORENSIC_MANIP_THRESHOLD:
                is_ai_verdict = True

        if not is_ai_verdict:
            if (
                forensic_score >= self.FORENSIC_MANIP_THRESHOLD
                or ela_score >= self.ELA_MANIP_THRESHOLD
                or noise_score >= self.NOISE_MANIP_THRESHOLD
                or editing_in_metadata
            ):
                is_manip_verdict = True

        if is_ai_verdict:
            category = self.CATEGORY_AI_GENERATED
            target_stance = "ai"
        elif is_manip_verdict:
            category = self.CATEGORY_MANIPULATED
            target_stance = "manipulated"
        elif not ai_available:
            # Never claim "Likely Authentic" when AI model is skipped
            category = self.CATEGORY_NO_EDITING_SIGNS
            target_stance = "authentic"
        else:
            category = self.CATEGORY_AUTHENTIC
            target_stance = "authentic"

        # 3. Determine Signal Agreement & Disagreement
        signal_stances = {
            "AI Model": ai_stance,
            "Forensic Analysis": forensic_stance,
            "Metadata / Content Credentials": metadata_stance,
        }
        signals_agreed = [name for name, stance in signal_stances.items() if stance == target_stance]
        signals_disagreed = [
            name
            for name, stance in signal_stances.items()
            if stance not in (target_stance, "neutral", "skipped")
        ]

        # 4. Compute Calibrated Confidence Score & Concise Explanation
        if category == self.CATEGORY_AI_GENERATED:
            if ai_in_metadata and (not ai_available or ai_score < self.AI_MEDIUM_THRESHOLD):
                raw_conf = 85.0
            elif ai_available:
                raw_conf = max(ai_score * 100.0, 62.0)
                if forensic_stance == "ai":
                    raw_conf = min(96.0, raw_conf + 4.0)
            else:
                raw_conf = min(65.0, max(fft_score, forensic_score) * 100.0)

            if ai_available and ai_score >= self.AI_MEDIUM_THRESHOLD:
                explanations.append(
                    f"Neural classifier detected synthetic generation cues ({ai_score * 100:.1f}% score)."
                )
            elif ai_in_metadata:
                explanations.append("Embedded metadata or Content Credentials identified an AI generator.")
            elif fft_score >= self.FFT_AI_THRESHOLD:
                explanations.append("Frequency-domain FFT analysis revealed periodic upsampling artifacts.")

        elif category == self.CATEGORY_MANIPULATED:
            trigger_scores = [forensic_score * 100.0, ela_score * 100.0, noise_score * 100.0]
            if editing_in_metadata:
                trigger_scores.append(62.0)
            raw_conf = min(90.0, max(trigger_scores))

            if ela_score >= self.ELA_MANIP_THRESHOLD:
                explanations.append(
                    "Error Level Analysis detected localized compression differences typical of edited regions."
                )
            elif noise_score >= self.NOISE_MANIP_THRESHOLD:
                explanations.append(
                    "Block-level noise variance showed inconsistent pixel noise across image regions."
                )
            elif editing_in_metadata:
                explanations.append(
                    f"File metadata indicates photo editing software ({metadata_results.get('software') or 'photo editor'})."
                )
            else:
                explanations.append("Forensic checks identified moderate pixel compression anomalies.")

        else:
            # Likely Authentic or No editing signs found
            if ai_available:
                max_anomaly = max(ai_score * 0.65, forensic_score * 0.75)
                raw_conf = (1.0 - max_anomaly) * 95.0
            else:
                raw_conf = (1.0 - forensic_score) * 65.0

            if not ai_available:
                if has_camera_exif:
                    cam = f"{metadata_results.get('camera_make') or ''} {metadata_results.get('camera_model') or ''}".strip()
                    explanations.append(
                        f"Forensic checks found no signs of editing and EXIF matches camera hardware ({cam})."
                    )
                else:
                    explanations.append(
                        "Forensic compression and noise checks found no signs of tampering or splicing."
                    )
            elif ai_score >= self.AI_MEDIUM_THRESHOLD:
                explanations.append(
                    "AI classifier saw mild compression-like cues, while physical forensics found no splicing or synthetic artifacts."
                )
            else:
                if has_camera_exif:
                    cam = f"{metadata_results.get('camera_make') or ''} {metadata_results.get('camera_model') or ''}".strip()
                    explanations.append(
                        f"No AI generation or editing anomalies detected, and EXIF matches camera hardware ({cam})."
                    )
                else:
                    explanations.append(
                        "No significant AI generation patterns or localized compression anomalies were detected."
                    )

        # Apply strict confidence caps for skipped AI, signal disagreement, or weak single-signal verdicts
        confidence = raw_conf
        if not ai_available:
            confidence = min(confidence, self.CAP_AI_SKIPPED)
        if signals_disagreed:
            confidence = min(confidence, self.CAP_DISAGREEMENT)
        if len(signals_agreed) <= 1:
            confidence = min(confidence, self.CAP_SINGLE_SIGNAL)

        confidence = round(min(96.0, max(15.0, confidence)), 1)

        return {
            "category": category,
            "confidence_score": confidence,
            "ai_available": ai_available,
            "signals_agreed": signals_agreed,
            "signals_disagreed": signals_disagreed,
            "c2pa_generator": c2pa_generator if c2pa_present else None,
            "sub_scores": {
                "ai_score": round(ai_score, 4) if ai_available else None,
                "forensic_score": round(forensic_score, 4),
                "ela_score": round(ela_score, 4),
                "fft_score": round(fft_score, 4),
                "noise_consistency_score": round(noise_score, 4),
                "metadata_score": round(metadata_score, 4),
            },
            "metadata_flags": metadata_flags,
            "explanation": " ".join(explanations),
            "heatmap_path": forensic_results.get("heatmap_path", ""),
        }

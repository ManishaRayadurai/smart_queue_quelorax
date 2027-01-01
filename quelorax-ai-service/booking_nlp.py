"""Scikit-learn NLP intent classifier and department matcher for Smart AI Booking Guide."""

from __future__ import annotations

import re
from typing import Any, Callable, Optional

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.pipeline import Pipeline

# Curated natural-language training corpus for queue intents
INTENT_EXAMPLES: list[tuple[str, str]] = [
    # Account Services / Billing / Finance (ACC)
    ("I want to deposit cash into my account", "ACC"),
    ("need to pay my fees or billing", "ACC"),
    ("withdraw money or check account balance", "ACC"),
    ("tuition fee payment and receipt", "ACC"),
    ("bank passbook update and cheque deposit", "ACC"),
    ("refund status and payment receipt issue", "ACC"),
    ("open a new bank account or savings account", "ACC"),
    ("loan enquiry and financial statement", "ACC"),
    ("billing counter for invoice and payment", "ACC"),
    ("salary slip or scholarship disbursement", "ACC"),
    ("card replacement or transaction failed", "ACC"),
    ("dd demand draft or challan payment", "ACC"),
    # Document Verification / Certificates / ID (DOC)
    ("verify my original certificates and marksheets", "DOC"),
    ("document verification for admission or job", "DOC"),
    ("need attestation on my degree certificate", "DOC"),
    ("submit passport and id proof kyc", "DOC"),
    ("aadhaar pan card and address proof check", "DOC"),
    ("upload or check my official papers", "DOC"),
    ("bonafide certificate or transfer certificate", "DOC"),
    ("character certificate and transcript verification", "DOC"),
    ("license renewal paperwork and form submission", "DOC"),
    ("birth certificate or marriage registration papers", "DOC"),
    ("get my documents stamped and signed", "DOC"),
    ("kyc update and identity verification", "DOC"),
    # General Enquiry / Help / Health / Reception (GEN)
    ("I have a general question about the process", "GEN"),
    ("first time visiting and need guidance", "GEN"),
    ("where should I go for help and information", "GEN"),
    ("doctor consultation or general medicine checkup", "GEN"),
    ("fever cough cold general health enquiry", "GEN"),
    ("reception desk inquiry about my appointment", "GEN"),
    ("need general assistance and counter directions", "GEN"),
    ("ask about timings and registration procedure", "GEN"),
    ("general enquiry and visitor support", "GEN"),
    ("help me understand what steps are required", "GEN"),
    # Shortest wait / Crowd check (FASTEST)
    ("which department has the shortest wait time", "FASTEST"),
    ("where is the queue moving fastest right now", "FASTEST"),
    ("which counter is least crowded", "FASTEST"),
    ("show me the lowest waiting time department", "FASTEST"),
    ("where can I get served quickest", "FASTEST"),
    # Greeting / Capabilities (GREETING)
    ("hello hi good morning", "GREETING"),
    ("who are you and how can you help me", "GREETING"),
    ("what can you do", "GREETING"),
]

SENIOR_PATTERN = re.compile(
    r"\b(senior|elderly|old\s*age|aged|grandfather|grandmother|grandpa|grandma|retired|60\+|70\+|80\+)\b",
    re.IGNORECASE,
)

INTENT_DESCRIPTORS = {
    "ACC": "account services billing payment cash money fee deposit withdraw bank finance refund",
    "DOC": "document verification certificate marksheet degree id proof kyc passport attestation form",
    "GEN": "general enquiry help information reception consultation doctor checkup support directions",
}


class BookingNlpEngine:
    """Trains a fast TF-IDF + LogisticRegression classifier and matches live departments."""

    def __init__(self) -> None:
        texts = [t for t, _ in INTENT_EXAMPLES]
        labels = [lbl for _, lbl in INTENT_EXAMPLES]
        self.classifier: Pipeline = Pipeline([
            ("tfidf", TfidfVectorizer(ngram_range=(1, 2), lowercase=True, stop_words="english")),
            ("clf", LogisticRegression(max_iter=500, C=3.0, random_state=42)),
        ])
        self.classifier.fit(texts, labels)
        self.classes = list(self.classifier.classes_)

    def _match_department_dynamically(
        self, query: str, departments: list[dict[str, Any]]
    ) -> tuple[Optional[dict[str, Any]], float]:
        if not departments:
            return None, 0.0

        q_lower = query.lower().strip()
        # 1. Exact/substring match on department name or code
        for dept in departments:
            name = str(dept.get("name", "")).lower()
            code = str(dept.get("code", "")).lower()
            if (name and name in q_lower) or (code and re.search(rf"\b{re.escape(code)}\b", q_lower)):
                return dept, 1.0

        # 2. TF-IDF cosine similarity over department name + code + domain descriptors
        corpus = []
        for dept in departments:
            code = str(dept.get("code", "")).upper()
            desc = INTENT_DESCRIPTORS.get(code, "")
            corpus.append(f"{dept.get('name', '')} {code} {desc}".strip())

        vec = TfidfVectorizer(ngram_range=(1, 2), lowercase=True)
        matrix = vec.fit_transform(corpus + [query])
        sims = cosine_similarity(matrix[-1], matrix[:-1])[0]
        best_idx = int(sims.argmax())
        return departments[best_idx], float(sims[best_idx])

    def _find_by_intent(
        self, intent: str, departments: list[dict[str, Any]]
    ) -> Optional[dict[str, Any]]:
        keywords = {
            "ACC": ("acc", "account", "billing", "payment", "finance", "cash"),
            "DOC": ("doc", "document", "verif", "certif", "kyc"),
            "GEN": ("gen", "general", "enquir", "reception", "medicine"),
        }.get(intent, ())

        for dept in departments:
            code = str(dept.get("code", "")).lower()
            name = str(dept.get("name", "")).lower()
            if any(k in code or k in name for k in keywords):
                return dept
        return None

    def analyze(
        self,
        query: str,
        departments: list[dict[str, Any]],
        wait_estimator: Callable[[int, str, int], dict[str, Any]],
        waiting_counts: dict[int, int],
    ) -> dict[str, Any]:
        """Classify user intent, select the best department, and attach live ML wait estimates."""
        cleaned = (query or "").strip()
        if not cleaned:
            return {
                "matched": False,
                "intent": "EMPTY",
                "confidence": 0.0,
                "departmentId": None,
                "departmentName": None,
                "departmentCode": None,
                "suggestSenior": False,
                "predictedWaitMins": None,
                "waitingCount": None,
                "answer": "Please speak or type why you're visiting so I can recommend the right department.",
                "modelUsed": "Scikit-learn TF-IDF + LogisticRegression NLP",
            }

        suggest_senior = bool(SENIOR_PATTERN.search(cleaned))
        priority = "senior" if suggest_senior else "normal"

        probs = self.classifier.predict_proba([cleaned])[0]
        best_i = int(probs.argmax())
        predicted_intent = self.classes[best_i]
        confidence = float(probs[best_i])

        # Handle greeting
        if predicted_intent == "GREETING" and confidence >= 0.45:
            dept_names = ", ".join(str(d.get("name")) for d in departments[:5]) if departments else "available counters"
            return {
                "matched": False,
                "intent": "GREETING",
                "confidence": round(confidence, 3),
                "departmentId": None,
                "departmentName": None,
                "departmentCode": None,
                "suggestSenior": suggest_senior,
                "predictedWaitMins": None,
                "waitingCount": None,
                "answer": f"Hello! Tell me the reason for your visit (for example, fee payment, certificate check, or general help) and I'll pick from {dept_names}.",
                "modelUsed": "Scikit-learn TF-IDF + LogisticRegression NLP",
            }

        # Handle "shortest wait / least crowded" queries
        if predicted_intent == "FASTEST" and confidence >= 0.42 and departments:
            best_dept = None
            best_wait = None
            best_waiting_cnt = 0
            for dept in departments:
                d_id = int(dept["id"])
                cnt = int(waiting_counts.get(d_id, 0))
                est = wait_estimator(d_id, priority, cnt + 1)
                mins = int(est["roundedMins"])
                if best_wait is None or mins < best_wait:
                    best_wait = mins
                    best_dept = dept
                    best_waiting_cnt = cnt

            if best_dept is not None:
                counter = best_dept.get("counter") or 1
                senior_note = " I also enabled senior citizen priority." if suggest_senior else ""
                return {
                    "matched": True,
                    "intent": "FASTEST",
                    "confidence": round(confidence, 3),
                    "departmentId": best_dept["id"],
                    "departmentName": best_dept["name"],
                    "departmentCode": best_dept.get("code"),
                    "suggestSenior": suggest_senior,
                    "predictedWaitMins": best_wait,
                    "waitingCount": best_waiting_cnt,
                    "answer": (
                        f"{best_dept['name']} (Counter {counter}) currently has the shortest queue with "
                        f"{best_waiting_cnt} waiting and an AI-predicted wait of ~{best_wait} minutes. "
                        f"I've selected it for you.{senior_note}"
                    ),
                    "modelUsed": "Scikit-learn TF-IDF + LogisticRegression NLP + GradientBoosting Wait Model",
                }

        # Dynamic department similarity vs trained intent classifier
        dyn_dept, dyn_sim = self._match_department_dynamically(cleaned, departments)
        chosen_dept = None
        final_intent = predicted_intent
        final_conf = confidence

        if dyn_dept is not None and dyn_sim >= 0.35:
            chosen_dept = dyn_dept
            final_intent = str(dyn_dept.get("code") or predicted_intent)
            final_conf = max(confidence, dyn_sim)
        elif confidence >= 0.38 and predicted_intent in {"ACC", "DOC", "GEN"}:
            chosen_dept = self._find_by_intent(predicted_intent, departments)
        elif dyn_dept is not None and dyn_sim >= 0.18:
            chosen_dept = dyn_dept
            final_conf = dyn_sim

        if chosen_dept is not None:
            d_id = int(chosen_dept["id"])
            waiting_cnt = int(waiting_counts.get(d_id, 0))
            est = wait_estimator(d_id, priority, waiting_cnt + 1)
            pred_mins = int(est["roundedMins"])
            counter = chosen_dept.get("counter") or 1
            senior_note = " I've also turned on senior citizen priority for you." if suggest_senior else ""

            return {
                "matched": True,
                "intent": final_intent,
                "confidence": round(final_conf, 3),
                "departmentId": chosen_dept["id"],
                "departmentName": chosen_dept["name"],
                "departmentCode": chosen_dept.get("code"),
                "suggestSenior": suggest_senior,
                "predictedWaitMins": pred_mins,
                "waitingCount": waiting_cnt,
                "answer": (
                    f"I've selected {chosen_dept['name']} (Counter {counter}) for you. "
                    f"There are currently {waiting_cnt} waiting, with an AI-estimated wait of ~{pred_mins} minutes."
                    f"{senior_note}"
                ),
                "modelUsed": "Scikit-learn TF-IDF + LogisticRegression NLP + GradientBoosting Wait Model",
            }

        return {
            "matched": False,
            "intent": "UNKNOWN",
            "confidence": round(confidence, 3),
            "departmentId": None,
            "departmentName": None,
            "departmentCode": None,
            "suggestSenior": suggest_senior,
            "predictedWaitMins": None,
            "waitingCount": None,
            "answer": (
                f'I heard "{cleaned}", but I\'m not fully sure which counter fits best. '
                "Could you describe what you need (for example: fee payment, document check, or general help)?"
            ),
            "modelUsed": "Scikit-learn TF-IDF + LogisticRegression NLP",
        }

"use client";

/**
 * KisanAI — Results Page
 * Displays disease diagnosis, medications, precautions, severity, and feedback.
 * Uses i18n for multilingual support.
 */

import { useState, useEffect } from "react";
import { useParams } from "next/navigation";
import api from "@/lib/api";
import { useLanguage } from "@/lib/LanguageProvider";
import { RevealSection } from "@/lib/animations";
import { errorText } from "@/lib/errors";
import Link from "next/link";

export default function ResultsPage() {
  const { id } = useParams();
  const { t, lang } = useLanguage();
  const [result, setResult] = useState(null);
  const [loadError, setLoadError] = useState(null);
  const [diseases, setDiseases] = useState([]);
  const [uploadedImage, setUploadedImage] = useState(null);
  // null, "asking" (picking the right disease), "sending", "done"
  const [feedbackStep, setFeedbackStep] = useState(null);
  const [feedbackError, setFeedbackError] = useState(null);

  useEffect(() => {
    api.getDiagnosis(id).then(setResult).catch(setLoadError);
    // Only used for translated names and the correction list, so a failure here is not fatal.
    api.getDiseases().then(setDiseases).catch(() => {});
    setUploadedImage(sessionStorage.getItem(`photo_${id}`));
  }, [id]);

  const diseaseLabel = (diseaseId, fallback) => {
    const d = diseases.find((x) => x.id === diseaseId);
    return d?.translations?.[lang] || d?.name || fallback;
  };

  const sendFeedback = async (isCorrect, correctedDiseaseId = null) => {
    setFeedbackStep("sending");
    setFeedbackError(null);
    try {
      await api.submitFeedback({
        diagnosis_id: result.diagnosis_id,
        is_correct: isCorrect,
        corrected_disease_id: correctedDiseaseId,
      });
      setFeedbackStep("done");
    } catch (err) {
      // 409: feedback was already given for this diagnosis, e.g. from another tab.
      if (err.status === 409) {
        setFeedbackStep("done");
        return;
      }
      setFeedbackError(err);
      setFeedbackStep(isCorrect ? null : "asking");
    }
  };

  if (loadError) {
    return (
      <div className="container" style={{ padding: "var(--space-3xl) var(--space-xl)" }}>
        <div className="card card-accent-coral" role="alert">
          <p>{loadError.status === 404 ? t("err_not_found") : errorText(loadError, t)}</p>
          <Link href="/diagnose" className="btn btn-primary" style={{ marginTop: "var(--space-md)" }}>
            {t("new_diagnosis")}
          </Link>
        </div>
      </div>
    );
  }

  if (!result) {
    return (
      <div className="container" style={{ padding: "var(--space-3xl) var(--space-xl)" }}>
        <div className="loading-spinner">
          <div className="spinner" />
          <p className="loading-text">{t("loading")}</p>
        </div>
      </div>
    );
  }

  // The correction list: diseases of the same crop as the model's answer.
  const predictedId = result.predictions?.[0]?.disease_id;
  const crop = diseases.find((d) => d.id === predictedId)?.affected_crops?.[0];
  const choices = diseases.filter((d) => d.id !== predictedId && d.affected_crops.includes(crop));

  const severity = result.severity;
  const severityClass = severity?.level.toLowerCase();
  const severityPercent =
    severityClass === "mild" ? 33 :
    severityClass === "moderate" ? 66 : 100;

  // Get translated disease name if available
  const diseaseName = (result.translations && result.translations[lang])
    ? result.translations[lang]
    : result.disease_name;

  return (
    <div className="container" style={{ padding: "var(--space-3xl) var(--space-xl)" }}>
      {/* Header */}
      <div className="animate-in" style={{ marginBottom: "var(--space-2xl)" }}>
        <div className="section-label" style={{ background: "var(--accent-coral-dim)", borderColor: "rgba(255,107,107,0.2)", color: "var(--accent-coral)" }}>
          📋 {t("result_label")}
        </div>
        <h1 className="section-title">{t("result_title")}</h1>
      </div>

      {result.low_confidence && (
        <div className="card card-accent-orange" role="alert" style={{ marginBottom: "var(--space-xl)" }}>
          <p style={{ fontWeight: 600 }}>{t("low_conf_title")}</p>
          <p style={{ color: "var(--text-tertiary)", fontSize: "var(--font-size-sm)", marginTop: 4 }}>{t("low_conf_body")}</p>
        </div>
      )}

      {/* Results Grid */}
      <div className="results-grid animate-in animate-delay-1">
        {/* Disease Identified Card */}
        <div className="card card-shimmer result-disease-card" style={{ borderColor: "var(--accent-coral)" }}>
          <div className="badge badge-coral" style={{ marginBottom: "var(--space-lg)" }}>
            🔍 {t("disease_identified")}
          </div>

          {uploadedImage && (
            <img
              src={uploadedImage}
              alt="Uploaded leaf"
              style={{
                width: "100%",
                height: 180,
                objectFit: "cover",
                borderRadius: "var(--radius-md)",
                marginBottom: "var(--space-lg)",
                border: "1px solid var(--border-primary)",
              }}
            />
          )}

          <h2 className="result-disease-name">{diseaseName}</h2>
          <p className="result-scientific">{result.scientific_name}</p>

          <div style={{ marginBottom: "var(--space-lg)" }}>
            <span className="result-confidence-label">{t("confidence")}</span>
            <div className="result-confidence">{result.confidence}%</div>
          </div>

          {/* Severity Meter (not every model reports severity) */}
          {severity && (
          <div className="severity-meter">
            <div className="severity-label">{t("severity")}</div>
            <div className="severity-bar">
              <div
                className={`severity-fill ${severityClass}`}
                style={{ width: `${severityPercent}%` }}
              />
            </div>
            <div className={`severity-value ${severityClass}`}>
              {"■".repeat(Math.round(severityPercent / 10))}{"□".repeat(10 - Math.round(severityPercent / 10))} {severity.level.toUpperCase()}
            </div>
          </div>
          )}

          {/* Top 3 Predictions */}
          <div style={{ marginTop: "var(--space-lg)", paddingTop: "var(--space-md)", borderTop: "1px solid var(--border-primary)" }}>
            <p style={{ fontSize: "var(--font-size-xs)", color: "var(--text-muted)", marginBottom: "var(--space-sm)", textTransform: "uppercase", letterSpacing: 1 }}>
              {t("other_possibilities")}
            </p>
            {result.predictions?.slice(1).map((pred) => (
              <div
                key={pred.rank}
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  padding: "6px 0",
                  fontSize: "var(--font-size-sm)",
                  color: "var(--text-tertiary)",
                }}
              >
                <span>{diseaseLabel(pred.disease_id, pred.disease_name)}</span>
                <span style={{ fontFamily: "var(--font-mono)", color: "var(--text-muted)" }}>
                  {pred.confidence}%
                </span>
              </div>
            ))}
          </div>
        </div>

        {/* Recommended Medications Card */}
        <div className="card card-shimmer" style={{ borderColor: "var(--accent-green)" }}>
          <div className="badge badge-green" style={{ marginBottom: "var(--space-lg)" }}>
            💊 {t("recommended_meds")}
          </div>

          <div className="medication-list">
            {result.medications?.map((med, idx) => (
              <div className="medication-item" key={idx}>
                <div className="medication-name">{med.name}</div>
                <div className="medication-dosage">@ {med.dosage}</div>
                {med.application && (
                  <p style={{ fontSize: "var(--font-size-xs)", color: "var(--text-muted)", marginTop: 4 }}>
                    {med.application}
                  </p>
                )}
              </div>
            ))}
          </div>

          {result.medications?.length > 0 && (
            <p style={{ fontSize: "var(--font-size-xs)", color: "var(--text-muted)", marginTop: "var(--space-md)" }}>
              {t("med_disclaimer")}
            </p>
          )}

          {/* Prevention tips */}
          {result.prevention_tips?.length > 0 && (
            <div style={{ marginTop: "var(--space-xl)", paddingTop: "var(--space-md)", borderTop: "1px solid var(--border-primary)" }}>
              <p style={{ fontSize: "var(--font-size-xs)", color: "var(--accent-gold)", fontWeight: 700, textTransform: "uppercase", letterSpacing: 1, marginBottom: "var(--space-sm)" }}>
                🌱 {t("prevention")}
              </p>
              <ul style={{ listStyle: "none", display: "flex", flexDirection: "column", gap: "var(--space-xs)" }}>
                {result.prevention_tips.map((tip, idx) => (
                  <li
                    key={idx}
                    style={{
                      fontSize: "var(--font-size-sm)",
                      color: "var(--text-tertiary)",
                      display: "flex",
                      gap: "var(--space-sm)",
                    }}
                  >
                    <span style={{ color: "var(--accent-gold)" }}>•</span>
                    {tip}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>

        {/* Precautions Card */}
        <div className="card card-shimmer" style={{ borderColor: "var(--accent-orange)" }}>
          <div className="badge badge-orange" style={{ marginBottom: "var(--space-lg)" }}>
            ⚠️ {t("precautions")}
          </div>

          <ul className="precaution-list">
            {result.precautions?.map((precaution, idx) => (
              <li className="precaution-item" key={idx}>
                {precaution}
              </li>
            ))}
          </ul>
          <p style={{ fontSize: "var(--font-size-sm)", color: "var(--text-tertiary)", marginTop: "var(--space-md)" }}>
            {t("kvk_referral")}
          </p>
        </div>
      </div>

      {/* Feedback Section */}
      <RevealSection className="feedback-section" delay={200}>
        {feedbackStep === "done" ? (
          <div>
            <div style={{ fontSize: 48, marginBottom: "var(--space-md)" }}>✅</div>
            <h3 className="feedback-title">{t("feedback_thanks")}</h3>
            <p style={{ color: "var(--text-tertiary)", fontSize: "var(--font-size-sm)" }}>
              {t("feedback_thanks_desc")}
            </p>
          </div>
        ) : feedbackStep === "asking" ? (
          <>
            <h3 className="feedback-title">{t("feedback_which")}</h3>
            <div className="feedback-actions" style={{ flexWrap: "wrap" }}>
              {choices.map((d) => (
                <button key={d.id} className="btn btn-secondary" onClick={() => sendFeedback(false, d.id)}>
                  {d.translations?.[lang] || d.name}
                </button>
              ))}
              <button className="btn btn-secondary" onClick={() => sendFeedback(false, null)}>
                {t("feedback_dont_know")}
              </button>
            </div>
          </>
        ) : (
          <>
            <div style={{ fontSize: 32, marginBottom: "var(--space-sm)" }}>🔄</div>
            <h3 className="feedback-title">{t("feedback_title")}</h3>
            <p className="feedback-subtitle">{t("feedback_desc")}</p>
            <div className="feedback-actions">
              <button
                className="btn btn-primary"
                onClick={() => sendFeedback(true)}
                disabled={feedbackStep === "sending"}
                id="feedback-yes"
              >
                ✓ {t("feedback_yes")}
              </button>
              <button
                className="btn btn-secondary"
                onClick={() => setFeedbackStep("asking")}
                disabled={feedbackStep === "sending"}
                id="feedback-no"
              >
                ✗ {t("feedback_no")}
              </button>
            </div>
          </>
        )}
        {feedbackError && (
          <p role="alert" style={{ color: "var(--accent-coral)", fontSize: "var(--font-size-sm)", marginTop: "var(--space-md)" }}>
            {errorText(feedbackError, t)}
          </p>
        )}
      </RevealSection>

      {/* Actions */}
      <div style={{ display: "flex", gap: "var(--space-md)", justifyContent: "center", marginTop: "var(--space-2xl)" }}>
        <Link href="/diagnose" className="btn btn-primary">
          📸 {t("new_diagnosis")}
        </Link>
        <Link href="/history" className="btn btn-secondary">
          📋 {t("view_history")}
        </Link>
      </div>
    </div>
  );
}

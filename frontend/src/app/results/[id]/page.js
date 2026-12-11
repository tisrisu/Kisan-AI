"use client";

import { useState, useEffect } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import api from "@/lib/api";
import { useLanguage } from "@/lib/LanguageProvider";
import { errorText } from "@/lib/errors";
import Icon from "../../components/Icon";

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
      <div className="wrap page">
        <div className="note note-bad" role="alert">
          <p>{loadError.status === 404 ? t("err_not_found") : errorText(loadError, t)}</p>
        </div>
        <Link href="/diagnose" className="btn">
          {t("new_check")}
        </Link>
      </div>
    );
  }

  if (!result) {
    return (
      <div className="wrap page">
        <p className="loading">{t("loading")}</p>
      </div>
    );
  }

  // The correction list: diseases of the same crop as the model's answer.
  const predictedId = result.predictions?.[0]?.disease_id;
  const crop = diseases.find((d) => d.id === predictedId)?.affected_crops?.[0];
  const choices = diseases.filter((d) => d.id !== predictedId && d.affected_crops.includes(crop));

  const diseaseName = result.translations?.[lang] || result.disease_name;
  const description = result.description_translations?.[lang] || result.description;
  const others = result.predictions?.slice(1) || [];
  const meds = result.medications || [];
  const advice = result.advice_translations?.[lang];
  const preventionTips = advice?.prevention_tips?.length ? advice.prevention_tips : result.prevention_tips || [];
  const precautions = advice?.precautions?.length ? advice.precautions : result.precautions || [];

  return (
    <div className="wrap page">
      {result.low_confidence && (
        <div className="note" role="alert">
          <p>
            <strong>{t("low_conf_title")}</strong>
          </p>
          <p>{t("low_conf_body")}</p>
        </div>
      )}

      <div className="result-top panel">
        {uploadedImage && (
          <img src={uploadedImage} alt={t("photo_alt")} className="result-photo" />
        )}
        <div>
          <p className="kicker">{t("res_kicker")}</p>
          <h1>{diseaseName}</h1>
          {result.scientific_name && <p className="sci">{result.scientific_name}</p>}

          <p style={{ margin: 0 }}>
            {t("confidence")}: <strong>{result.confidence}%</strong>
          </p>
          <div className="meter" aria-hidden="true">
            <div style={{ width: `${result.confidence}%` }} />
          </div>

          {description && (
            <div style={{ marginTop: 16 }}>
              <p className="small muted" style={{ marginBottom: 4 }}>
                {t("looks_like")}
              </p>
              <p style={{ margin: 0 }}>{description}</p>
            </div>
          )}

          {result.severity && (
            <p style={{ marginTop: 12 }}>
              {t("severity")}: <strong>{result.severity.level}</strong>
            </p>
          )}

          {others.length > 0 && (
            <div style={{ marginTop: 20 }}>
              <p className="small muted" style={{ marginBottom: 4 }}>
                {t("other_possibilities")}
              </p>
              <ul className="others small">
                {others.map((pred) => (
                  <li key={pred.rank}>
                    <span>{diseaseLabel(pred.disease_id, pred.disease_name)}</span>
                    <span className="muted">{pred.confidence}%</span>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      </div>

      <section className="section panel">
        <h2>
          <Icon name="spray" />
          {t("treatment")}
        </h2>
        {meds.length > 0 ? (
          <>
            <table className="meds">
              <thead>
                <tr>
                  <th>{t("med_name")}</th>
                  <th>{t("med_dose")}</th>
                  <th>{t("med_how")}</th>
                </tr>
              </thead>
              <tbody>
                {meds.map((med, idx) => (
                  <tr key={idx}>
                    <td>
                      <strong>{med.translations?.[lang] || med.name}</strong>
                    </td>
                    <td>{med.dosage}</td>
                    <td>{med.application}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            {meds.some((med) => !med.verified) && (
              <p className="small" style={{ marginTop: 12 }}>
                <strong>{t("med_unreviewed")}</strong>
              </p>
            )}
            <p className="small muted" style={{ marginTop: 12 }}>
              {t("med_disclaimer")}
            </p>
          </>
        ) : (
          <p>{t("no_treatment")}</p>
        )}
      </section>

      {preventionTips.length > 0 && (
        <section className="section panel">
          <h2>
            <Icon name="shield" />
            {t("prevention")}
          </h2>
          <ul className="list">
            {preventionTips.map((tip, idx) => (
              <li key={idx}>{tip}</li>
            ))}
          </ul>
        </section>
      )}

      {precautions.length > 0 && (
        <section className="section panel">
          <h2>
            <Icon name="alert" />
            {t("precautions")}
          </h2>
          <ul className="list">
            {precautions.map((p, idx) => (
              <li key={idx}>{p}</li>
            ))}
          </ul>
        </section>
      )}

      <p className="section kvk">
        <Icon name="phone" />
        {t("kvk_referral")}
      </p>

      <div className="box feedback">
        {feedbackStep === "done" ? (
          <p style={{ margin: 0 }}>{t("fb_thanks")}</p>
        ) : feedbackStep === "asking" ? (
          <>
            <h3>{t("fb_which")}</h3>
            <div className="actions" style={{ marginTop: 8 }}>
              {choices.map((d) => (
                <button key={d.id} type="button" className="btn btn-plain" onClick={() => sendFeedback(false, d.id)}>
                  {d.translations?.[lang] || d.name}
                </button>
              ))}
              <button type="button" className="btn btn-plain" onClick={() => sendFeedback(false, null)}>
                {t("fb_dont_know")}
              </button>
            </div>
          </>
        ) : (
          <>
            <h3>{t("fb_title")}</h3>
            <p className="muted">{t("fb_desc")}</p>
            <div className="actions">
              <button
                type="button"
                className="btn"
                onClick={() => sendFeedback(true)}
                disabled={feedbackStep === "sending"}
                id="feedback-yes"
              >
                {t("fb_yes")}
              </button>
              <button
                type="button"
                className="btn btn-plain"
                onClick={() => setFeedbackStep("asking")}
                disabled={feedbackStep === "sending"}
                id="feedback-no"
              >
                {t("fb_no")}
              </button>
            </div>
          </>
        )}
        {feedbackError && (
          <p role="alert" style={{ color: "var(--rust)", marginTop: 12, marginBottom: 0 }}>
            {errorText(feedbackError, t)}
          </p>
        )}
      </div>

      <div className="actions" style={{ marginTop: 24 }}>
        <Link href="/diagnose" className="btn">
          {t("new_check")}
        </Link>
        <Link href="/history" className="btn btn-plain">
          {t("view_history")}
        </Link>
      </div>
    </div>
  );
}

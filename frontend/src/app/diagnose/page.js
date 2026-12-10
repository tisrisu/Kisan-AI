"use client";

/**
 * KisanAI — Diagnose Page
 * Upload leaf photo + metadata → Submit for AI diagnosis.
 * Uses i18n and responsive diagnose-grid class.
 */

import { useState, useRef, useEffect } from "react";
import { useRouter } from "next/navigation";
import api, { V1_CROPS, getDeviceId } from "@/lib/api";
import { useLanguage } from "@/lib/LanguageProvider";
import { errorText } from "@/lib/errors";

// The model sees 224px, so a long side of 1024 keeps enough detail and cuts the upload on mobile data.
async function shrinkPhoto(file, maxSide = 1024) {
  const bitmap = await createImageBitmap(file);
  const scale = Math.min(1, maxSide / Math.max(bitmap.width, bitmap.height));
  const canvas = document.createElement("canvas");
  canvas.width = Math.round(bitmap.width * scale);
  canvas.height = Math.round(bitmap.height * scale);
  canvas.getContext("2d").drawImage(bitmap, 0, 0, canvas.width, canvas.height);
  bitmap.close();
  const blob = await new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", 0.85));
  if (!blob) throw new Error("encode failed");
  return new File([blob], "leaf.jpg", { type: "image/jpeg" });
}

function groupBy(items, key) {
  return items.reduce((acc, item) => {
    (acc[item[key]] ||= []).push(item);
    return acc;
  }, {});
}

export default function DiagnosePage() {
  const router = useRouter();
  const fileInputRef = useRef(null);
  const { t, lang } = useLanguage();

  const [image, setImage] = useState(null);
  const [imagePreview, setImagePreview] = useState(null);
  const [cropVarietyId, setCropVarietyId] = useState("");
  const [districtId, setDistrictId] = useState("");
  const [season, setSeason] = useState("kharif");
  const [symptomText, setSymptomText] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [dragOver, setDragOver] = useState(false);
  const [isRecording, setIsRecording] = useState(false);
  const [crops, setCrops] = useState([]);
  const [districts, setDistricts] = useState([]);
  const [optionsState, setOptionsState] = useState("loading");
  const [error, setError] = useState(null);

  const loadOptions = () => {
    setOptionsState("loading");
    Promise.all([api.getCrops(), api.getDistricts()])
      .then(([cropList, districtList]) => {
        setCrops(cropList.filter((c) => V1_CROPS.includes(c.category)));
        setDistricts(districtList);
        setOptionsState("ready");
      })
      .catch((e) => {
        setError(e);
        setOptionsState("failed");
      });
  };

  useEffect(loadOptions, []);

  const pickFile = async (file) => {
    if (!file || !file.type.startsWith("image/")) return;
    setError(null);
    try {
      const small = await shrinkPhoto(file);
      setImage(small);
      const reader = new FileReader();
      reader.onload = (e) => setImagePreview(e.target.result);
      reader.readAsDataURL(small);
    } catch {
      setError(new Error(t("err_bad_photo")));
    }
  };

  const handleDrop = (e) => {
    e.preventDefault();
    setDragOver(false);
    pickFile(e.dataTransfer.files?.[0]);
  };

  // Voice input using Web Speech API
  const handleVoiceInput = () => {
    if (!("webkitSpeechRecognition" in window || "SpeechRecognition" in window)) {
      setError(new Error(t("err_no_voice")));
      return;
    }

    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    const recognition = new SpeechRecognition();
    recognition.continuous = false;
    recognition.interimResults = true;
    recognition.lang = { en: "en-IN", hi: "hi-IN", te: "te-IN", ta: "ta-IN" }[lang] || "hi-IN";

    recognition.onstart = () => setIsRecording(true);
    recognition.onend = () => setIsRecording(false);
    recognition.onerror = () => setIsRecording(false);

    recognition.onresult = (event) => {
      let transcript = "";
      for (let i = 0; i < event.results.length; i++) {
        transcript += event.results[i][0].transcript;
      }
      setSymptomText((prev) => prev + " " + transcript);
    };

    if (isRecording) {
      recognition.stop();
    } else {
      recognition.start();
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!image || !cropVarietyId) return;

    setIsLoading(true);
    setError(null);
    try {
      const formData = new FormData();
      formData.append("image", image);
      formData.append("crop_variety_id", cropVarietyId);
      formData.append("district_id", districtId || "0");
      formData.append("season", season);
      formData.append("symptom_text", symptomText);
      formData.append("device_id", getDeviceId());

      const result = await api.diagnose(formData);
      // The server does not serve uploaded photos back, so keep this one for the results page.
      try {
        sessionStorage.setItem(`photo_${result.diagnosis_id}`, imagePreview);
      } catch {
        // Storage full: the results page shows no photo.
      }
      router.push(`/results/${result.diagnosis_id}`);
    } catch (err) {
      setError(err);
      setIsLoading(false);
    }
  };

  return (
    <div className="container" style={{ padding: "var(--space-3xl) var(--space-xl)" }}>
      {/* Header */}
      <div className="animate-in" style={{ marginBottom: "var(--space-2xl)" }}>
        <div className="section-label">🔬 {t("diag_label")}</div>
        <h1 className="section-title">{t("diag_title")}</h1>
        <p className="section-subtitle">
          {t("diag_subtitle")}
        </p>
      </div>

      <form onSubmit={handleSubmit}>
        <div className="diagnose-grid">
          {/* Left Column — Image Upload */}
          <div className="animate-in animate-delay-1">
            <div
              className={`upload-area ${dragOver ? "drag-over" : ""}`}
              onClick={() => fileInputRef.current?.click()}
              onDragOver={(e) => { e.preventDefault(); setDragOver(true); }}
              onDragLeave={() => setDragOver(false)}
              onDrop={handleDrop}
              id="upload-area"
            >
              <input
                ref={fileInputRef}
                type="file"
                accept="image/*"
                onChange={(e) => pickFile(e.target.files?.[0])}
                style={{ display: "none" }}
                id="image-upload"
              />

              {imagePreview ? (
                <div>
                  <img
                    src={imagePreview}
                    alt="Uploaded leaf"
                    className="upload-preview"
                  />
                  <p style={{ marginTop: "var(--space-md)", color: "var(--accent-green)", fontSize: "var(--font-size-sm)", fontWeight: 600 }}>
                    {t("photo_ready")}
                  </p>
                </div>
              ) : (
                <>
                  <div className="upload-icon">📸</div>
                  <h3 className="upload-title">{t("upload_photo")}</h3>
                  <p className="upload-subtitle">
                    {t("upload_drag")}
                    <br />
                    <span style={{ fontSize: "var(--font-size-xs)", color: "var(--text-muted)" }}>
                      {t("upload_formats")}
                    </span>
                  </p>
                </>
              )}
            </div>
          </div>

          {/* Right Column — Metadata Form */}
          <div className="animate-in animate-delay-2">
            {/* Crop Variety */}
            <div className="form-group">
              <label className="form-label" htmlFor="crop-variety">{t("crop_variety")}</label>
              <select
                id="crop-variety"
                className="form-select"
                value={cropVarietyId}
                onChange={(e) => setCropVarietyId(e.target.value)}
                disabled={optionsState !== "ready"}
                required
              >
                <option value="">{t("crop_placeholder")}</option>
                {Object.entries(groupBy(crops, "category")).map(([category, group]) => (
                  <optgroup key={category} label={t(`crop_${category.toLowerCase()}`)}>
                    {group.map((crop) => (
                      <option key={crop.id} value={crop.id}>
                        {crop.translations?.[lang] || crop.name}
                      </option>
                    ))}
                  </optgroup>
                ))}
              </select>
            </div>

            {/* District */}
            <div className="form-group">
              <label className="form-label" htmlFor="district">{t("district")}</label>
              <select
                id="district"
                className="form-select"
                value={districtId}
                onChange={(e) => setDistrictId(e.target.value)}
                disabled={optionsState !== "ready"}
              >
                <option value="">{t("district_placeholder")}</option>
                {Object.entries(groupBy(districts, "state")).map(([state, group]) => (
                  <optgroup key={state} label={state}>
                    {group.map((d) => (
                      <option key={d.id} value={d.id}>
                        {d.name}
                      </option>
                    ))}
                  </optgroup>
                ))}
              </select>
            </div>

            {/* Season */}
            <div className="form-group">
              <label className="form-label">{t("season")}</label>
              <div className="radio-group">
                {[
                  { value: "kharif", key: "season_kharif" },
                  { value: "rabi", key: "season_rabi" },
                  { value: "zaid", key: "season_zaid" },
                ].map((s) => (
                  <div className="radio-option" key={s.value}>
                    <input
                      type="radio"
                      id={`season-${s.value}`}
                      name="season"
                      value={s.value}
                      checked={season === s.value}
                      onChange={(e) => setSeason(e.target.value)}
                    />
                    <label htmlFor={`season-${s.value}`}>{t(s.key)}</label>
                  </div>
                ))}
              </div>
            </div>

            {/* Symptom Text */}
            <div className="form-group">
              <label className="form-label" htmlFor="symptoms">
                {t("symptoms")}
                <span style={{ color: "var(--text-muted)", fontWeight: 400, marginLeft: 8 }}>
                  {t("any_language")}
                </span>
              </label>
              <div style={{ display: "flex", gap: "var(--space-sm)", alignItems: "flex-start" }}>
                <textarea
                  id="symptoms"
                  className="form-textarea"
                  placeholder={t("symptoms_placeholder")}
                  value={symptomText}
                  onChange={(e) => setSymptomText(e.target.value)}
                  style={{ flex: 1 }}
                />
                <button
                  type="button"
                  className={`voice-btn ${isRecording ? "recording" : ""}`}
                  onClick={handleVoiceInput}
                  title={t("voice_input")}
                  aria-label={t("voice_input")}
                  id="voice-input-btn"
                >
                  🎤
                </button>
              </div>
              {isRecording && (
                <p style={{ color: "var(--accent-coral)", fontSize: "var(--font-size-xs)", marginTop: 4, animation: "pulse 1s ease-in-out infinite" }}>
                  {t("recording")}
                </p>
              )}
            </div>

            {error && (
              <div className="card card-accent-coral" role="alert" style={{ marginBottom: "var(--space-md)" }}>
                <p>{errorText(error, t)}</p>
                {optionsState === "failed" && (
                  <button
                    type="button"
                    className="btn btn-secondary"
                    style={{ marginTop: "var(--space-sm)" }}
                    onClick={() => { setError(null); loadOptions(); }}
                  >
                    {t("retry")}
                  </button>
                )}
              </div>
            )}

            {/* Submit */}
            <button
              type="submit"
              className="btn btn-primary btn-lg glow-pulse"
              style={{ width: "100%" }}
              disabled={isLoading || !image || !cropVarietyId}
              id="submit-diagnosis"
            >
              {isLoading ? (
                <>
                  <span className="spinner" style={{ width: 20, height: 20, borderWidth: 2 }} />
                  {t("analyzing")}
                </>
              ) : (
                `🔬 ${t("submit_diagnosis")}`
              )}
            </button>

            {(!image || !cropVarietyId) && (
              <p style={{ color: "var(--text-muted)", fontSize: "var(--font-size-xs)", textAlign: "center", marginTop: "var(--space-sm)" }}>
                {t(!image ? "need_photo" : "need_crop")}
              </p>
            )}
          </div>
        </div>
      </form>
    </div>
  );
}

"use client";

import { useState, useRef, useEffect } from "react";
import { useRouter } from "next/navigation";
import api, { V1_CROPS, getDeviceId } from "@/lib/api";
import { useLanguage } from "@/lib/LanguageProvider";
import { errorText } from "@/lib/errors";
import Icon from "../components/Icon";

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

const SEASONS = ["kharif", "rabi", "zaid"];
const SEASON_ICONS = { kharif: "rain", rabi: "cold", zaid: "sun" };

export default function DiagnosePage() {
  const router = useRouter();
  const fileInputRef = useRef(null);
  const recognitionRef = useRef(null);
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
  useEffect(() => () => recognitionRef.current?.abort(), []);

  const pickFile = async (file) => {
    if (!file) return;
    if (!file.type.startsWith("image/")) {
      setError(new Error(t("err_bad_photo")));
      return;
    }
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

  const handleVoiceInput = () => {
    if (isRecording) {
      recognitionRef.current?.stop();
      return;
    }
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
      if (event.results[event.results.length - 1].isFinal) {
        setSymptomText((prev) => (prev ? prev + " " : "") + transcript);
      }
    };

    recognitionRef.current = recognition;
    recognition.start();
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
    <div className="wrap page">
      <h1>{t("diag_title")}</h1>
      <p className="lead">{t("diag_lead")}</p>

      <form className="form panel" onSubmit={handleSubmit} style={{ marginTop: 28 }}>
        <div className="field">
          <span className="field-label">
            <span className="field-num">1</span>
            {t("f_photo")}
          </span>
          <input
            ref={fileInputRef}
            type="file"
            accept="image/*"
            onChange={(e) => pickFile(e.target.files?.[0])}
            hidden
            id="image-upload"
          />
          {imagePreview ? (
            <div className="photo-chosen">
              <img src={imagePreview} alt={t("photo_alt")} />
              <button
                type="button"
                className="btn btn-plain"
                onClick={() => fileInputRef.current?.click()}
              >
                {t("photo_change")}
              </button>
            </div>
          ) : (
            <button
              type="button"
              id="upload-area"
              className={`photo-pick${dragOver ? " drag" : ""}`}
              onClick={() => fileInputRef.current?.click()}
              onDragOver={(e) => {
                e.preventDefault();
                setDragOver(true);
              }}
              onDragLeave={() => setDragOver(false)}
              onDrop={handleDrop}
            >
              <Icon name="camera" size={44} />
              <strong>{t("photo_pick")}</strong>
              <span className="photo-example">
                <img src="/leaves/sample.jpg" alt="" />
                <span className="muted small">{t("photo_hint")}</span>
              </span>
            </button>
          )}
        </div>

        <div className="field">
          <label className="field-label" htmlFor="crop-variety">
            <span className="field-num">2</span>
            {t("f_crop")}
          </label>
          <select
            id="crop-variety"
            value={cropVarietyId}
            onChange={(e) => setCropVarietyId(e.target.value)}
            disabled={optionsState !== "ready"}
            required
          >
            <option value="">
              {optionsState === "loading" ? t("loading") : t("crop_placeholder")}
            </option>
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

        <div className="field">
          <label className="field-label" htmlFor="district">
            <span className="field-num">3</span>
            {t("f_district")} <span className="field-hint">{t("optional")}</span>
          </label>
          <select
            id="district"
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

        <fieldset className="field" style={{ border: 0, padding: 0, margin: "0 0 28px" }}>
          <legend className="field-label">
            <span className="field-num">4</span>
            {t("f_season")}
          </legend>
          <div className="choices">
            {SEASONS.map((s) => (
              <span key={s}>
                <input
                  type="radio"
                  id={`season-${s}`}
                  name="season"
                  value={s}
                  checked={season === s}
                  onChange={(e) => setSeason(e.target.value)}
                />
                <label htmlFor={`season-${s}`}>
                  <Icon name={SEASON_ICONS[s]} size={20} />
                  {t(`season_${s}`)}
                </label>
              </span>
            ))}
          </div>
        </fieldset>

        <div className="field">
          <label className="field-label" htmlFor="symptoms">
            <span className="field-num">5</span>
            {t("f_notes")} <span className="field-hint">{t("optional")}</span>
          </label>
          <p className="field-hint" style={{ margin: "0 0 8px" }}>
            {t("notes_hint")}
          </p>
          <textarea
            id="symptoms"
            placeholder={t("notes_placeholder")}
            value={symptomText}
            onChange={(e) => setSymptomText(e.target.value)}
          />
          <button
            type="button"
            className="btn btn-plain speak"
            aria-pressed={isRecording}
            onClick={handleVoiceInput}
            id="voice-input-btn"
          >
            <Icon name="mic" size={20} />
            {isRecording ? t("stop_speaking") : t("speak")}
          </button>
        </div>

        {error && (
          <div className="note note-bad" role="alert">
            <p>{errorText(error, t)}</p>
            {optionsState === "failed" && (
              <button
                type="button"
                className="btn btn-plain"
                onClick={() => {
                  setError(null);
                  loadOptions();
                }}
              >
                {t("retry")}
              </button>
            )}
          </div>
        )}

        <button
          type="submit"
          className="btn btn-block"
          disabled={isLoading || !image || !cropVarietyId}
          id="submit-diagnosis"
        >
          <Icon name="search" size={20} />
          {isLoading ? t("analyzing") : t("submit")}
        </button>
        {(!image || !cropVarietyId) && (
          <p className="muted small" style={{ marginTop: 8 }}>
            {t(!image ? "need_photo" : "need_crop")}
          </p>
        )}
        <p className="muted small" style={{ marginTop: 8 }}>{t("consent_note")}</p>
      </form>
    </div>
  );
}

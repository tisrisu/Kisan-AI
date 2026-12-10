"use client";

/**
 * KisanAI — History Page
 * Lists this browser's past diagnoses, newest first.
 */

import { useState, useEffect } from "react";
import api, { getDeviceId } from "@/lib/api";
import { useLanguage } from "@/lib/LanguageProvider";
import { RevealSection } from "@/lib/animations";
import { errorText } from "@/lib/errors";
import Link from "next/link";

const SEVERITY_COLOR = {
  mild: "var(--accent-green)",
  moderate: "var(--accent-orange)",
  severe: "var(--accent-coral)",
};

export default function HistoryPage() {
  const { t, lang } = useLanguage();
  const [items, setItems] = useState(null);
  const [error, setError] = useState(null);
  const [filter, setFilter] = useState("all");

  const load = () => {
    setError(null);
    setItems(null);
    api.getHistory(getDeviceId())
      .then((res) => setItems(res.items))
      .catch(setError);
  };

  useEffect(load, []);

  if (error) {
    return (
      <div className="container" style={{ padding: "var(--space-3xl) var(--space-xl)" }}>
        <div className="card card-accent-coral" role="alert">
          <p>{errorText(error, t)}</p>
          <button className="btn btn-secondary" style={{ marginTop: "var(--space-md)" }} onClick={load}>
            {t("retry")}
          </button>
        </div>
      </div>
    );
  }

  if (!items) {
    return (
      <div className="container" style={{ padding: "var(--space-3xl) var(--space-xl)" }}>
        <div className="loading-spinner">
          <div className="spinner" />
          <p className="loading-text">{t("loading")}</p>
        </div>
      </div>
    );
  }

  const filtered = filter === "all" ? items :
    filter === "pending" ? items.filter((h) => !h.feedback_given) :
    items.filter((h) => h.feedback_given);

  return (
    <div className="container" style={{ padding: "var(--space-3xl) var(--space-xl)" }}>
      <div className="animate-in">
        <div className="section-label">📋 {t("history_label")}</div>
        <h1 className="section-title">{t("history_title")}</h1>
        <p className="section-subtitle" style={{ marginBottom: "var(--space-xl)" }}>
          {t("history_subtitle")}
        </p>
      </div>

      {items.length > 0 && (
        <div style={{ display: "flex", gap: "var(--space-sm)", marginBottom: "var(--space-xl)", flexWrap: "wrap" }}>
          {[
            { value: "all", key: "filter_all" },
            { value: "pending", key: "filter_pending" },
            { value: "reviewed", key: "filter_reviewed" },
          ].map((f) => (
            <button
              key={f.value}
              className={`btn ${filter === f.value ? "btn-primary" : "btn-ghost"} btn-sm`}
              onClick={() => setFilter(f.value)}
            >
              {t(f.key)}
            </button>
          ))}
        </div>
      )}

      <div className="history-timeline">
        {filtered.map((item, idx) => {
          const level = item.severity?.toLowerCase();
          return (
            <RevealSection key={item.submission_id} delay={idx * 80}>
              <Link href={`/results/${item.diagnosis_id}`} className="card card-shimmer history-item" style={{ color: "inherit", textDecoration: "none" }}>
                <div
                  className="history-thumb"
                  style={{
                    background: "var(--bg-elevated)",
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                    fontSize: 32,
                  }}
                >
                  🌿
                </div>

                <div className="history-info">
                  <h3 style={{ display: "flex", alignItems: "center", gap: "var(--space-sm)", flexWrap: "wrap" }}>
                    {item.disease_name}
                    {level && (
                      <span className="badge" style={{ background: `${SEVERITY_COLOR[level]}22`, color: SEVERITY_COLOR[level] }}>
                        {item.severity}
                      </span>
                    )}
                  </h3>
                  <div className="history-meta">
                    {item.crop_name && <span>🌾 {item.crop_name}</span>}
                    {item.district_name && <span>📍 {item.district_name}</span>}
                    {item.season && <span>🗓️ {t(`season_${item.season}`)}</span>}
                    <span style={{ fontFamily: "var(--font-mono)" }}>{item.confidence}%</span>
                  </div>
                </div>

                <div style={{ textAlign: "right" }}>
                  <p style={{ fontSize: "var(--font-size-xs)", color: "var(--text-muted)", marginBottom: "var(--space-sm)" }}>
                    {new Date(item.created_at).toLocaleDateString(`${lang}-IN`, {
                      day: "numeric", month: "short", year: "numeric",
                    })}
                  </p>
                  {item.feedback_given ? (
                    <span className="badge badge-green">✓ {t("filter_reviewed")}</span>
                  ) : (
                    <span className="badge badge-orange">{t("give_feedback")}</span>
                  )}
                </div>
              </Link>
            </RevealSection>
          );
        })}
      </div>

      {filtered.length === 0 && (
        <div className="card" style={{ textAlign: "center", padding: "var(--space-3xl)" }}>
          <div style={{ fontSize: 48, marginBottom: "var(--space-md)" }}>🌱</div>
          <h3 style={{ marginBottom: "var(--space-sm)" }}>{t("no_history")}</h3>
          <p style={{ color: "var(--text-tertiary)", marginBottom: "var(--space-lg)" }}>
            {t("no_history_desc")}
          </p>
          <Link href="/diagnose" className="btn btn-primary">{t("new_diagnosis")}</Link>
        </div>
      )}
    </div>
  );
}

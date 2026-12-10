"use client";

import { useState, useEffect } from "react";
import Link from "next/link";
import api, { getDeviceId, getToken } from "@/lib/api";
import { useLanguage } from "@/lib/LanguageProvider";
import { errorText } from "@/lib/errors";

const FILTERS = ["all", "pending", "reviewed"];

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
      <div className="wrap page">
        <h1>{t("hist_title")}</h1>
        <div className="note note-bad" role="alert">
          <p>{errorText(error, t)}</p>
          <button type="button" className="btn btn-plain" onClick={load}>
            {t("retry")}
          </button>
        </div>
      </div>
    );
  }

  if (!items) {
    return (
      <div className="wrap page">
        <h1>{t("hist_title")}</h1>
        <p className="loading">{t("loading")}</p>
      </div>
    );
  }

  const filtered =
    filter === "all" ? items :
    filter === "pending" ? items.filter((h) => !h.feedback_given) :
    items.filter((h) => h.feedback_given);

  return (
    <div className="wrap page">
      <h1>{t("hist_title")}</h1>
      <p className="lead">{t(getToken() ? "hist_lead_account" : "hist_lead")}</p>

      {items.length > 0 && (
        <div className="filters" style={{ marginTop: 20 }}>
          {FILTERS.map((f) => (
            <button key={f} type="button" aria-pressed={filter === f} onClick={() => setFilter(f)}>
              {t(`filter_${f}`)}
            </button>
          ))}
        </div>
      )}

      {filtered.length > 0 ? (
        <ul className="rows">
          {filtered.map((item) => (
            <li key={item.submission_id}>
              <Link href={`/results/${item.diagnosis_id}`}>
                <span>
                  <span className="name">{item.disease_name || t("no_result")}</span>
                  <br />
                  <span className="meta">
                    {[
                      item.crop_name,
                      item.district_name,
                      item.season && t(`season_${item.season}`),
                      item.confidence != null && `${item.confidence}%`,
                    ]
                      .filter(Boolean)
                      .join(" · ")}
                  </span>
                </span>
                <span className="side">
                  {new Date(item.created_at).toLocaleDateString(`${lang}-IN`, {
                    day: "numeric",
                    month: "short",
                    year: "numeric",
                  })}
                  <br />
                  <span className={`tag${item.feedback_given ? " tag-done" : ""}`}>
                    {t(item.feedback_given ? "tag_done" : "tag_pending")}
                  </span>
                </span>
              </Link>
            </li>
          ))}
        </ul>
      ) : (
        <div style={{ marginTop: 20 }}>
          <p>{t(items.length === 0 ? "hist_empty" : "hist_empty_filter")}</p>
          {items.length === 0 && (
            <Link href="/diagnose" className="btn">
              {t("home_start")}
            </Link>
          )}
        </div>
      )}
    </div>
  );
}

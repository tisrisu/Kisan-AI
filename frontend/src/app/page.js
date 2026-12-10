"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import api, { V1_CROPS } from "@/lib/api";
import { useLanguage } from "@/lib/LanguageProvider";

export default function HomePage() {
  const { t, lang } = useLanguage();
  const [diseases, setDiseases] = useState([]);

  useEffect(() => {
    // The disease list is extra detail; the page still works without it.
    api.getDiseases().then(setDiseases).catch(() => {});
  }, []);

  const forCrop = (crop) =>
    diseases.filter((d) => d.affected_crops?.[0]?.toLowerCase() === crop.toLowerCase());

  return (
    <div className="wrap page">
      <section className="hero">
        <h1>{t("home_title")}</h1>
        <p className="lead">{t("home_lead")}</p>
        <div className="actions">
          <Link href="/diagnose" className="btn">
            {t("home_start")}
          </Link>
        </div>
      </section>

      <section className="section">
        <h2>{t("home_how")}</h2>
        <ol className="steps">
          <li>{t("step_1")}</li>
          <li>{t("step_2")}</li>
          <li>{t("step_3")}</li>
          <li>{t("step_4")}</li>
        </ol>
      </section>

      <section className="section">
        <h2>{t("home_crops")}</h2>
        <div className="crops">
          {V1_CROPS.map((crop) => (
            <div key={crop} className="box">
              <h3>{t(`crop_${crop.toLowerCase()}`)}</h3>
              {forCrop(crop).length > 0 && (
                <ul>
                  {forCrop(crop).map((d) => (
                    <li key={d.id}>{d.translations?.[lang] || d.name}</li>
                  ))}
                </ul>
              )}
            </div>
          ))}
        </div>
        <p className="muted small" style={{ marginTop: 12 }}>
          {t("home_crops_note")}
        </p>
      </section>

      <section className="section">
        <h2>{t("home_limits")}</h2>
        <ul className="list">
          <li>{t("limit_1")}</li>
          <li>{t("limit_2")}</li>
          <li>{t("limit_3")}</li>
        </ul>
      </section>
    </div>
  );
}

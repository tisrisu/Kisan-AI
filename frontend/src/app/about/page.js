"use client";

import { useLanguage } from "@/lib/LanguageProvider";

// Dataset names stay in English in every language; they are titles of published works.
const DATASETS = [
  ["Rice", "RiceLeafDisease-BD5, RiceLeafBD, Rice Leaf Bacterial and Fungal Disease (Mendeley Data, Bangladesh)"],
  ["Wheat", "Wheat disease images, John Innes Centre (Zenodo 7573133)"],
  ["Wheat", "Wheat Leaf Dataset, Holeta, Ethiopia (Mendeley Data)"],
  ["Wheat", "Leaf rust field images, IARI (Mendeley Data)"],
  ["Potato", "Irish Potato Imagery Dataset, Tanzania (Zenodo 8286529)"],
];

export default function AboutPage() {
  const { t } = useLanguage();

  return (
    <div className="wrap page">
      <div className="prose">
        <h1>{t("about_title")}</h1>
        <p className="lead">{t("about_lead")}</p>

        <section className="section">
          <h2>{t("about_how_h")}</h2>
          <p>{t("about_how_p")}</p>
        </section>

        <section className="section">
          <h2>{t("about_fb_h")}</h2>
          <p>{t("about_fb_p")}</p>
        </section>

        <section className="section">
          <h2>{t("about_limits_h")}</h2>
          <ul>
            <li>{t("limit_1")}</li>
            <li>{t("limit_2")}</li>
            <li>{t("limit_3")}</li>
            <li>{t("limit_4")}</li>
          </ul>
        </section>

        <section className="section">
          <h2>{t("about_data_h")}</h2>
          <p>{t("about_data_p")}</p>
          <ul>
            {DATASETS.map(([crop, name]) => (
              <li key={name}>
                <strong>{t(`crop_${crop.toLowerCase()}`)}:</strong> {name}
              </li>
            ))}
          </ul>
        </section>

        <section className="section">
          <h2>{t("about_privacy_h")}</h2>
          <p>{t("about_privacy_p")}</p>
        </section>
      </div>
    </div>
  );
}

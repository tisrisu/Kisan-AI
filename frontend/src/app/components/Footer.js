"use client";

import { useLanguage } from "@/lib/LanguageProvider";

export default function Footer() {
  const { t } = useLanguage();
  return (
    <footer className="footer">
      <div className="wrap">
        <p>{t("footer_note")}</p>
      </div>
    </footer>
  );
}

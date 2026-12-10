"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useLanguage } from "@/lib/LanguageProvider";
import { LANGUAGES } from "@/lib/i18n";
import Icon from "./Icon";

const LINKS = [
  ["/", "nav_home"],
  ["/diagnose", "nav_diagnose"],
  ["/history", "nav_history"],
  ["/about", "nav_about"],
  ["/account", "nav_account"],
];

export default function Navbar() {
  const { lang, setLang, t } = useLanguage();
  const path = usePathname();

  return (
    <>
      <div className="langbar">
        <div className="wrap">
          <span className="langbar-label">{t("lang_label")}</span>
          {LANGUAGES.map((l) => (
            <button
              key={l.code}
              type="button"
              lang={l.code}
              aria-pressed={lang === l.code}
              onClick={() => setLang(l.code)}
            >
              {l.name}
            </button>
          ))}
        </div>
      </div>
      <header className="header">
        <div className="wrap">
          <Link href="/" className="brand">
            <Icon name="leaf" size={26} />
            Kisan<span>AI</span>
          </Link>
          <nav className="nav">
            {LINKS.map(([href, key]) => {
              const active = href === "/" ? path === "/" : path.startsWith(href);
              return (
                <Link key={href} href={href} aria-current={active ? "page" : undefined}>
                  {t(key)}
                </Link>
              );
            })}
          </nav>
        </div>
      </header>
    </>
  );
}

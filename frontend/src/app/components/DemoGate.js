"use client";

import { useEffect, useState } from "react";
import api, { setDemoKey } from "@/lib/api";
import { useLanguage } from "@/lib/LanguageProvider";

// Shows a password form instead of the page when the server has DEMO_PASSWORD set.
// If the server cannot be reached the page shows as usual, with its own offline handling.
export default function DemoGate({ children }) {
  const { t } = useLanguage();
  const [state, setState] = useState("checking");
  const [key, setKey] = useState("");
  const [wrong, setWrong] = useState(false);

  const check = () =>
    api.demoCheck()
      .then(() => setState("open"))
      .catch((e) => {
        if (e.status === 401) {
          setDemoKey(null);
          setState("locked");
          return true;
        }
        setState("open");
        return false;
      });

  useEffect(() => {
    check();
  }, []);

  const submit = async (e) => {
    e.preventDefault();
    setDemoKey(key);
    setWrong(await check());
  };

  if (state === "open") return children;
  if (state === "checking") return <div className="wrap page"><p className="loading">{t("loading")}</p></div>;

  return (
    <div className="wrap page">
      <h1>{t("demo_title")}</h1>
      <p className="lead">{t("demo_lead")}</p>
      <form className="form panel" onSubmit={submit} style={{ marginTop: 20, maxWidth: 420 }}>
        {wrong && (
          <div className="note note-bad" role="alert">
            <p>{t("demo_wrong")}</p>
          </div>
        )}
        <div className="field">
          <label className="field-label" htmlFor="demo-key">{t("demo_label")}</label>
          <input
            id="demo-key" type="password" value={key} required autoFocus
            onChange={(e) => setKey(e.target.value)} autoComplete="current-password"
          />
        </div>
        <button type="submit" className="btn btn-block">{t("demo_btn")}</button>
      </form>
    </div>
  );
}

"use client";

import { useState, useEffect } from "react";
import api, { V1_CROPS, getToken, setToken } from "@/lib/api";
import { useLanguage } from "@/lib/LanguageProvider";
import { errorText } from "@/lib/errors";

const EMPTY = { name: "", phone: "", pin: "", village: "", district_id: "", crop_variety_id: "" };

// Profile fields as the API wants them: blank text and blank selects become null.
function profileBody(form) {
  return {
    name: form.name.trim(),
    village: form.village.trim() || null,
    district_id: form.district_id ? Number(form.district_id) : null,
    crop_variety_id: form.crop_variety_id ? Number(form.crop_variety_id) : null,
  };
}

export default function AccountPage() {
  const { t, lang } = useLanguage();
  const [farmer, setFarmer] = useState(null);
  const [summary, setSummary] = useState(null);
  const [checking, setChecking] = useState(true);
  const [mode, setMode] = useState("in");
  const [form, setForm] = useState(EMPTY);
  const [crops, setCrops] = useState([]);
  const [districts, setDistricts] = useState([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [saved, setSaved] = useState(false);

  const set = (key) => (e) => {
    setForm((f) => ({ ...f, [key]: e.target.value }));
    setSaved(false);
  };

  const showAccount = (me) => {
    setFarmer(me);
    setForm({
      ...EMPTY,
      name: me.name,
      village: me.village || "",
      district_id: me.district_id ?? "",
      crop_variety_id: me.crop_variety_id ?? "",
    });
    api.getSummary().then(setSummary).catch(() => setSummary(null));
  };

  const failed = (e) => {
    if (e.status === 401 && farmer) {
      setToken(null);
      setFarmer(null);
      setForm(EMPTY);
      setError(new Error(t("acc_err_expired")));
      return;
    }
    const known = { 401: "acc_err_wrong", 409: "acc_err_taken", 429: "acc_err_locked" }[e.status];
    setError(known ? new Error(t(known)) : e);
  };

  useEffect(() => {
    Promise.all([api.getCrops(), api.getDistricts()])
      .then(([cropList, districtList]) => {
        setCrops(cropList.filter((c) => V1_CROPS.includes(c.category)));
        setDistricts(districtList);
      })
      .catch(() => {});

    if (!getToken()) {
      setChecking(false);
      return;
    }
    api.getMe()
      .then(showAccount)
      .catch((e) => {
        if (e.status === 401) {
          setToken(null);
          setError(new Error(t("acc_err_expired")));
        } else {
          setError(e);
        }
      })
      .finally(() => setChecking(false));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const signIn = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const res = mode === "in"
        ? await api.login(form.phone, form.pin)
        : await api.register({ ...profileBody(form), phone: form.phone, pin: form.pin });
      setToken(res.token);
      showAccount(res.farmer);
    } catch (err) {
      failed(err);
    } finally {
      setBusy(false);
    }
  };

  const save = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      showAccount(await api.updateMe(profileBody(form)));
      setSaved(true);
    } catch (err) {
      failed(err);
    } finally {
      setBusy(false);
    }
  };

  const signOut = async () => {
    await api.logout().catch(() => {});
    setToken(null);
    setFarmer(null);
    setSummary(null);
    setForm(EMPTY);
    setMode("in");
  };

  const profileFields = (
    <>
      <div className="field">
        <label className="field-label" htmlFor="acc-name">{t("f_name")}</label>
        <input id="acc-name" value={form.name} onChange={set("name")} maxLength={100} required autoComplete="name" />
      </div>
      <div className="field">
        <label className="field-label" htmlFor="acc-village">
          {t("f_village")} <span className="field-hint">{t("optional")}</span>
        </label>
        <input id="acc-village" value={form.village} onChange={set("village")} maxLength={100} />
      </div>
      <div className="field">
        <label className="field-label" htmlFor="acc-district">
          {t("f_district")} <span className="field-hint">{t("optional")}</span>
        </label>
        <select id="acc-district" value={form.district_id} onChange={set("district_id")}>
          <option value="">{t("district_placeholder")}</option>
          {districts.map((d) => (
            <option key={d.id} value={d.id}>{d.name}, {d.state}</option>
          ))}
        </select>
      </div>
      <div className="field">
        <label className="field-label" htmlFor="acc-crop">
          {t("f_main_crop")} <span className="field-hint">{t("optional")}</span>
        </label>
        <select id="acc-crop" value={form.crop_variety_id} onChange={set("crop_variety_id")}>
          <option value="">{t("crop_placeholder")}</option>
          {crops.map((c) => (
            <option key={c.id} value={c.id}>{c.translations?.[lang] || c.name}</option>
          ))}
        </select>
      </div>
    </>
  );

  const errorNote = error && (
    <div className="note note-bad" role="alert">
      <p>{errorText(error, t)}</p>
    </div>
  );

  if (checking) {
    return (
      <div className="wrap page">
        <h1>{t("acc_title")}</h1>
        <p className="loading">{t("loading")}</p>
      </div>
    );
  }

  if (!farmer) {
    return (
      <div className="wrap page">
        <h1>{t("acc_title")}</h1>
        <p className="lead">{t("acc_lead")}</p>

        <div className="filters" style={{ marginTop: 20 }}>
          {["in", "up"].map((m) => (
            <button key={m} type="button" aria-pressed={mode === m} onClick={() => { setMode(m); setError(null); }}>
              {t(m === "in" ? "acc_tab_in" : "acc_tab_up")}
            </button>
          ))}
        </div>

        <form className="form panel" onSubmit={signIn} style={{ marginTop: 20 }}>
          {errorNote}
          <div className="field">
            <label className="field-label" htmlFor="acc-phone">{t("f_phone")}</label>
            <input
              id="acc-phone" value={form.phone} onChange={set("phone")}
              type="tel" inputMode="numeric" pattern="[6-9][0-9]{9}" maxLength={10}
              placeholder="98XXXXXXXX" required autoComplete="tel-national"
            />
          </div>
          <div className="field">
            <label className="field-label" htmlFor="acc-pin">{t("f_pin")}</label>
            <input
              id="acc-pin" value={form.pin} onChange={set("pin")}
              type="password" inputMode="numeric" pattern="[0-9]{4}" maxLength={4} required
              autoComplete={mode === "in" ? "current-password" : "new-password"}
            />
            {mode === "up" && <p className="muted small" style={{ marginTop: 6 }}>{t("pin_hint")}</p>}
          </div>
          {mode === "up" && profileFields}
          <button type="submit" className="btn btn-block" disabled={busy}>
            {t(mode === "in" ? "acc_signin_btn" : "acc_signup_btn")}
          </button>
        </form>
      </div>
    );
  }

  const day = (iso) =>
    new Date(iso).toLocaleDateString(`${lang}-IN`, { day: "numeric", month: "short", year: "numeric" });

  return (
    <div className="wrap page">
      <h1>{t("acc_title")}</h1>
      <p className="lead">{farmer.name} · {farmer.phone}</p>

      <section className="section">
        <h2>{t("acc_summary")}</h2>
        <dl className="stats">
          <div><dt>{t("sum_total")}</dt><dd>{summary?.total_checks ?? "–"}</dd></div>
          <div><dt>{t("sum_right")}</dt><dd>{summary?.confirmed_right ?? "–"}</dd></div>
          <div><dt>{t("sum_wrong")}</dt><dd>{summary?.marked_wrong ?? "–"}</dd></div>
          <div>
            <dt>{t("sum_last")}</dt>
            <dd style={{ fontSize: "1.1rem" }}>
              {summary?.last_check_at ? day(summary.last_check_at) : t("sum_none")}
            </dd>
          </div>
        </dl>
      </section>

      <section className="section">
        <h2>{t("acc_profile")}</h2>
        <form className="form panel" onSubmit={save}>
          {errorNote}
          {profileFields}
          <button type="submit" className="btn" disabled={busy}>{t("acc_save")}</button>
          {saved && <span role="status" style={{ marginLeft: 12 }}>{t("acc_saved")}</span>}
        </form>
      </section>

      <div className="actions">
        <button type="button" className="btn btn-plain" onClick={signOut}>{t("acc_signout")}</button>
      </div>
    </div>
  );
}

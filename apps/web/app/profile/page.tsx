"use client";

import { useEffect, useState } from "react";
import { request } from "../api";

type ProfileData = {
  gender: "women" | "men";
  budget_aed: number;
  modest: boolean;
  colors: string[];
  fits: string[];
  styles: string[];
  preferred_materials: string[];
  sizes: Record<string, string>;
};

const EMPTY: ProfileData = {
  gender: "women",
  budget_aed: 1000,
  modest: false,
  colors: [],
  fits: [],
  styles: [],
  preferred_materials: [],
  sizes: {},
};

function parseList(value: string): string[] {
  return value.split(",").map(s => s.trim()).filter(Boolean);
}

export default function Profile() {
  const [profile, setProfile] = useState<ProfileData>(EMPTY);
  const [colorsText, setColorsText] = useState("");
  const [materialsText, setMaterialsText] = useState("");
  const [styles,setStyles]=useState("");
  const [fits,setFits]=useState("");
  const [topSize, setTopSize] = useState("");
  const [bottomSize, setBottomSize] = useState("");
  const [shoeSize, setShoeSize] = useState("");
  const [status, setStatus] = useState("Loading profile…");
  const [loaded,setLoaded]=useState(false);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    let current = true;
    void request("/profile")
      .then(data => {
        if (!current) return;
        const p: ProfileData = data.profile;
        setProfile(p);
        setStyles(p.styles.join(", "));
        setFits(p.fits.join(", "));
        setColorsText(p.colors.join(", "));
        setMaterialsText(p.preferred_materials.join(", "));
        setTopSize(p.sizes.shirt || p.sizes.top || "");
        setBottomSize(p.sizes.trousers || p.sizes.skirt || p.sizes.bottom || "");
        setShoeSize(p.sizes.shoes || "");
        setLoaded(true);
        setStatus("Ready");
      })
      .catch(() => { if (current) setStatus("Sign in again to load profile."); });
    return () => { current = false; };
  }, []);

  async function save(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    setStatus("Saving…");
    const sizes: Record<string, string> = {};
    if (topSize.trim()) sizes.top = topSize.trim();
    if (bottomSize.trim()) sizes.bottom = bottomSize.trim();
    if (shoeSize.trim()) sizes.shoes = shoeSize.trim();
    const body: ProfileData = {
      gender: profile.gender,
      budget_aed: Number(profile.budget_aed),
      modest: profile.modest,
      colors: parseList(colorsText),
      fits: parseList(fits),
      styles: parseList(styles),
      preferred_materials: parseList(materialsText),
      sizes,
    };
    try {
      await request("/profile", "PUT", body);
      setProfile(body);
      setStatus("Profile saved for this session.");
    } catch {
      setStatus("Could not save profile.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <main>
      <small>Local preview · Guest account</small>
      <h1>My Style &amp; Profile</h1>
      <section>
        <h2>Privacy</h2>
        <p>
          This preview uses synthetic media and a UAE research snapshot. No personal photos
          or recordings are saved, and no unverified retailer images are sent to external models.
        </p>
      </section>
      <section>
        <h2>Style preferences</h2>
        <form onSubmit={save}>
          <fieldset disabled={!loaded || saving} className="mt-4 grid max-w-xl gap-4">
          <label className="grid gap-1">
            <span>Catalog section</span>
            <select
              className="rounded-lg border border-[#d6c8b6] bg-white px-3 py-2"
              value={profile.gender}
              onChange={e => setProfile({ ...profile, gender: e.target.value as "women" | "men" })}
            >
              <option value="women">Women</option>
              <option value="men">Men</option>
            </select>
          </label>
          <label className="grid gap-1">
            <span>Default budget (AED)</span>
            <input
              type="number"
              min={50}
              max={20000}
              className="rounded-lg border border-[#d6c8b6] bg-white px-3 py-2"
              value={profile.budget_aed}
              onChange={e => setProfile({ ...profile, budget_aed: Number(e.target.value) })}
            />
          </label>
          <label className="flex items-center gap-3">
            <input
              type="checkbox"
              checked={profile.modest}
              onChange={e => setProfile({ ...profile, modest: e.target.checked })}
            />
            <span>Modest coverage preference (long sleeves and long bottoms)</span>
          </label>
          <label className="grid gap-1">
            <span>Preferred colors (comma-separated)</span>
            <input
              type="text"
              placeholder="white, beige, navy"
              className="rounded-lg border border-[#d6c8b6] bg-white px-3 py-2"
              value={colorsText}
              onChange={e => setColorsText(e.target.value)}
            />
          </label>
          <label className="grid gap-1">
            <span>Preferred materials (comma-separated)</span>
            <input
              type="text"
              placeholder="linen, cotton"
              className="rounded-lg border border-[#d6c8b6] bg-white px-3 py-2"
              value={materialsText}
              onChange={e => setMaterialsText(e.target.value)}
            />
          </label>
          <label>Preferred styles<input className="block w-full border rounded-lg p-3" placeholder="casual, office" value={styles} onChange={e=>setStyles(e.target.value)}/></label>
          <label>Preferred fits<input className="block w-full border rounded-lg p-3" placeholder="slim, regular" value={fits} onChange={e=>setFits(e.target.value)}/></label>
          <div className="grid gap-3 sm:grid-cols-3">
            <label className="grid gap-1">
              <span>Top / shirt size</span>
              <input
                type="text"
                placeholder="M"
                className="rounded-lg border border-[#d6c8b6] bg-white px-3 py-2"
                value={topSize}
                onChange={e => setTopSize(e.target.value)}
              />
            </label>
            <label className="grid gap-1">
              <span>Bottom size</span>
              <input
                type="text"
                placeholder="40"
                className="rounded-lg border border-[#d6c8b6] bg-white px-3 py-2"
                value={bottomSize}
                onChange={e => setBottomSize(e.target.value)}
              />
            </label>
            <label className="grid gap-1">
              <span>Shoe size</span>
              <input
                type="text"
                placeholder="42"
                className="rounded-lg border border-[#d6c8b6] bg-white px-3 py-2"
                value={shoeSize}
                onChange={e => setShoeSize(e.target.value)}
              />
            </label>
          </div>
          <div className="flex items-center gap-4 pt-2">
            <button type="submit" disabled={saving}>
              {saving ? "Saving…" : "Save preferences"}
            </button>
            <span role="status" className="text-sm text-[#6b564e]">
              {status}
            </span>
          </div>
          </fieldset>
        </form>
      </section>
    </main>
  );
}

"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";
import { signInAnonymously, signOut } from "firebase/auth";
import { localAuth, request } from "./api";

export function Gate({children}: {children: React.ReactNode}) {
  const [uid, setUid] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const path = usePathname();
  async function enter() {
    setBusy(true);
    setError("");
    try {
      await signInAnonymously(localAuth());
      const me=await request("/me");
      if(!me.personal || me.provider!=="gemini")throw Error("Gemini unavailable");
      setUid(me.profile.uid);
    } catch {
      setError("Check the local Auth emulator and API, then try again.");
    } finally { setBusy(false); }
  }
  async function leave() {
    window.dispatchEvent(new Event("studio:leave"));
    setUid("");
    await request("/sessions","DELETE").catch(()=>{});
    await signOut(localAuth());
  }
  return <div className="mx-auto max-w-6xl px-6 pb-12">
    <header className="flex flex-wrap items-center justify-between gap-6 py-6">
      <strong>{process.env.NEXT_PUBLIC_APP_NAME || "Talla"}</strong>
      {uid && <nav className="flex flex-wrap items-center gap-6">
        <Link aria-current={path === "/" ? "page" : undefined} href="/">Studio</Link>
        <Link aria-current={path === "/profile" ? "page" : undefined} href="/profile">My Style &amp; Profile</Link>
        <button className="quiet" onClick={leave}>Sign out</button>
      </nav>}
    </header>
    {uid ? children : <main className="welcome">
      <small>Your private fitting room</small>
      <h1>Personal Styling Studio</h1>
      <p>Speak with your stylist, explore the collection and try on a look.</p>
      <button disabled={busy} onClick={enter}>{busy ? "Signing in…" : "Enter Studio"}</button>
      {error && <p role="alert">{error}</p>}
    </main>}
  </div>;
}

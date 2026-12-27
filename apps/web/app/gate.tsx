"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { onAuthStateChanged, signInAnonymously, signOut } from "firebase/auth";
import { localAuth, request } from "./api";

const version="2026-12-27.1";
const receipt=(uid:string)=>"talla:privacy:"+uid;
function accepted(uid:string){
  try{
    const saved=JSON.parse(localStorage.getItem(receipt(uid))||"null");
    return saved?.version===version && Number.isFinite(Date.parse(saved.acceptedAt));
  }catch{return false;}
}

export function Privacy(){
  return <details id="privacy" className="policy">
    <summary>Privacy policy</summary>
    <small>Version {version}</small>
    <p>Entering the Studio creates a local guest account. This browser remembers your Firebase sign-in, policy version and acceptance time. Sign out on shared devices.</p>
    <h3>Calls and recommendations</h3>
    <p>Start Call requests access to your microphone and camera. Enabled audio and camera frames go to Google Gemini Live for real-time conversation, captions and visual styling advice. Mute or pause either input to stop sending it. Ending a call releases both devices. Talla does not record these streams.</p>
    <p>Your requests and relevant preferences help Gemini select outfits from the catalog. Talla checks prices and constraints. Product sizes and availability can change.</p>
    <h3>Photos and virtual try-on</h3>
    <p>Starting a call never creates a try-on photo. Capture takes one still from your call. Selecting an upload or reusing a photo also requests an edit. Each action sends the photo and selected garment images to Google Gemini for a paid preview. Only use your own adult photograph. Results may differ from actual fit.</p>
    <h3>Storage and deletion</h3>
    <p>Reference and generated images stay in private server memory during your session. The session starts with a 15-minute expiry that extends during active calls. Use Delete photo &amp; previews, replace the reference or sign out to remove session images. A new outfit discards previous previews. Ending a call alone keeps the reference available until session expiry.</p>
    <p>Refresh to clear local captions. Profile preferences stay in the local backend until edited or the service restarts. Sign out to remove this browser's acceptance and sign-in. Technical usage and cost records exclude photos and transcripts.</p>
    <p>Deleting local data cannot recall requests already sent to Google. Google may retain content for abuse monitoring under its <a href="https://ai.google.dev/gemini-api/terms" target="_blank" rel="noreferrer">Gemini API terms</a>.</p>
  </details>;
}

export function Gate({children}: {children: React.ReactNode}) {
  const [uid, setUid] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const path = usePathname();
  const [checked,check]=useState(false);
  const [known,remember]=useState(false);
  const [ready,loaded]=useState(false);
  useEffect(()=>{
    return onAuthStateChanged(localAuth(),user=>{
      remember(Boolean(user && accepted(user.uid)));
      setUid(current=>current===user?.uid?current:"");
      if(!user)check(false);
      loaded(true);
    });
  },[]);
  async function enter() {
    setBusy(true);
    setError("");
    try {
      const auth=localAuth();
      if(!auth.currentUser)await signInAnonymously(auth);
      const me=await request("/me").catch(async e=>{
        if(e.message==="Sign in again")await signOut(auth);
        throw e;
      });
      if(!me.personal || me.provider!=="gemini")throw Error("Gemini unavailable");
      const id=me.profile.uid;
      if(id!==auth.currentUser?.uid)throw Error();
      if(!accepted(id)){
        if(!checked){remember(false);return;}
        localStorage.setItem(receipt(id),JSON.stringify({version,acceptedAt:new Date().toISOString()}));
        remember(true);
      }
      setUid(id);
    } catch {
      setError("Check the local Auth emulator and API, then try again.");
    } finally { setBusy(false); }
  }
  async function leave() {
    window.dispatchEvent(new Event("studio:leave"));
    setUid("");
    await request("/sessions","DELETE").catch(()=>{});
    try{localStorage.removeItem(receipt(uid));}finally{await signOut(localAuth());}
  }
  return <div className="mx-auto max-w-7xl px-4 md:px-7 pb-12">
    <header className="flex flex-wrap items-center justify-between gap-3 py-3">
      <strong>{process.env.NEXT_PUBLIC_APP_NAME || "Talla"}</strong>
      {uid && <nav className="flex flex-wrap items-center gap-4">
        <Link aria-current={path === "/" ? "page" : undefined} href="/">Studio</Link>
        <Link aria-current={path === "/profile" ? "page" : undefined} href="/profile">My Style &amp; Profile</Link>
        <button className="quiet" onClick={leave}>Sign out</button>
      </nav>}
    </header>
    {uid ? children : <main className="welcome">
      <svg className="hanger" viewBox="0 0 160 80" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.6">
        <path d="M71 16a9 9 0 1 1 13 8q-4 2-4 8v3M80 35 13 62q-7 5 1 6h132q8-1 1-6L80 35Z"/>
        <path d="M49 48q31 27 62 0M25 68h110" strokeWidth="3"/>
      </svg>
      <small>Your private fitting room</small>
      <h1>Personal Styling Studio</h1>
      <p>Speak with your stylist, explore the collection and try on a look.</p>
      <div className="acceptance">
        {ready && !known && <input aria-label="I accept the privacy policy" type="checkbox" checked={checked} onChange={e=>check(e.target.checked)}/>}
        {ready && !known && <span>I accept the</span>}
        <Privacy/>
      </div>
      <button disabled={!ready || busy || (!known && !checked)} onClick={enter}>{busy ? "Signing in…" : "Enter Studio"}</button>
      {error && <p role="alert">{error}</p>}
    </main>}
  </div>;
}

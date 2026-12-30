"use client";
import Link from "next/link";
import Image from "next/image";
import { usePathname, useRouter } from "next/navigation";
import { createContext, useEffect, useLayoutEffect, useRef, useState } from "react";
import { signInAnonymously, onAuthStateChanged, signInWithEmailAndPassword, signOut } from "firebase/auth";
import { studioAuth, request } from "./api";
import {NavigationSkeleton,ProfileSkeleton,StudioSkeleton} from "./skeleton";

const version="2026-12-30.1";
const allowGuests=process.env.NEXT_PUBLIC_TALLA_ACCESS_MODE==="authenticated";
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
    <p>{!allowGuests && "Access is by invitation only. "}This browser remembers your Firebase sign-in, policy version and acceptance time. Sign out on shared devices.</p>
    <h3>Calls and recommendations</h3>
    <p>Start Call requests access to your microphone and camera. Enabled audio and camera frames go to Google Gemini Live for real-time conversation, captions and visual styling advice. Mute or pause either input to stop sending it. Ending a call releases both devices. Talla does not record these streams.</p>
    <p>Your requests and relevant preferences help Gemini select outfits from the catalog. Talla checks prices and constraints. Product sizes and availability can change.</p>
    <h3>Photos and virtual try-on</h3>
    <p>Starting a call never creates a try-on photo. Capture takes one still from your call. Selecting an upload or reusing a photo also requests an edit. Each action sends the photo and selected garment images to Google Gemini for a paid preview. Only use your own adult photograph. Results may differ from actual fit.</p>
    <h3>Storage and deletion</h3>
    <p>Reference photos and unsaved previews stay in private server memory for comparison and reuse until session expiry or the photo timer (default 15 minutes), whichever comes first. The session starts with a 15-minute expiry that extends during active calls. Use Delete photo &amp; previews, replace the reference or sign out to remove session images. A new outfit discards previous previews. Ending a call alone leaves the photo available until the earlier deadline.</p>
    <p>Refresh to clear local captions. Confirmed preferences and sizes are saved to your private profile and can inform Gemini styling calls. Temporary requests do not change your profile. Edit or clear Style Memory before signing out. Signing out removes this browser's acceptance and ends your session. Your saved preferences remain available next time. Technical usage and cost records exclude photos and transcripts.</p>
    <p>Firebase handles sign-in and stores your account identifier and email if supplied. Google Cloud hosts the API and Firestore stores preferences, saved outfit names, explicitly saved preview images, your bag, quotes and sandbox receipts. We send selected variants, quantities and order references to Shopify for pricing and sandbox checkout. Only your on-screen confirmation can submit an unpaid development order.</p>
    <p>Use My Style &amp; Profile to edit or clear memory, delete individual saves or delete your profile or account. Account deletion removes these application records and your Firebase account. Resolve pending orders first. Shopify records and device downloads remain separate. Usage counters with hashed identifiers remain for cost control. Returning guest access expires after inactivity (default 30 days). We process expired accounts in batches as people sign in. Guest activity is recorded about hourly. Cleanup depends on traffic and may be delayed by pending orders. Signing out of a guest account loses access. Interrupted account deletion can resume automatically or be retried.</p>
    <p>Deleting local data cannot recall requests already sent to Google. Google may retain prompts, media and responses for abuse monitoring or project logging. Google may keep Live session context for reconnection for up to one hour after disconnect. Separate safeguards may retain content for 55 days. Billing, project logging and dataset sharing settings affect further use. See the <a href="https://ai.google.dev/gemini-api/terms" target="_blank" rel="noreferrer">Gemini API terms</a>.</p>
  </details>;
}

export const BagSlot=createContext<HTMLDivElement|null>(null);

export function Gate({children}: {children: React.ReactNode}) {
  const [guest,setGuest]=useState(allowGuests);
  const pendingConsent=useRef<{guest:boolean;email:string}|null>(null);
  const [uid, setUid] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const path = usePathname();
  const [bagSlot,setBagSlot]=useState<HTMLDivElement|null>(null);
  const header=useRef<HTMLElement>(null);
  useEffect(()=>{
    const node=header.current;
    if(!node)return;
    const observer=new ResizeObserver(()=>{
      node.parentElement?.style.setProperty("--header-size",node.offsetHeight+"px");
    });
    observer.observe(node);
    return ()=>observer.disconnect();
  },[]);
  const [checked,check]=useState(false);
  const [ready,loaded]=useState(false);
  const router=useRouter();
  const denied="We couldn't sign you in. Check your details or contact the event organizer.";
  useEffect(()=>{
    let sequence=0;
    try{
      const auth=studioAuth();
      const unsubscribe=onAuthStateChanged(auth,async user=>{
        const current=++sequence;
        window.dispatchEvent(new Event("studio:leave"));
        setUid("");check(false);
        if(!user){loaded(true);setBusy(false);return;}
        loaded(false);
        try{
          const me=await request("/me");
          if(current!==sequence || auth.currentUser!==user)return;
          if(me.profile.uid!==user.uid)throw Error();
          const pending=pendingConsent.current;
          if(pending && (pending.guest ? user.isAnonymous : user.email?.toLowerCase()===pending.email)){
            localStorage.setItem(receipt(user.uid),JSON.stringify({version,acceptedAt:new Date().toISOString()}));
          }
          pendingConsent.current=null;
          if(!accepted(user.uid)){
            if(user.isAnonymous && allowGuests){
              setGuest(true);
              setError("Review the updated privacy policy to continue with your guest profile.");
              return;
            }
            throw Error("Accept the privacy policy to sign in.");
          }
          setUid(user.uid);
          setError("");
        }catch(e){
          pendingConsent.current=null;
          if(current===sequence && auth.currentUser===user){
            if(user.isAnonymous && allowGuests){
              setGuest(true);
              setError("Guest session unavailable. Retry to keep your existing profile.");
              return;
            }
            await signOut(auth);
          }
          if(!auth.currentUser)setError(e instanceof TypeError?"Studio unavailable. Check your connection and try again.":denied);
        }finally{
          if(current===sequence){loaded(true);setBusy(false);}
        }
      });
      return ()=>{sequence++;unsubscribe();};
    }catch{setError("Sign-in is unavailable. Contact the event organizer.");loaded(true);}
  },[]);
  useLayoutEffect(()=>{
    if(!ready)return;
    if(!uid && path!=="/sign-in")router.replace("/sign-in");
    if(uid && path==="/sign-in")router.replace("/");
  },[uid,ready,path,router]);

  async function enter(event:React.FormEvent<HTMLFormElement>){
    event.preventDefault();
    setError("");
    if(!checked || busy)return;
    setBusy(true);
    const form=new FormData(event.currentTarget);
    event.currentTarget.reset();
    try{
      const email=String(form.get("email")).trim(), password=String(form.get("password"));
      pendingConsent.current={guest,email:email.toLowerCase()};
      const existing=studioAuth().currentUser;
      if(guest && existing?.isAnonymous){
        const me=await request("/me");
        if(me.profile.uid!==existing.uid || studioAuth().currentUser!==existing)throw Error();
        localStorage.setItem(receipt(existing.uid),JSON.stringify({version,acceptedAt:new Date().toISOString()}));
        pendingConsent.current=null;
        setUid(existing.uid);
        setBusy(false);
      }else if(guest)await signInAnonymously(studioAuth());
      else await signInWithEmailAndPassword(studioAuth(),email,password);
    }catch{
      pendingConsent.current=null;
      setError(denied);
      setBusy(false);
    }
  }
  async function leave(){
    window.dispatchEvent(new Event("studio:leave"));
    setBusy(true);setUid("");check(false);
    try{localStorage.removeItem(receipt(uid));}catch{}
    try{
      await Promise.race([request("/sessions","DELETE"),new Promise(resolve=>setTimeout(resolve,2500))]);
    }catch{}finally{
      try{await signOut(studioAuth());}
      catch{setError("Sign-out failed. Clear site data before leaving this device.");}
      setBusy(false);
    }
  }
  const opening=!ready || (!!uid && path==="/sign-in");
  const profile=path==="/profile";
  const entryLabel=guest?"Enter Studio as guest":"Sign in to Studio";
  const logo=<Image src="/brand/logo.png" alt={process.env.NEXT_PUBLIC_APP_NAME || "Talla"}
    width={156} height={52} unoptimized loading="eager"/>;
  return <div className="mx-auto max-w-[1480px] px-4 md:px-7 pb-12">
    <header ref={header} className="flex flex-wrap items-center justify-between gap-2 py-1">
      {!opening && !uid ?
        <button type="submit" form="studio-entry" className="brand-home logo-action"
          aria-label={entryLabel} disabled={busy}>{logo}</button> :
        <Link href="/" className="brand-home" aria-label="Go to Studio"
          onClick={()=>{if(path==="/")window.scrollTo(0,0);}}>{logo}</Link>}
      {opening ? <NavigationSkeleton profile={profile}/> : uid && <nav className="flex flex-wrap items-center gap-4">
        <Link aria-current={path === "/" ? "page" : undefined} href="/">Studio</Link>
        <Link aria-current={path === "/profile" ? "page" : undefined} href="/profile">My Style &amp; Profile</Link>
        <div ref={setBagSlot} id="studio-bag" className="relative empty:hidden"/>
        <button className="quiet" onClick={leave}>Sign out</button>
      </nav>}
    </header>
    {opening ? (
      profile ? <ProfileSkeleton/> : <StudioSkeleton/>
    ) : uid ? <BagSlot.Provider key={uid} value={bagSlot}>{children}</BagSlot.Provider> : <main className="welcome">
      <button type="submit" form="studio-entry" className="logo-action mx-auto mb-4"
        aria-label={entryLabel} disabled={busy}>
        <Image src="/brand/icon.png" alt="" width={76} height={76} unoptimized/>
      </button>
      <small>Your private fitting room</small>
      <h1>Personal Styling Studio</h1>
      <p>Speak with your stylist, explore the collection and try on a look.</p>
      <form id="studio-entry" className="sign-in" onSubmit={enter}>
        {!guest && <>
          <label>Email<input name="email" type="email" required autoComplete="username"/></label>
          <label>Password<input name="password" type="password" required autoComplete="current-password"/></label>
        </>}
        {guest && <small>No account needed. Signing out clears access to your guest profile.</small>}
        <div className="acceptance">
          <label><input required type="checkbox" aria-label="I accept the privacy policy" checked={checked} onChange={e=>check(e.target.checked)}/> I accept the</label>
          <Privacy/>
        </div>
        <button disabled={busy || !checked}>{busy ? "Please wait..." : guest ? "Continue as guest" : "Sign in"}</button>
        {allowGuests && <button type="button" className="quiet" disabled={busy}
          onClick={()=>{setGuest(!guest);setError("");}}>
          {guest?"Sign in with email":"Continue as guest"}
        </button>}
      </form>
      {error && <p role="alert">{error}</p>}
    </main>}
  </div>;
}

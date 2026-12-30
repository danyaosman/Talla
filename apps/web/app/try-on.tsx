"use client";

import {useEffect,useRef,useState} from "react";
import {createPortal} from "react-dom";
import {privateRequest,request} from "./api";
import type {Recommendation} from "./collection";

type Job={jobId:string;outfitId:string;version:number;rank:number;photoId:string;
  status:string;message?:string;resultAssetId?:string;provider:string;estimatedUsd?:number;events:string[]};
const stages:Record<string,string>={pending:"Request received",validating:"Checking outfit",
  preparing:"Gathering your pieces",generating:"Generating your outfit preview",
  finalizing:"Checking generated image",completed:"Loading generated image",cancelled:"Preview discarded"};
const running=(job?:Job)=>!!job && ["pending","validating","preparing","generating","finalizing"].includes(job.status);

function PreviewAura({cancel}:{cancel?:()=>void}){
  return <>
    <div className="tryon creating" role="status">
      <figure aria-busy="true" aria-label="Preparing outfit preview">
        <figcaption aria-hidden="true">Outfit preview</figcaption>
        <div className="look-frame aura" aria-hidden="true">
          <svg className="sparkle" viewBox="0 0 64 64" fill="currentColor" aria-hidden="true">
            <path d="M27 10Q29 33 48 35Q29 37 27 60Q25 37 6 35Q25 33 27 10Z"/>
            <path d="M47 3Q48 14 57 15Q48 16 47 27Q46 16 37 15Q46 14 47 3ZM51 38Q52 45 58 46Q52 47 51 54Q50 47 44 46Q50 45 51 38Z"/>
          </svg>
        </div>
      </figure>
      <div className="aura-copy">
        <h3>Creating your look</h3>
        <p>Your personalized preview is taking shape.</p>
      </div>
    </div>
    {cancel && <button type="button" className="quiet cancel-preview" onClick={cancel}>Cancel preview</button>}
  </>;
}

function SaveLook({url}:{url:string}){
  return <a href={url} download="Talla-look" title="Download preview to this device">Download</a>;
}

export function Photo({id,alt,ready,onReady,saved=false}:{saved?:boolean;id:string;alt:string;ready?:boolean;onReady?:(url:string)=>void}) {
  const viewer=useRef<HTMLDialogElement>(null);
  const trigger=useRef<HTMLButtonElement>(null);
  const [url,setUrl]=useState("");
  const [error,setError]=useState("");
  const [attempt,retry]=useState(0);
  useEffect(()=>{
    let active=true,object="";
    setUrl("");setError("");
    // Skip a discarded effect before it can dispatch a duplicate private image read.
    queueMicrotask(async()=>{
      if(!active)return;
      try{
        const blob=await (await privateRequest((saved?"/looks/":"/assets/")+id)).blob();
        if(active){object=URL.createObjectURL(blob);setUrl(object);}
      }catch(e){if(active)setError(e instanceof Error?e.message:"Could not load the image.");}
    });
    return ()=>{active=false;if(object)URL.revokeObjectURL(object);};
  },[id,attempt,saved]);
  if(error)return <div role="alert">Image unavailable. {error} <button onClick={()=>retry(n=>n+1)}>Reload image</button></div>;
  if(!url)return <span role="status" className={onReady?"sr-only":undefined}>Loading image...</span>;
  const image=<img src={url} alt={alt} onError={()=>setError("Could not decode the image.")}
    onLoad={({currentTarget})=>{
      if(!onReady)return;
      onReady(url);
      viewer.current?.style.setProperty("--look-ratio",String(currentTarget.naturalWidth/currentTarget.naturalHeight));
    }}/>;
  if(!onReady)return image;
  return <>
    <button ref={trigger} disabled={!ready} type="button" className="enlarge-look" aria-haspopup="dialog"
      aria-label="Enlarge outfit preview" title="Enlarge outfit preview"
      onClick={()=>viewer.current?.showModal()}>{image}</button>
    {createPortal(<dialog ref={viewer} className="look-viewer" aria-label="Enlarged outfit preview"
      onKeyDown={event=>{if(event.key==="Escape")event.stopPropagation();}}
      onClose={()=>trigger.current?.focus({preventScroll:true})}
      onClick={event=>{if(event.target===event.currentTarget)event.currentTarget.close();}}>
      <img src={url} alt={alt}/>
      <div className="preview-actions">
        <SaveLook url={url}/>
        <button type="button" title="Close preview" aria-label="Close preview" onClick={()=>viewer.current?.close()}>
          <svg aria-hidden="true" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
            <path d="M6 6l12 12M18 6 6 18"/>
          </svg>
        </button>
      </div>
    </dialog>,document.body)}
  </>;
}

export default function TryOn({result,rank,video,slot,close}:{result:Recommendation;rank:number;
  video:HTMLVideoElement|null;slot:HTMLDivElement|null;close:()=>void}) {
  const {sessionId,outfitId,version}=result;
  const binding={sessionId,outfitId,version,rank};
  const [photo,setPhoto]=useState("");
  const [job,setJob]=useState<Job>();
  const [busy,setBusy]=useState("Checking session");
  const [error,setError]=useState("");
  const [offline,setOffline]=useState(false);

  const [deadline,setDeadline]=useState<string>();
  useEffect(()=>{
    if(!deadline)return;
    const timer=window.setTimeout(()=>{
      setPhoto("");setJob(undefined);setDownload("");setCompare(false);reload(n=>n+1);
    },Math.max(0,Date.parse(deadline)-Date.now()+200));
    return ()=>clearTimeout(timer);
  },[deadline]);
  const [savedAsset,setSavedAsset]=useState("");
  const [download,setDownload]=useState("");
  const [loaded,show]=useState("");
  const [compare,setCompare]=useState(false);
  const [refresh,reload]=useState(0);
  const lock=useRef(false),active=useRef(true);
  const picker=useRef<HTMLInputElement>(null);

  const done=job?.status==="completed"?job.resultAssetId:undefined;
  const waiting=!!busy || running(job);
  useEffect(()=>{
    const panel=slot?.closest("section");
    if(done && panel)panel.scrollTop=0;
  },[done,slot]);
  useEffect(()=>{
    active.current=true;
    let stale=false,timer:number;
    const panel=slot?.closest("section");
    if(panel)panel.scrollTop=0;
    if(window.innerWidth<768)panel?.scrollIntoView({block:"start"});
    request("/sessions/"+sessionId).then(({snapshot:s,expiresAt})=>{
      if(stale)return;
      if(s.version!==version || s.rank!==rank || s.currentLook?.outfitId!==outfitId)
        throw Error("Outfit changed. Choose a current look.");
      if(s.previewProvider!=="gemini")throw Error("Try-on is unavailable right now. Try again later.");
      setDeadline(s.mediaExpiresAt);
      setPhoto(s.photoId||"");
      setJob(s.previews.filter((j:Job)=>j.photoId===s.photoId && j.outfitId===outfitId &&
        j.version===version && j.rank===rank).at(-1));
      setOffline(false);setError("");
      timer=window.setTimeout(()=>reload(n=>n+1),Math.max(1000,Date.parse(expiresAt)-Date.now()+100));
    }).catch(e=>{if(!stale){setError(e.message);setOffline(true);setJob(undefined);setPhoto("");}})
      .finally(()=>{if(!stale)setBusy("");});
    return ()=>{stale=true;active.current=false;clearTimeout(timer);};
  },[sessionId,outfitId,version,rank,refresh,slot]);

  useEffect(()=>{
    if(!job || !running(job) || offline)return;
    let stale=false;
    const timer=setTimeout(()=>request("/tryons/"+job.jobId).then(next=>{
      if(stale)return;
      if(next.jobId!==job.jobId || next.provider!=="gemini" || next.version!==version ||
        next.outfitId!==outfitId || next.photoId!==photo || next.rank!==rank ||
        (next.status==="completed" && !next.resultAssetId))throw Error("We couldn't verify this preview. Check its status before trying again.");
      setJob(next);
    }).catch(e=>{if(!stale){setOffline(true);setError("Status unavailable. "+e.message);}}),650);
    return ()=>{stale=true;clearTimeout(timer);};
  },[job,offline,outfitId,version,rank,photo]);

  async function grant(scope:string,id?:string){
    return (await request("/consents","POST",{scope,provider:"gemini",policyVersion:"photo-1",
      ...(id?{...binding,assetIds:[id]}:{sessionId})})).consentId;
  }
  function frame(){
    if(!video || video.hidden || video.readyState<2 || !(video.srcObject instanceof MediaStream) ||
      !video.srcObject.getVideoTracks().some(t=>t.enabled && t.readyState==="live"))
      throw Error("Start or resume your call camera, or upload a photograph.");
    const c=document.createElement("canvas");
    c.width=video.videoWidth;c.height=video.videoHeight;
    const context=c.getContext("2d");
    if(!context)throw Error("Camera capture unavailable.");
    context.drawImage(video,0,0);
    return new Promise<Blob>((resolve,reject)=>c.toBlob(b=>b?resolve(b):reject(Error("Capture failed.")),"image/jpeg",.95));
  }
  async function submit(source:"capture"|"photoUpload"|"reuse",file?:File){
    if(lock.current || waiting || offline)return;
    lock.current=true;setError("");setCompare(false);
    let id=photo;
    try{
      if(source!=="reuse"){
        setBusy("Preparing your photo");
        const blob=source==="capture"?await frame():file;
        if(!blob || !["image/jpeg","image/png","image/webp"].includes(blob.type) ||
           !blob.size || blob.size>8*1024*1024)throw Error("Choose a JPEG, PNG or WebP up to 8 MiB.");
        const upload=await grant(source);
        if(!active.current)return;
        const data=new FormData();
        data.set("file",blob,"reference");data.set("purpose","reference");data.set("uploadConsentId",upload);
        const uploaded=await (await privateRequest("/assets","POST",data,upload)).json();
        id=uploaded.assetId;
        setDeadline(uploaded.expiresAt);
        setPhoto(id);setJob(undefined);show("");
      }
      if(!active.current || !id)return;
      setBusy("Checking photo permission");
      const consentId=await grant("preview",id);
      if(!active.current)return;
      setBusy("Gathering your pieces");
      const next=await request("/tryons","POST",{...binding,photoId:id,consentId,
        regenerateOf:source==="reuse"?job?.jobId??null:null});
      setJob(next);
    }catch(e){
      if(e instanceof TypeError)setOffline(true);
      setError(e instanceof Error?e.message:"Unable to submit reference.");
    }finally{lock.current=false;setBusy("");}
  }
  async function discard(path:string){
    if(lock.current)return;
    lock.current=true;setBusy("Discarding");
    try{await request(path,"DELETE");reload(n=>n+1);}
    catch(e){setError(e instanceof Error?e.message:"Could not discard.");setBusy("");}
    finally{lock.current=false;}
  }
  const creating=!offline && (running(job) || busy==="Gathering your pieces");
  const failure=error || (["unknown","failed"].includes(job?.status||"")?job?.message||"No generated image returned.":"");
  const status=busy || (done && loaded===done?"Preview ready":job?stages[job.status]:"Choose a full-length photo");
  return <>
    {creating && <PreviewAura cancel={job && running(job) && !busy ?
      ()=>void discard("/tryons/"+job.jobId) : undefined}/>}
    {creating && error && <div role="alert">{error}</div>}
    {!creating && slot && createPortal(<details className="reference" open={!done||waiting||!!failure}>
      <summary>{done?"Change or delete photo":"Photo options"}</summary>
      <h3 className="font-serif text-xl">Your photo</h3>
      {failure?<div role="alert">{offline?(job?"Check preview status":"Connection interrupted"):"Preview unavailable"} &middot; {failure}</div>:
        <div role="status" aria-busy={waiting}>{status}</div>}
      {offline?<button onClick={()=>reload(n=>n+1)}>{job?"Check preview status":"Reconnect"}</button>:waiting?null:
        <>
          <div className="mb-2">Capture, select or reuse a full-body photo to store it for this session and send it to Google Gemini for one paid try-on.</div>
          <div className="grid grid-cols-2 gap-2">
            <button onClick={()=>submit("capture")}>
              <svg viewBox="0 0 24 24"><path d="M3 7h4l2-3h6l2 3h4v13H3Z"/><circle cx="12" cy="13" r="4"/></svg>Capture from call</button>
            <button onClick={()=>picker.current?.click()}>
              <svg viewBox="0 0 24 24"><path d="M13 4H3v17h18V11M3 18l6-6 4 4 3-3 5 5M19 2v8m-4-4h8"/><circle cx="8" cy="8" r="1"/></svg>Upload image</button>
            <input hidden ref={picker} type="file" accept="image/jpeg,image/png,image/webp" onChange={e=>{
              const file=e.target.files?.[0];e.target.value="";if(file)void submit("photoUpload",file);
            }}/>
          </div>
          {photo && <div className="flex flex-wrap gap-2 mt-2">
            <button onClick={()=>submit("reuse")}>Reuse photo &amp; generate</button>
            <button className="quiet" onClick={()=>{void discard("/assets/"+photo);}}>Delete photo &amp; previews</button>
          </div>}
          <button className="mt-2 quiet" onClick={close}>Close</button>
        </>}
    </details>,slot)}
    {!creating && done && job && <div className="tryon">

      <div className={compare?"grid grid-cols-2 gap-2":""}>
        {compare && <figure><figcaption>Before</figcaption><Photo key={photo} id={photo} alt="Original"/></figure>}
        <figure><figcaption>Generated preview</figcaption>
          <div className={loaded===done?"look-frame ready":"look-frame aura"}>
            <Photo key={done} id={done} ready={loaded===done} alt="Outfit preview" onReady={url=>{show(done);setDownload(url);}}/>
          </div>
        </figure>
      </div>
      <div className="preview-info">
      <div className="caption">AI preview &middot; Actual fit may vary.</div>
      {job.estimatedUsd!==undefined && <div className="caption">Estimated US${job.estimatedUsd.toFixed(4)}</div>}
      <div className="preview-actions">
      {download && loaded===done && done && <>
        <SaveLook url={download}/>
        <button className="quiet" disabled={waiting||savedAsset===done} onClick={async()=>{
          try{
            await request("/looks","POST",{sessionId,outfitId,version,rank,asset:done});
            setSavedAsset(done);
          }catch(e){setError(e instanceof Error?e.message:"Could not verify save.");}
        }}>{savedAsset===done?"Saved in My Looks":"Save try-on"}</button>
      </>}
      <button className="quiet" onClick={()=>setCompare(!compare)}>{compare?"Show preview":"Compare"}</button>
      <button className="quiet" disabled={waiting} onClick={()=>discard("/tryons/"+job.jobId)}>Discard preview</button></div>
      </div>
    </div>}
  </>;
}

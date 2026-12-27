"use client";

import {useEffect,useRef,useState} from "react";
import {createPortal} from "react-dom";
import {privateRequest,request} from "./api";
import type {Recommendation} from "./collection";

type Job={jobId:string;outfitId:string;version:number;rank:number;photoId:string;
  status:string;message?:string;resultAssetId?:string;provider:string;estimatedUsd?:number;events:string[]};
const stages:Record<string,string>={pending:"Request received",validating:"Checking outfit",
  preparing:"Retrieving selected garments",generating:"Generating your outfit preview",
  finalizing:"Checking generated image",completed:"Loading generated image",cancelled:"Preview discarded"};
const running=(job?:Job)=>!!job && ["pending","validating","preparing","generating","finalizing"].includes(job.status);

function Photo({id,alt,onReady}:{id:string;alt:string;onReady?:()=>void}) {
  const [url,setUrl]=useState("");
  const [error,setError]=useState("");
  const [attempt,retry]=useState(0);
  useEffect(()=>{
    let active=true,object="";
    setUrl("");setError("");
    privateRequest("/assets/"+id).then(r=>r.blob()).then(blob=>{
      if(active){object=URL.createObjectURL(blob);setUrl(object);}
    }).catch(e=>{if(active)setError(e.message);});
    return ()=>{active=false;if(object)URL.revokeObjectURL(object);};
  },[id,attempt]);
  return error?<div role="alert">Image unavailable. {error} <button onClick={()=>retry(n=>n+1)}>Reload image</button></div>:url?<img src={url} alt={alt} onLoad={onReady} onError={()=>setError("Could not decode the image.")}/>:<span>Loading image...</span>;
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
  const [consent,agree]=useState(false);
  const [loaded,show]=useState("");
  const [compare,setCompare]=useState(false);
  const [refresh,reload]=useState(0);
  const lock=useRef(false),active=useRef(true);
  const picker=useRef<HTMLInputElement>(null);
  const look=result.outfits.find(o=>o.rank===rank)!;
  const done=job?.status==="completed"?job.resultAssetId:undefined;
  const waiting=!!busy || running(job);
  useEffect(()=>{
    active.current=true;
    let stale=false,timer:number;
    slot?.scrollIntoView({block:"nearest"});
    request("/sessions/"+sessionId).then(({snapshot:s,expiresAt})=>{
      if(stale)return;
      if(s.version!==version || s.rank!==rank || s.currentLook?.outfitId!==outfitId)
        throw Error("Outfit changed. Choose a current look.");
      if(s.previewProvider!=="gemini")throw Error("Gemini preview unavailable.");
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
        (next.status==="completed" && !next.resultAssetId))throw Error("Invalid preview response.");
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
    if(!consent || lock.current || waiting || offline)return;
    lock.current=true;setError("");setCompare(false);
    let id=photo;
    try{
      if(source!=="reuse"){
        setBusy("Preparing reference image");
        const blob=source==="capture"?await frame():file;
        if(!blob || !["image/jpeg","image/png","image/webp"].includes(blob.type) ||
           !blob.size || blob.size>8*1024*1024)throw Error("Choose a JPEG, PNG or WebP up to 8 MiB.");
        const upload=await grant(source);
        if(!active.current)return;
        const data=new FormData();
        data.set("file",blob,"reference");data.set("purpose","reference");data.set("uploadConsentId",upload);
        id=(await (await privateRequest("/assets","POST",data,upload)).json()).assetId;
        setPhoto(id);setJob(undefined);show("");
      }
      if(!active.current || !id)return;
      setBusy("Authorizing preview");
      const consentId=await grant("preview",id);
      if(!active.current)return;
      setBusy("Retrieving selected garments");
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
  const failure=error || (["unknown","failed"].includes(job?.status||"")?job?.message||"No generated image returned.":"");
  const status=busy || (done && loaded===done?"Preview ready":job?stages[job.status]:"Waiting for reference image");
  return <>
    {slot && createPortal(<div className="reference">
      <h3 className="font-serif text-xl">Virtual try-on reference</h3>
      {failure?<div role="alert">{offline?"Check preview status":"Generation failed"} &middot; {failure}</div>:
        <div role="status" aria-busy={waiting}>{waiting && <progress className="mr-2 w-16"/>}{status}</div>}
      {offline?<button onClick={()=>reload(n=>n+1)}>Check existing request</button>:waiting?
        running(job) && job && !busy && <button className="quiet" onClick={()=>discard("/tryons/"+job.jobId)}>Cancel preview</button>:
        <>
          <div>Use a clear full-body photo. Each selection starts one paid preview.</div>
          <label className="my-2 flex items-start gap-2"><input className="mt-1" type="checkbox" checked={consent}
            onChange={e=>agree(e.target.checked)}/>I agree to keep my photo in this session and send it with this outfit to Google Gemini each time I choose an image or reuse it.</label>
          <div className="grid grid-cols-2 gap-2">
            <button disabled={!consent} onClick={()=>submit("capture")}>
              <svg viewBox="0 0 24 24"><path d="M3 7h4l2-3h6l2 3h4v13H3Z"/><circle cx="12" cy="13" r="4"/></svg>Capture from call</button>
            <button disabled={!consent} onClick={()=>picker.current?.click()}>
              <svg viewBox="0 0 24 24"><path d="M13 4H3v17h18V11M3 18l6-6 4 4 3-3 5 5M19 2v8m-4-4h8"/><circle cx="8" cy="8" r="1"/></svg>Upload image</button>
            <input hidden ref={picker} type="file" accept="image/jpeg,image/png,image/webp" onChange={e=>{
              const file=e.target.files?.[0];e.target.value="";if(file)void submit("photoUpload",file);
            }}/>
          </div>
          {photo && <div className="flex flex-wrap gap-2 mt-2">
            <button disabled={!consent} onClick={()=>submit("reuse")}>Reuse photo &amp; generate</button>
            <button className="quiet" onClick={()=>{agree(false);void discard("/assets/"+photo);}}>Delete photo &amp; previews</button>
          </div>}
          <button className="mt-2 quiet" onClick={close}>Close</button>
        </>}
    </div>,slot)}
    {done && job && <div className="tryon">
      <h3 className="font-serif text-xl">Your look &middot; AED {(look.total_minor/100).toFixed(2)}</h3>
      <div className={compare?"grid grid-cols-2 gap-2":""}>
        {compare && <figure><figcaption>Before</figcaption><Photo key={photo} id={photo} alt="Original"/></figure>}
        <figure><figcaption>Generated preview</figcaption><Photo key={done} id={done} alt="Outfit preview" onReady={()=>show(done)}/></figure>
      </div>
      <div>AI visualization. Fit and garment appearance may vary.</div>
      {job.estimatedUsd!==undefined && <div>Estimated US${job.estimatedUsd.toFixed(4)}</div>}
      <button onClick={()=>setCompare(!compare)}>{compare?"Show preview":"Compare"}</button>
      <button className="quiet" disabled={waiting} onClick={()=>discard("/tryons/"+job.jobId)}>Discard preview</button>
    </div>}
  </>;
}

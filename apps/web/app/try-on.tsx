"use client";

import {useEffect,useRef,useState} from "react";
import {privateRequest,request} from "./api";
import type {Recommendation} from "./collection";

type Job={jobId:string;outfitId:string;version:number;rank:number;photoId:string;
  status:string;message?:string;resultAssetId?:string;provider:string;estimatedUsd?:number;events:string[]};
const stages:Record<string,string>={pending:"Request received",validating:"Checking outfit",
  preparing:"Preparing references",generating:"Processing preview",finalizing:"Checking output",
  completed:"Preview ready",failed:"Preview unavailable",cancelled:"Discarded",unknown:"Outcome unknown"};
const running=(job?:Job)=>!!job && ["pending","validating","preparing","generating","finalizing"].includes(job.status);

function Photo({id,alt}:{id:string;alt:string}) {
  const [url,setUrl]=useState("");
  const [error,setError]=useState(false);
  useEffect(()=>{
    let active=true,object="";
    privateRequest("/assets/"+id).then(r=>r.blob()).then(blob=>{
      if(active){object=URL.createObjectURL(blob);setUrl(object);}
    }).catch(()=>{if(active)setError(true);});
    return ()=>{active=false;if(object)URL.revokeObjectURL(object);};
  },[id]);
  return error?<span>Photo unavailable</span>:url?<img src={url} alt={alt}/>:<span>Loading image...</span>;
}

export default function TryOn({result,rank,video,close}:{result:Recommendation;rank:number;
  video:HTMLVideoElement|null;close:()=>void}) {
  const [expired,setExpired]=useState(false);
  const [provider,setProvider]=useState("");
  const [photo,setPhoto]=useState("");
  const [draft,setDraft]=useState<Blob>();
  const [local,setLocal]=useState("");
  const [source,setSource]=useState("photoUpload");
  const [store,setStore]=useState(false);
  const [consent,setConsent]=useState(false);
  const [camera,setCamera]=useState(false);
  const [job,setJob]=useState<Job>();
  const [used,setUsed]=useState(0);
  const [error,setError]=useState("");
  const [busy,setBusy]=useState(false);
  const [offline,setOffline]=useState(false);
  const [compare,setCompare]=useState(false);
  const [refresh,reload]=useState(0);
  const feed=useRef<HTMLVideoElement>(null);
  const box=useRef<HTMLDivElement>(null);
  const {sessionId,outfitId,version}=result;
  const binding={sessionId,outfitId,version,rank};

  const look=result.outfits.find(o=>o.rank===rank)!;

  useEffect(()=>{
    let active=true;
    let expiry:number|undefined;
    box.current?.scrollIntoView({block:"nearest"});
    request("/sessions/"+sessionId).then(({snapshot:s,expiresAt})=>{
      if(!active)return;
      if(s.version!==version || s.rank!==rank) throw Error("Outfit changed. Select a fresh look.");
      expiry=window.setTimeout(async()=>{
        try{
          const updated=await request("/sessions/"+sessionId);
          if(!active)return;
          if(Date.parse(updated.expiresAt)>Date.now()){reload(n=>n+1);return;}
        }catch{if(!active)return;}
        setExpired(true);setPhoto("");setCamera(false);setDraft(undefined);setJob(undefined);
      },Math.max(0,Date.parse(expiresAt)-Date.now()));
      if(s.previewProvider!=="gemini")throw Error("Gemini image generation unavailable.");
      setProvider(s.previewProvider);
      setPhoto(s.photoId||"");
      setUsed(s.previews.length);
      setJob(s.previews.filter((j:Job)=>j.photoId===s.photoId && j.outfitId===outfitId && j.version===version && j.rank===rank).at(-1));
    }).catch(e=>{if(active)setError(e.message);});
    return ()=>{active=false;window.clearTimeout(expiry);};
  },[sessionId,outfitId,version,rank,refresh]);

  useEffect(()=>{
    if(!draft)return;
    const url=URL.createObjectURL(draft);
    setLocal(url);
    return ()=>URL.revokeObjectURL(url);
  },[draft]);
  useEffect(()=>{
    if(!camera)return;
    let active=true,owned:MediaStream|undefined;
    const el=feed.current;
    async function open(){
      const shared=video?.srcObject instanceof MediaStream ? video.srcObject:null;
      if(shared && (video?.hidden || !shared.getVideoTracks().some(t=>t.enabled && t.readyState==="live"))){
        if(active){setCamera(false);setError("Resume your call camera first or upload a full-body photograph.");}
        return;
      }
      const stream=shared || await navigator.mediaDevices.getUserMedia({video:{width:{ideal:1600}},audio:false});
      if(!shared)owned=stream;
      if(!active){owned?.getTracks().forEach(t=>t.stop());return;}
      if(el)el.srcObject=stream;
    }
    open().catch(()=>{if(active){setCamera(false);setError("Camera unavailable. Check permission or upload a photo.");}});
    return ()=>{active=false;owned?.getTracks().forEach(t=>t.stop());if(el)el.srcObject=null;};
  },[camera,video]);

  useEffect(()=>{
    if(!job || !running(job) || offline)return;
    let active=true;
    const timer=setTimeout(()=>request("/tryons/"+job.jobId).then(data=>{
      if(active)setJob(data);
    }).catch(()=>{if(active)setOffline(true);}),500);
    return ()=>{clearTimeout(timer);active=false;};
  },[job,offline]);

  function choose(blob:Blob,kind:string){
    setError("");setStore(false);setConsent(false);setCamera(false);
    if(blob.size>8*1024*1024){setError("Choose a photo up to 8 MiB.");return;}
    setSource(kind);setDraft(blob);
  }
  function capture(){
    const v=feed.current;
    if(!v?.videoWidth || !(v.srcObject instanceof MediaStream) || !v.srcObject.getVideoTracks().some(t=>t.enabled && t.readyState==="live")){setError("Wait for the camera preview.");return;}
    const c=document.createElement("canvas");
    c.width=v.videoWidth;c.height=v.videoHeight;
    c.getContext("2d")?.drawImage(v,0,0);
    c.toBlob(blob=>{if(blob)choose(blob,"capture");},"image/jpeg",0.95);
  }
  async function act(fn:()=>Promise<void>){
    if(busy)return;
    setBusy(true);setError("");
    try{await fn();}catch(e){setError(e instanceof Error?e.message:"Check your session.");}
    finally{setBusy(false);}
  }
  async function authorize(scope:string){
    return (await request("/consents","POST",{scope,provider,policyVersion:"photo-1",
      ...(scope==="preview"?{...binding,assetIds:[photo]}:{sessionId})})).consentId;
  }
  async function save(){
    if(!draft || !store)return;
    const id=await authorize(source);
    const data=new FormData();
    data.set("file",draft,"reference");data.set("purpose","reference");data.set("uploadConsentId",id);
    const saved=await (await privateRequest("/assets","POST",data,id)).json();
    setPhoto(saved.assetId);setDraft(undefined);setJob(undefined);setStore(false);setConsent(false);
  }
  async function generate(){
    if(!consent || !photo)return;
    const consentId=await authorize("preview");
    setConsent(false);
    try{
      const next=await request("/tryons","POST",{...binding,photoId:photo,consentId,
        regenerateOf:job?.jobId??null});
      setJob(next);setUsed(n=>n+1);setCompare(false);
    }catch(e){
      if(e instanceof TypeError)setOffline(true);
      throw e;
    }
  }
  const done=job?.status==="completed" && job.resultAssetId;
  if(expired)return <p role="status">Session expired. Request a new look.</p>;
  return <div ref={box} className="tryon">
    <h3 className="font-serif text-2xl">Try it on</h3>
    {provider && <p>Nano Banana &middot; {used} session requests{job?.estimatedUsd!==undefined && <> &middot; Last estimate US${job.estimatedUsd.toFixed(4)}</>}</p>}
    {!done && <p>Stand naturally in good light against a plain background. Show your face and full body without obstructions. JPEG, PNG or WebP up to 8 MiB.</p>}
    {error && <p role="alert">{error}</p>}
    {offline && <button onClick={()=>{setOffline(false);reload(n=>n+1);}}>Check existing request</button>}
    {job && <div role="status">{job.events.map(step=>stages[step]).join(" / ")}
      {job.message && <p>{job.message}</p>}</div>}
    {running(job) && job && <button onClick={()=>act(async()=>{
      await request("/tryons/"+job.jobId,"DELETE");reload(n=>n+1);
    })}>Cancel and discard</button>}
    {done && job && <div>
      <h4>Look {rank} &middot; AED {(look.total_minor/100).toFixed(2)}</h4>
      <div className={compare?"grid grid-cols-2 gap-2":""}>
        {compare && <figure><figcaption>Before</figcaption><Photo key={photo} id={photo} alt="Before"/></figure>}
        <figure><figcaption>After</figcaption>
          <Photo key={done} id={done} alt="Outfit preview"/></figure>
      </div>
      <button className="quiet" onClick={()=>setCompare(!compare)}>{compare?"Show result":"Compare before and after"}</button>
      <p>AI-generated styling preview. Actual fit and garment appearance may vary.</p>
      {look.items.map(i=><a className="block underline" key={i.product_id} href={i.url} target="_blank" rel="noreferrer">View {i.name} at {i.retailer}</a>)}
    </div>}
    {photo && !draft && !done && <Photo key={photo} id={photo} alt="Confirmed reference"/>}
    {camera && <div>
      <video ref={feed} autoPlay muted playsInline/>
      <p>Capture one still for local review. Nothing uploads until you confirm. If only your upper body is visible, step back or upload a full-body photo.</p>
      <button onClick={capture}>Capture photograph</button>
      <button className="quiet" onClick={()=>setCamera(false)}>Close camera</button>
    </div>}
    {draft && !camera && <div>
      {local && <img src={local} alt="Unconfirmed reference"/>}
      <label><input type="checkbox" checked={store} onChange={e=>setStore(e.target.checked)}/> I authorize processing and private storage of this photo for this session only.</label>
      <button disabled={!provider || !store || busy} onClick={()=>act(save)}>Confirm reference</button>
      <button className="quiet" onClick={()=>setDraft(undefined)}>Discard</button>
    </div>}
    {!camera && !running(job) && <div>
      <label>{photo?"Replace photograph":"Upload photograph"}
        <input className="block max-w-full" type="file" disabled={busy} accept="image/jpeg,image/png,image/webp"
          onChange={e=>{const f=e.target.files?.[0];if(f)choose(f,"photoUpload");e.target.value="";}}/>
      </label>
      <button className="quiet" disabled={busy} onClick={()=>setCamera(true)}>{draft?"Retake":"Use camera"}</button>
    </div>}
    {job && done && <button className="quiet" onClick={()=>act(async()=>{
      await request("/tryons/"+job.jobId,"DELETE");reload(n=>n+1);
    })}>Discard preview</button>}
    {photo && <button className="quiet" disabled={busy} onClick={()=>act(async()=>{
      await request("/assets/"+photo,"DELETE");
      setPhoto("");setDraft(undefined);setJob(undefined);setConsent(false);setCompare(false);setOffline(false);
    })}>Delete reference and previews</button>}
    {photo && !draft && !camera && !running(job) && provider && !offline && (<div>
        <label><input type="checkbox" checked={consent} onChange={e=>setConsent(e.target.checked)}/>
           Send my confirmed full-body photo and selected garment images to Google Gemini for one paid preview.</label>
        <button disabled={!consent || busy} onClick={()=>act(generate)}>{job?"Generate again":"Generate preview"}</button>
      </div>)}
    <button className="quiet" onClick={close}>Return to styling</button>
  </div>;
}

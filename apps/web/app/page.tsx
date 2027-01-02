"use client";

import { useEffect, useRef, useState } from "react";
import { OutfitPanel, Styling, type Recommendation } from "./collection";
import {useShopping} from "./shopping";
import StudioOnboarding from "./onboarding";
import MemoryReview from "./memory-review";
import type {Proposal} from "./preferences";
import { useDevices } from "./devices";
import { accessToken, api, request } from "./api";

const mockPreview=process.env.NEXT_PUBLIC_PREVIEW==="1" && api==="http://127.0.0.1:8015/v1";

type Media = {mic:boolean; camera:boolean};

function Control({kind,on=false,disabled,label,click,loading=false}:{
  kind:"mic"|"phone"|"camera";on?:boolean;disabled:boolean;label:string;click:()=>void;loading?:boolean
}){
  return <button type="button" className={"control "+kind} disabled={disabled}
    data-live={kind==="phone" && on ? "true" : undefined}
    aria-label={label} title={label} aria-pressed={kind==="phone"?undefined:on} onClick={click}>
    {loading?<span className="spinner"/>:<svg viewBox="0 0 24 24" aria-hidden="true">
      {kind==="mic"?<path d="M9 5a3 3 0 0 1 6 0v6a3 3 0 0 1-6 0ZM5 10v1a7 7 0 0 0 14 0v-1M12 18v4m-4 0h8"/>:
       kind==="camera"?<path d="M4 6h10q2 0 2 2v8q0 2-2 2H4q-2 0-2-2V8q0-2 2-2ZM16 10l6-4v12l-6-4"/>:
       on?<path d="M2 11Q12 3 22 11v5l-5 1-2-5a14 14 0 0 0-6 0l-2 5-5-1Z"/>:
       <path d="M3 3h5l2 5-3 2q2 5 7 7l2-3 5 2v5C11 22 2 13 3 3Z"/>}
      {!on && kind!=="phone" && <path d="M2 2l20 20" strokeWidth="2.5"/>}
    </svg>}
  </button>;
}

export default function Studio() {
  const devices=useDevices();
  const canvas = useRef<HTMLCanvasElement>(null);
  const [status,setStatus] = useState("Ready");
  const starting=useRef(false);
  const [available,setAvailable]=useState<Media>({mic:false,camera:false});
  const [media,setMedia] = useState<Media>({mic:false,camera:false});
  const [captions,setCaptions] = useState<string[]>([]);

  const [interrupted,setInterrupted] = useState(false);
  const [proposal,setProposal]=useState<Proposal|null>(null);
  const [progress,setProgress]=useState("");


  const [selection,select]=useState<{result:Recommendation|null;revision:number}>({result:null,revision:0});
  const [locks,setLocks]=useState<string[]>([]);
  const [intent,setIntent]=useState<{action:string}|null>(null);
  const pendingPreview=useRef(false);
  function prepare(text:string){
    const swap=/change|swap|replace/i.test(text);
    const preview=/try.{0,40}on|look on me|see myself|preview/i.test(text);
    if(!preview && !swap)return false;
    if(!selection.result?.outfits.length){
      pendingPreview.current=true;
      return false;
    }
    const role=swap && text.match(/(?:change|swap|replace) (?:the |my )?(top|shirt|blazer|shoes|trousers|skirt)/i)?.[1]?.toLowerCase();
    if(!role && !preview)return false;
    const action=role==="blazer"?"outerwear":role==="shirt"?"top":role||"preview";
    setIntent({action});
    document.querySelector(".outfit-panel")?.scrollIntoView({block:"nearest"});
    return true;
  }
  function setSpoken(result:Recommendation|null) {
    setIntent(result && pendingPreview.current?{action:"preview"}:null);
    if(result)pendingPreview.current=false;
    setLocks(previous=>previous.filter(id=>result?.outfits[(result.rank||1)-1]?.items.some(i=>i.product_id===id)));
    select(previous=>({result,revision:previous.revision+1}));
  }
  const shopping=useShopping(selection.result,setSpoken);
  const transcript=useRef<HTMLDivElement>(null);
  useEffect(()=>{
    const el=transcript.current;
    if(el) el.scrollTop=el.scrollHeight;
  },[captions]);
  const stop = useRef<() => void>(()=>{});
  const controls = useRef<(value:Media) => void>(()=>{});

  useEffect(()=>{
    const leave = () => stop.current();
    window.addEventListener("studio:leave",leave);
    window.addEventListener("pagehide",leave);
    return () => {
      window.removeEventListener("studio:leave",leave);
      window.removeEventListener("pagehide",leave);
      leave();
    };
  },[]);

  async function start() {
    if(starting.current)return;
    starting.current=true;
    setStatus("Connecting");
    setCaptions([]);

    setInterrupted(false);
    let ended=false, sid="", liveGrant="", audio:AudioContext | undefined;
    let ws:WebSocket | undefined, source:AudioBufferSourceNode | undefined;
    let flags:Media={mic:false,camera:false};
    let play=false, next=0;
    const sources=new Set<AudioBufferSourceNode>();
    function interrupt() {
      play=false;
      next=0;
      for(const item of sources) item.stop();
      sources.clear();
    }
    const timers:number[]=[];
    let stopRecording=()=>{};
    function send(type:string,payload:object={}) {
      if(ws?.readyState===WebSocket.OPEN) ws.send(JSON.stringify({type,payload,turnId:null}));
    }
    function finish(message="Ended") {
      if(ended) return;
      setProposal(null);
      ended=true;
      timers.forEach(id=>window.clearInterval(id));
      send("session.end");
      ws?.close();
      interrupt();
      stopRecording();
      devices.release();
      void audio?.close();
      if(liveGrant) void request("/consents/"+liveGrant,"DELETE").catch(()=>{});

      setProgress("");
      starting.current=false;
      setAvailable({mic:false,camera:false});
      setStatus(message);
      setMedia({mic:false,camera:false});

      controls.current=()=>{};
    }
    let connected=false, playbackReady=false;
    // Keep only the last half-second of consented mic input during the handshake.
    const leadIn:Uint8Array<ArrayBuffer>[]=[];
    function voiced(packet:Uint8Array<ArrayBuffer>){
      const samples=new DataView(packet.buffer,packet.byteOffset,packet.byteLength);
      let energy=0;
      for(let i=1;i+1<packet.length;i+=2)energy+=samples.getInt16(i,true)**2;
      return energy>320*500**2;
    }
    function sync(){
      if(ended)return;
      const inputs=devices.available();
      setAvailable(inputs);
      if(!inputs.camera && !inputs.mic){finish("Allow microphone or camera access to start a call.");return;}
      if(!connected)return;
      flags=devices.state();
      setMedia(flags);
      if(!flags.mic)leadIn.length=0;
      if(!playbackReady && audio?.state==="running" && ws?.readyState===WebSocket.OPEN){
        playbackReady=true;
        const speaking=leadIn.filter(voiced).length>=2;
        send("media.set",{...flags,playbackReady:true,speaking});
        if(speaking)for(const packet of leadIn)ws.send(packet);
        leadIn.length=0;
      }else send("media.set",flags);
    }
    stop.current=()=>finish();
    controls.current=value=>{
      if(value.mic!==flags.mic)devices.setActive("mic",value.mic);
      if(value.camera!==flags.camera)devices.setActive("camera",value.camera);
      sync();
    };
    try {
      let inputs:Media={mic:false,camera:false};
      if(mockPreview){
        const info=await request("/me");
        if(ended)return;
        if(info.provider!=="mock")throw Error("Local preview requires a mock server.");
      }else{
        audio=new AudioContext();
        await audio.resume();
        if(ended) return;
        audio.onstatechange=()=>{if(connected && !playbackReady && audio?.state==="running")sync();};
        inputs=await devices.acquire(()=>{if(connected)sync();});
        if(!ended)sync();
        if(ended)return;
        stopRecording=await devices.prepare(packet=>{
          if(ended || !liveGrant)return;
          if(!playbackReady){
            if(devices.state().mic){
              leadIn.push(packet);
              if(leadIn.length>25)leadIn.shift();
            }
          }else if(flags.mic && ws?.readyState===WebSocket.OPEN && ws.bufferedAmount<16000) ws.send(packet);
        });
        if(ended){stopRecording();return;}
      }
      sid=selection.result?.sessionId || "";
      if(sid){
        try{
          const {snapshot}=await request("/sessions/"+sid);
          const shown=selection.result;
          const latest=snapshot.currentLook;
          if(!shown || !latest || latest.outfitId!==shown.outfitId || snapshot.version!==shown.version ||
              snapshot.rank!==(shown.rank||1)){
            pendingPreview.current=false;
            setSpoken(latest?{...latest,sessionId:sid,rank:snapshot.rank}:null);
            throw new Error("Your look changed. Review the selection before starting the call.");
          }
        }
        catch(e){
          if(!(e instanceof Error && e.message==="Session unavailable"))throw e;
          sid="";setSpoken(null);
        }
      }
      if(!sid && !ended) sid=(await request("/sessions","POST",{locale:"en",timezone:"Asia/Dubai",mode:"mixed"})).sessionId;
      if(ended)return;
      const permission=await request("/consents","POST",{scope:"live",provider:mockPreview?"mock":"gemini",sessionId:sid,
        policyVersion:mockPreview?"local-1":"manual-1",microphone:inputs.mic,camera:inputs.camera});
      liveGrant=permission.consentId;
      if(ended){await request("/consents/"+liveGrant,"DELETE");return;}
      const idToken=await accessToken(true);
      if(ended)return;
      const {ticket}=await request("/sessions/"+sid+"/tickets","POST");
      if(ended) return;
      ws=new WebSocket(api.replace(/^http/,"ws")+"/sessions/"+sid+"/live");
      ws.binaryType="arraybuffer";
      ws.onopen=()=>!ended && ws?.send(JSON.stringify({type:"auth",idToken,ticket,liveConsentId:permission.consentId,lookVersion:selection.result?.sessionId===sid?selection.result.version:0}));
      ws.onclose=()=>finish(mockPreview?"Mock call closed.":"Gemini Live connection closed. Start a new call.");
      ws.onmessage=event=>{
        if(ended) return;
        if(event.data instanceof ArrayBuffer){
          if(!play || !audio || new Uint8Array(event.data)[0]!==3) return;
          const pcm=new Int16Array(event.data.slice(1));
          const buffer=audio.createBuffer(1,pcm.length,24000);
          buffer.getChannelData(0).set(Float32Array.from(pcm,n=>n/32768));
          source=audio.createBufferSource();
          source.buffer=buffer;
          source.connect(audio.destination);
          const node=source;
          sources.add(node);
          node.onended=()=>sources.delete(node);
          next=Math.max(audio.currentTime,next);
          node.start(next);
          next+=buffer.duration;
          return;
        }
        const {type,payload}=JSON.parse(event.data);
        if(type==="memory.proposed")setProposal(payload);
        if(type==="agent.started") setProgress("Your stylist is choosing pieces...");
        if(type==="tool.started" && payload.name==="search_catalog")setProgress("Finding pieces in your budget...");
        if(type==="tool.started" && payload.name==="select_bundle")setProgress("Matching colors and silhouettes...");
        if(type==="tool.completed" && payload.name==="search_catalog")
          setProgress(payload.count===1?"Checking one selection":payload.count+" selections to compare");
        if(type==="preview.requested"){
          if(payload.status==="select_outfit_first"){
            pendingPreview.current=true;
            setProgress("Request a look first, then confirm the reference in Studio.");
          }else setIntent({action:payload.action});
        }
        if(type==="shopping.updated")shopping.incoming(payload.bag);
        if(type==="shopping.failed")shopping.incoming(undefined,payload.message);
        if(type==="outfit.ready"){
          setSpoken({...payload,sessionId:sid});
          setProgress("Your selection is ready.");
        }
        if(type==="turn.failed") setProgress(payload.code==="GEMINI_QUOTA"?"Gemini quota reached. Try later.":"I couldn't finish this look. Try asking again.");
        if(type==="turn.completed" && payload.clarification) setProgress(payload.clarification);
        if(type==="session.error"){finish(payload.message);return;}
        if(type==="session.ended"){finish("Gemini Live session ended.");return;}
        if(type==="session.started" && payload.status===(mockPreview?"mock":"real")){
          if(connected)return;
          setStatus("Connected");
          connected=true;
          if(mockPreview)return;
          sync();
            timers.push(window.setInterval(()=>{
              send("ping");
              const v=devices.video.current, c=canvas.current;
              if(!flags.camera || !v || !c || v.readyState<2 || !v.videoWidth) return;
              const scale=Math.min(1,640/Math.max(v.videoWidth,v.videoHeight));
              c.width=Math.round(v.videoWidth*scale);
              c.height=Math.round(v.videoHeight*scale);
              c.getContext("2d")?.drawImage(v,0,0,c.width,c.height);
              c.toBlob(async blob=>{
                if(!blob || blob.size>524288) return;
                const packet=new Uint8Array(blob.size+1);
                packet[0]=2;
                packet.set(new Uint8Array(await blob.arrayBuffer()),1);
                if(!ended && flags.camera && ws?.readyState===WebSocket.OPEN && ws.bufferedAmount<16000)
                  ws.send(packet);
              },"image/jpeg",0.75);
            },1000));
        }
        if(type==="audio.start"){play=true;setInterrupted(false);}
        if(type==="audio.end") {
          play=false;
          if(payload.interrupted) { interrupt(); setInterrupted(true); }
        }
        if(type==="caption.delta") setCaptions(lines=>{
          const prefix=payload.speaker==="user"?"You / ":"Talla / ";
          const last=lines.at(-1);
          return last?.startsWith(prefix)?[...lines.slice(0,-1),last+payload.text]:[...lines,prefix+payload.text];
        });
      };
    } catch(e) { finish(e instanceof Error?e.message:"Call unavailable."); }
  }

  const live=status==="Connected";
  const busy=live || status==="Connecting";
  return <main className="studio" aria-label="Personal Styling Studio">
    <StudioOnboarding busy={busy} added={shopping.actions.items.length>0}
      look={selection.result?.outfits.length ? [selection.result.outfitId,selection.result.version,selection.result.rank||1].join(":") : ""}/>
    {shopping.drawer}
    <div className="studio-pair grid gap-4">
      <section className="call-panel" aria-label="Styling call">
        <div className="video relative grid aspect-video place-items-center overflow-hidden rounded-2xl">
          <canvas hidden ref={canvas}/>
          <video ref={devices.video} autoPlay playsInline muted
            className="absolute h-full w-full object-contain" hidden={!media.camera}/>
          {!media.camera && <h2>{live?"Camera off":busy?"Connecting...":"Your private fitting room"}</h2>}
          <span className="call-status" role="status">{status}</span>
          {proposal && <MemoryReview key={JSON.stringify(proposal.after)} proposal={proposal} close={saved=>{
            setProposal(null);
            setProgress(saved?"Style Memory updated for future looks.":"Style Memory unchanged.");
          }}/>}
          <div className="controls">
            <Control kind="mic" disabled={!live||!available.mic} on={media.mic}
              label={media.mic?"Mute microphone":"Unmute microphone"} click={()=>controls.current({...media,mic:!media.mic})}/>
            <Control kind="phone" disabled={false} loading={busy&&!live} on={live}
              label={live?"End call":busy?"Cancel connection":"Start call"} click={()=>busy?stop.current():void start()}/>
            <Control kind="camera" disabled={!live||!available.camera} on={media.camera}
              label={media.camera?"Turn camera off":"Turn camera on"} click={()=>controls.current({...media,camera:!media.camera})}/>
          </div>
        </div>
        <div className="call-info">
          <div className="hint">{mockPreview?"Local mock call. Your microphone and camera stay off in this preview.":"This paid call shares your enabled microphone and camera with Google Gemini Live."}</div>
          {live && !mockPreview && (!available.mic||!available.camera) && <div className="hint" role="status">
            {available.mic?"Camera":"Microphone"} unavailable. Check site permissions before your next call.</div>}
          {busy && progress && <p className="stylist-progress" role="status">{progress}</p>}
          {live && interrupted && <p>Interrupted</p>}
        </div>
      </section>
      <section className="transcript"><h2>Conversation</h2>
        <div role="log" tabIndex={0} aria-label="Conversation messages" ref={transcript}>{!captions.length && <p>Your conversation will appear here.</p>}
        {captions.map((text,i)=><p key={i}>{text}</p>)}</div>
      </section>
      <OutfitPanel shopping={shopping.actions} key={selection.revision} result={selection.result} intent={intent} locks={locks} toggleLock={id=>setLocks(ids=>ids.includes(id)?ids.filter(i=>i!==id):[...ids,id])} video={devices.video.current} onChange={setSpoken}/>
    </div>
    <details className="manual-look"><summary>Style a look without a call</summary><Styling onResult={setSpoken} prepare={prepare}/></details>
  </main>;
}

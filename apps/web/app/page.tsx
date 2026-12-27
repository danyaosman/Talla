"use client";

import { useEffect, useRef, useState } from "react";
import { OutfitPanel, Styling, type Recommendation } from "./collection";
import { useDevices } from "./devices";
import { api, request } from "./api";

type Media = {mic:boolean; camera:boolean};

export default function Studio() {
  const devices=useDevices();
  const canvas = useRef<HTMLCanvasElement>(null);
  const [status,setStatus] = useState("Ready");
  const [consent,setConsent] = useState(false);
  const [media,setMedia] = useState<Media>({mic:false,camera:false});
  const [captions,setCaptions] = useState<string[]>([]);

  const [interrupted,setInterrupted] = useState(false);
  const [progress,setProgress]=useState("");


  const [selection,select]=useState<{result:Recommendation|null;revision:number}>({result:null,revision:0});
  const [referenceSlot,setReferenceSlot]=useState<HTMLDivElement|null>(null);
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
    select(previous=>({result,revision:previous.revision+1}));
  }
  const transcript=useRef<HTMLDivElement>(null);
  useEffect(()=>{
    const el=transcript.current;
    if(el) el.scrollTop=el.scrollHeight;
  },[captions]);
  const stop = useRef<() => void>(()=>{});
  const controls = useRef<(value:Media | "interrupt") => void>(()=>{});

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
    if (!consent || status === "Connecting" || status === "Connected") return;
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
      ended=true;
      timers.forEach(id=>window.clearInterval(id));
      send("session.end");
      ws?.close();
      stopRecording();
      devices.release();
      void audio?.close();
      if(liveGrant) void request("/consents/"+liveGrant,"DELETE").catch(()=>{});

      setProgress("");
      setConsent(false);
      setStatus(message);
      setMedia({mic:false,camera:false});

      controls.current=()=>{};
    }
    stop.current=()=>finish();
    controls.current=value=>{
      if(value==="interrupt"){
        play=false;
        interrupt();
        send("turn.interrupt");
      } else {
        {
          devices.setActive("mic",value.mic);
          devices.setActive("camera",value.camera);
        }
        flags=value;
        setMedia(value);
        send("media.set",value);
      }
    };
    try {
      audio=new AudioContext();
      await audio.resume();
      if(ended) return;
      await devices.acquire();
      if(ended)return;
      {
        stopRecording=await devices.prepare(packet=>{
          if(!ended && flags.mic && ws?.readyState===WebSocket.OPEN && ws.bufferedAmount<16000) ws.send(packet);
        });
        if(ended){stopRecording();return;}
      }
      sid=selection.result?.sessionId || "";
      if(sid){
        try{await request("/sessions/"+sid);}
        catch(e){
          if(!(e instanceof Error && e.message==="Session unavailable"))throw e;
          sid="";setSpoken(null);
        }
      }
      if(!sid && !ended) sid=(await request("/sessions","POST",{locale:"en",timezone:"Asia/Dubai",mode:"mixed"})).sessionId;
      if(ended)return;
      const permission=await request("/consents","POST",{scope:"live",provider:"gemini",sessionId:sid,
        policyVersion:"manual-1",microphone:true,camera:true});
      liveGrant=permission.consentId;
      if(ended){await request("/consents/"+liveGrant,"DELETE");return;}
      const {ticket}=await request("/sessions/"+sid+"/tickets","POST");
      if(ended) return;
      ws=new WebSocket(api.replace("http:","ws:")+"/sessions/"+sid+"/live");
      ws.binaryType="arraybuffer";
      ws.onopen=()=>ws?.send(JSON.stringify({type:"auth",ticket,liveConsentId:permission.consentId}));
      ws.onclose=()=>finish("Gemini Live connection closed. Start a new call.");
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
        if(type==="agent.started") setProgress("Style Director is preparing your look...");
        if(type==="tool.completed" && payload.name==="search_catalog")
          setProgress(payload.count+" options shortlisted");
        if(type==="preview.requested"){
          if(payload.status==="select_outfit_first"){
            pendingPreview.current=true;
            setProgress("Request a look first, then confirm the reference in Studio.");
          }else setIntent({action:payload.action});
        }
        if(type==="outfit.ready"){
          setSpoken({...payload,sessionId:sid});
          setProgress("Look "+payload.version+" validated.");
        }
        if(type==="turn.failed") setProgress(payload.code==="GEMINI_QUOTA"?"Gemini quota reached. Try later.":"Style Director / "+payload.code);
        if(type==="turn.completed" && payload.clarification) setProgress(payload.clarification);
        if(type==="session.error"){finish(payload.message);return;}
        if(type==="session.ended"){finish("Gemini Live session ended.");return;}
        if(type==="session.started" && payload.status==="real"){
          setStatus("Connected");
          controls.current({mic:true,camera:true});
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
  return <main>
    <small>Gemini Live</small>
    <h1>Personal Styling Studio</h1>
    <div className="studio-pair grid gap-5 md:grid-cols-[1.15fr_1fr]">
      <section aria-label="Styling call">
        <div className="relative mb-6 grid aspect-video place-items-center overflow-hidden rounded-2xl bg-[#502435] text-[#ffebcb]">
          <canvas hidden ref={canvas}/>
          <video ref={devices.video} autoPlay playsInline muted
            className="absolute h-full w-full object-contain" hidden={!media.camera}/>
          {!media.camera && <div className="text-center"><h2>{live?"Camera paused":"Your private fitting room"}</h2></div>}
        </div>
        <div ref={setReferenceSlot}/>
        <div role="status">{status}</div>
        {!busy ? <>
          <label className="my-5 flex items-start gap-3"><input className="mt-1.5" type="checkbox" checked={consent} onChange={e=>setConsent(e.target.checked)}/>
            I agree to send my voice and camera frames to Gemini Live and styling requests to the Style Director. Paid usage applies. Still photos require separate consent.</label>
          <button disabled={!consent} onClick={start}>Start Call</button>
        </> : <div className="mt-4 flex flex-wrap gap-3">
          <button disabled={!live} className="quiet" aria-pressed={media.mic} onClick={()=>controls.current({...media,mic:!media.mic})}>{media.mic?"Mute":"Unmute"}</button>
          <button disabled={!live} className="quiet" aria-pressed={media.camera} onClick={()=>controls.current({...media,camera:!media.camera})}>{media.camera?"Pause camera":"Resume camera"}</button>
          <button disabled={!live} className="quiet" onClick={()=>controls.current("interrupt")}>Interrupt</button>
          <button onClick={()=>stop.current()}>End call</button>
        </div>}
        {progress && <p role="status">{progress}</p>}
        {live && interrupted && <p>Interrupted</p>}
      </section>
      <OutfitPanel key={selection.revision} result={selection.result} intent={intent} slot={referenceSlot} video={devices.video.current} onChange={setSpoken}/>
    </div>
      <section className="transcript"><h2>Conversation</h2>
        <div role="log" ref={transcript}>{!captions.length && <p>Your conversation will appear here.</p>}
        {captions.map((text,i)=><p key={i}>{text}</p>)}</div>
      </section>
    <Styling onResult={setSpoken} prepare={prepare}/>
  </main>;
}

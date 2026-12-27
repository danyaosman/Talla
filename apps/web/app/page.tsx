"use client";

import { useEffect, useRef, useState } from "react";
import { OutfitPanel, Styling, type Recommendation } from "./collection";
import { useDevices } from "./devices";
import { api, request } from "./api";

type Media = {mic:boolean; camera:boolean};

function sample(canvas: HTMLCanvasElement) {
  const ctx = canvas.getContext("2d")!;
  const gradient = ctx.createLinearGradient(0,0,480,270);
  gradient.addColorStop(0, "#4f2032");
  gradient.addColorStop(1, "#b27769");
  ctx.fillStyle = gradient;
  ctx.fillRect(0,0,480,270);
  ctx.strokeStyle = "#ffebcb";
  ctx.lineWidth = 2;
  ctx.beginPath();
  for (let x=0;x<480;x++) {
    ctx.lineTo(x,134 + Math.sin(x/30 + Date.now()/1100)*36);
  }
  ctx.stroke();
  ctx.fillStyle = "#fff3e1";
  ctx.font = "16px Georgia";
  ctx.fillText("Synthetic camera  /  " + new Date().toLocaleTimeString(),24,240);
}

export default function Studio() {
  const [provider,setProvider]=useState("");
  const real=provider==="gemini";
  const devices=useDevices();
  const [manual,setManual]=useState(false);
  const [spent,setSpent]=useState(false);
  const [seconds,setSeconds]=useState(50);
  useEffect(()=>{ void request("/me").then(r=>{setManual(Boolean(r.manual));setSpent(Boolean(r.spent));setProvider(r.provider);}).catch(()=>setStatus("Sign in again")); },[]);
  const canvas = useRef<HTMLCanvasElement>(null);
  const [status,setStatus] = useState("Ready");
  const [consent,setConsent] = useState(false);
  const [media,setMedia] = useState<Media>({mic:false,camera:false});
  const [captions,setCaptions] = useState<string[]>([]);
  const [stats,setStats] = useState("");
  const [interrupted,setInterrupted] = useState(false);
  const [progress,setProgress]=useState("");
  const [preset,setPreset]=useState("dinner");
  const [callId,setCallId]=useState("");
  const [selection,select]=useState<{result:Recommendation|null;revision:number}>({result:null,revision:0});
  const [intent,setIntent]=useState<{action:string}|null>(null);
  const pendingPreview=useRef(false);
  function prepare(text:string){
    const swap=/change|swap|replace|other/i.test(text);
    const preview=/try.{0,40}on|look on me|see myself|preview/i.test(text);
    if(!preview && !swap)return false;
    if(!selection.result?.outfits.length){
      pendingPreview.current=true;
      return false;
    }
    const role=swap && text.match(/(?:change|swap|replace|other) (?:the |my )?(top|shirt|blazer|shoes|trousers|skirt)/i)?.[1]?.toLowerCase();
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
  const controls = useRef<(value:Media | "interrupt" | {preset:string}) => void>(()=>{});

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
    setStats("");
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
      if(manual) devices.release();
      void audio?.close();
      if(liveGrant) void request("/consents/"+liveGrant,"DELETE").catch(()=>{});
      setCallId("");
      setProgress("");
      setConsent(false);
      setStatus(message);
      setMedia({mic:false,camera:false});
      setCaptions([]);
      controls.current=()=>{};
    }
    stop.current=()=>finish();
    controls.current=value=>{
      if(typeof value==="object" && "preset" in value){
        ws?.send(JSON.stringify({type:"style.sample",turnId:crypto.randomUUID(),payload:value}));
        return;
      }
      if(value==="interrupt"){
        play=false;
        interrupt();
        send("turn.interrupt");
      } else {
        if(manual){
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
      if(manual){
        stopRecording=await devices.prepare(packet=>{
          if(!ended && flags.mic && ws?.readyState===WebSocket.OPEN && ws.bufferedAmount<16000) ws.send(packet);
        });
        if(ended){stopRecording();return;}
      }
      const session=selection.result?.sessionId?selection.result:await request("/sessions","POST",{locale:"en",timezone:"Asia/Dubai",mode:"mixed"});
      sid=session.sessionId;
      if(ended) { await request("/sessions/"+sid,"DELETE"); return; }
      const permission=await request("/consents","POST",{scope:"live",provider,sessionId:sid,policyVersion:manual?"manual-1":"local-1",
        ...(manual?{microphone:devices.enabled.mic,camera:devices.enabled.camera}:{})});
      if(ended) return;
      liveGrant=permission.consentId;
      const {ticket}=await request("/sessions/"+sid+"/tickets","POST");
      if(ended) return;
      ws=new WebSocket(api.replace("http:","ws:")+"/sessions/"+sid+"/live");
      ws.binaryType="arraybuffer";
      ws.onopen=()=>ws?.send(JSON.stringify({type:"auth",ticket,liveConsentId:permission.consentId}));
      ws.onclose=()=>finish(manual?"Gemini connection closed.":"Connection closed. Start a new call.");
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
        if(type==="turn.failed") setProgress("No new look was created. Check your request.");
        if(type==="turn.completed" && payload.clarification) setProgress(payload.clarification);
        if(manual && type==="session.ended"){finish("Test complete");return;}
        if(type==="session.started"){
          setStatus("Connected");
          setCallId(sid);
          if(manual){
            setSpent(true);
            controls.current(devices.enabled);
            const deadline=performance.now()+50000;
            timers.push(window.setInterval(()=>{
              setSeconds(Math.max(0,Math.ceil((deadline-performance.now())/1000)));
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
            return;
          }
          const decode=(s:string)=>Uint8Array.from(atob(s),c=>c.charCodeAt(0));
          const clips:Uint8Array[]=real?payload.speech.map(decode):[];
          const picture=real?decode(payload.jpeg):null;
          if(picture) {
            const image=new Image();
            image.onload=()=>canvas.current?.getContext("2d")?.drawImage(image,0,0,480,270);
            image.src="data:image/jpeg;base64,"+payload.jpeg;
          }
          const starts=[90,590,1900,7900,11000];
          let tick=0;
          const packet=new Uint8Array(641);
          packet[0]=1;
          const view=new DataView(packet.buffer);
          for(let i=0;i<320;i++) view.setInt16(1+i*2,500*Math.sin(i*Math.PI/20),true);
          timers.push(window.setInterval(()=>{
            if(flags.mic && ws?.readyState===WebSocket.OPEN && ws.bufferedAmount<16000){
              if(real){
                packet.fill(0,1);
                clips.forEach((clip,i)=>{
                  const offset=(tick-starts[i])*640;
                  if(offset>=0 && offset<clip.length) packet.set(clip.subarray(offset,offset+640),1);
                });
                tick++;
              }
              ws.send(packet);
            }
          },20));
          timers.push(window.setInterval(()=>{
            send("ping");
            if(!flags.camera || !canvas.current) return;
            if(picture) {
              if(ws?.readyState===WebSocket.OPEN) ws.send(new Blob([new Uint8Array([2]),picture]));
              return;
            }
            sample(canvas.current);
            canvas.current.toBlob(blob=>{
              if(blob && flags.camera && ws?.readyState===WebSocket.OPEN)
                ws.send(new Blob([new Uint8Array([2]),blob]));
            },"image/jpeg");
          },1000));
        }
        if(type==="audio.start") play=true;
        if(type==="audio.end") {
          play=false;
          if(payload.interrupted) { interrupt(); setInterrupted(true); }
        }
        if(type==="caption.delta") setCaptions(lines=>[...lines,payload.speaker+" · "+payload.text].slice(-30));
        if(type==="pong") setStats(payload.audioPackets+" audio packets · "+payload.cameraFrames+" frames");
      };
    } catch { finish("Call unavailable. Check the local services."); }
  }

  const live=status==="Connected";
  const busy=live || status==="Connecting";
  return <main>
    <small>{manual?"Gemini Live / Manual test":real?"Gemini Live · Paid synthetic test":provider==="mock"?"Local preview · Mock provider":"Checking provider"}</small>
    <h1>Personal Styling Studio</h1>
    <div className="studio-pair grid gap-5 md:grid-cols-[1.15fr_1fr]">
      <section aria-label="Styling call">
        <div className="relative mb-6 grid aspect-video place-items-center overflow-hidden rounded-2xl bg-[#502435] text-[#ffebcb]">
          <canvas className="absolute w-full" hidden={manual || !media.camera} width="480" height="270" ref={canvas}/>
          {manual && <video ref={devices.video} autoPlay playsInline muted
            className="absolute h-full w-full object-contain" hidden={live?!media.camera:!devices.enabled.camera}/>}
          {!(manual && !live ? devices.enabled.camera : media.camera) && <div className="text-center"><h2>{live?"In session":"Studio preview"}</h2>{manual?"Camera off":"Camera sample off"}</div>}
        </div>
        <div role="status">{status}</div>
        {manual && !busy && !spent && <div className="mt-3">
          <div className="flex flex-wrap gap-2">
            {(["mic","camera"] as const).map(kind=><button key={kind} disabled={devices.pending}
              className="quiet" aria-pressed={devices.enabled[kind]}
              onClick={()=>{setConsent(false);void devices.toggle(kind);}}>
              {devices.enabled[kind]?"Disable":"Enable"} {kind==="mic"?"microphone":"camera"}
            </button>)}
          </div>
          {devices.error && <p role="alert">{devices.error}</p>}
          <p className="text-sm">Local preview only until you start. One paid call, 50 seconds, one outfit. Try asking for a men's dinner look with shoes under AED 500.</p>
        </div>}
        {manual && spent && !busy ? <p>Manual test allowance used.</p> : !busy ? <>
          <label className="my-5 flex items-start gap-3"><input className="mt-1.5" type="checkbox" checked={consent} onChange={e=>setConsent(e.target.checked)}/>
            {manual?"I consent to sending enabled inputs to Gemini Live and my styling request to the Director. Google may retain content for abuse monitoring for 55 days.":real?"I agree to send synthetic speech and a generated shape to Gemini Live for a paid test.":"I agree to stream generated test tones and frames to the local mock."}{!manual && " My microphone and camera stay off."}</label>
          <button disabled={!consent || !provider || (manual && (devices.pending || !devices.enabled.mic))} onClick={start}>{manual?"Start Gemini Live":"Start test call"}</button>
        </> : <div className="mt-4 flex flex-wrap gap-3">
          <button disabled={!live} className="quiet" aria-pressed={media.mic} onClick={()=>controls.current({...media,mic:!media.mic})}>{manual?(media.mic?"Mute":"Unmute"):"Audio sample"}</button>
          <button disabled={!live || (manual && !devices.enabled.camera)} className="quiet" aria-pressed={media.camera} onClick={()=>controls.current({...media,camera:!media.camera})}>{manual?(media.camera?"Pause camera":"Resume camera"):"Camera sample"}</button>
          <button disabled={!live} className="quiet" onClick={()=>controls.current("interrupt")}>Interrupt</button>
          {!real && <>
            <select aria-label="Sample occasion" value={preset} onChange={e=>setPreset(e.target.value)}>
              <option value="dinner">Men's dinner under AED 500</option>
              <option value="office">Office separates</option>
              <option value="modest">Modest family gathering</option>
            </select>
            <button disabled={!live} className="quiet" onClick={()=>controls.current({preset})}>Mock styling request</button>
          </>}
          {manual && <span>{seconds}s remaining</span>}
          <button onClick={()=>stop.current()}>End call</button>
        </div>}
        {live && !real && <form onSubmit={async event=>{
          event.preventDefault();
          const text=String(new FormData(event.currentTarget).get("text"));
          if(prepare(text))return;
          const path="/sessions/"+callId;
          setProgress("Checking your request...");
          try {
            const state=await request(path);
            const turnId=crypto.randomUUID();
            const {runId}=await request(path+"/turns","POST",{turnId,text,baseVersion:state.snapshot.version||null});
            const {lastTurn}= (await request(path)).snapshot;
            if(lastTurn?.runId!==runId || !lastTurn.result) throw new Error();
            if(lastTurn.result.status!=="clarification") setSpoken({...lastTurn.result,sessionId:callId});
            setProgress(lastTurn.result.reason || "Validated look ready.");
          } catch { setProgress("No new look was created. Check your request."); }
        }}>
          <label>Message the mock stylist
            <input className="my-2 block w-full rounded-lg border p-2" name="text" required minLength={3} maxLength={300}
              placeholder="Men's dinner with shoes under AED 500"/>
          </label>
          <button>Send request</button>
        </form>}
        {live && progress && <p role="status">{progress}</p>}
        {live && interrupted && <p>Interruption received</p>}
        {stats && <output>{stats}</output>}
      </section>
      <OutfitPanel key={selection.revision} result={selection.result} intent={intent} video={devices.video.current} onChange={setSpoken}/>
    </div>
      <section className="transcript"><h2>{real?"Gemini captions":"Sample captions"}</h2>
        <div role="log" ref={transcript}>{captions.length===0 && <p>{manual?"Your conversation will appear here during the call.":"Enable an audio or camera sample during the call to test the connection."}</p>}
        {captions.map((text,i)=><p key={i}>{text}</p>)}</div>
      </section>
    <Styling onResult={setSpoken} prepare={prepare}/>
  </main>;
}

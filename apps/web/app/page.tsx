"use client";

import { useEffect, useRef, useState } from "react";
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
  useEffect(()=>{ void request("/me").then(r=>setProvider(r.provider)).catch(()=>setStatus("Sign in again")); },[]);
  const canvas = useRef<HTMLCanvasElement>(null);
  const [status,setStatus] = useState("Ready");
  const [consent,setConsent] = useState(false);
  const [media,setMedia] = useState<Media>({mic:false,camera:false});
  const [captions,setCaptions] = useState<string[]>([]);
  const [stats,setStats] = useState("");
  const [interrupted,setInterrupted] = useState(false);
  const [prompt,setPrompt] = useState("Smart casual Dubai outfit");
  const [budgetAed,setBudgetAed] = useState("");
  const [includeShoes,setIncludeShoes] = useState(false);
  const [outfitResult,setOutfitResult] = useState<{
    mode: string;
    status: string;
    reason?: string;
    feasible_count?: number;
    vto: string;
    outfits: Array<{
      rank: number;
      total_aed: number;
      currency: string;
      reason: string;
      items: Array<{
        product_id: string;
        name: string;
        category: string;
        price_aed: number;
        primary_color: string;
        material: string | null;
        sizes: string[];
        authorizationStatus: string;
        vto: string;
      }>;
    }>;
  } | null>(null);
  const [outfitBusy,setOutfitBusy] = useState(false);
  const [outfitError,setOutfitError] = useState("");
  const stop = useRef<() => void>(()=>{});
  const controls = useRef<(value:Media | "interrupt") => void>(()=>{});

  async function recommend(e: React.FormEvent) {
    e.preventDefault();
    setOutfitBusy(true);
    setOutfitError("");
    try {
      const body: Record<string, unknown> = { prompt, shoes: includeShoes };
      if (budgetAed.trim()) body.budget_aed = Number(budgetAed);
      const data = await request("/outfits/recommend", "POST", body);
      setOutfitResult(data);
    } catch {
      setOutfitError("Could not generate outfit recommendation.");
    } finally {
      setOutfitBusy(false);
    }
  }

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
    let ended=false, sid="", audio:AudioContext | undefined;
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
    function send(type:string,payload:object={}) {
      if(ws?.readyState===WebSocket.OPEN) ws.send(JSON.stringify({type,payload,turnId:null}));
    }
    function finish(message="Ended") {
      if(ended) return;
      ended=true;
      timers.forEach(id=>window.clearInterval(id));
      send("session.end");
      ws?.close();
      void audio?.close();
      if(sid) void request("/sessions/"+sid,"DELETE").catch(()=>{});
      setConsent(false);
      setStatus(message);
      setMedia({mic:false,camera:false});
      setCaptions([]);
      controls.current=()=>{};
    }
    stop.current=()=>finish();
    controls.current=value=>{
      if(value==="interrupt"){
        play=false;
        interrupt();
        send("turn.interrupt");
      } else {
        flags=value;
        setMedia(value);
        send("media.set",value);
      }
    };
    try {
      audio=new AudioContext();
      await audio.resume();
      if(ended) return;
      const session=await request("/sessions","POST",{locale:"en",timezone:"Asia/Dubai",mode:"mixed"});
      sid=session.sessionId;
      if(ended) { await request("/sessions/"+sid,"DELETE"); return; }
      const permission=await request("/consents","POST",{scope:"live",provider,sessionId:sid,policyVersion:"local-1"});
      if(ended) return;
      const {ticket}=await request("/sessions/"+sid+"/tickets","POST");
      if(ended) return;
      ws=new WebSocket(api.replace("http:","ws:")+"/sessions/"+sid+"/live");
      ws.binaryType="arraybuffer";
      ws.onopen=()=>ws?.send(JSON.stringify({type:"auth",ticket,liveConsentId:permission.consentId}));
      ws.onclose=()=>finish("Connection closed. Start a new call.");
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
        if(type==="session.started"){
          setStatus("Connected");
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
    <small>{real?"Gemini Live · Paid synthetic test":provider==="mock"?"Local preview · Mock provider":"Checking provider"}</small>
    <h1>Personal Styling Studio</h1>
    <div className="grid gap-5 md:grid-cols-[3fr_2fr]">
      <section>
        <div className="relative mb-6 grid aspect-video place-items-center overflow-hidden rounded-2xl bg-[#502435] text-[#ffebcb]">
          <canvas className="absolute w-full" hidden={!media.camera} width="480" height="270" ref={canvas}/>
          {!media.camera && <div className="text-center"><h2>{live?"In session":"Studio preview"}</h2>Camera sample off</div>}
        </div>
        <div role="status">{status}</div>
        {!busy ? <>
          <label className="my-5 flex items-start gap-3"><input className="mt-1.5" type="checkbox" checked={consent} onChange={e=>setConsent(e.target.checked)}/>
            {real?"I agree to send synthetic speech and a generated shape to Gemini Live for a paid test.":"I agree to stream generated test tones and frames to the local mock."} My microphone and camera stay off.</label>
          <button disabled={!consent || !provider} onClick={start}>Start test call</button>
        </> : <div className="mt-4 flex flex-wrap gap-3">
          <button disabled={!live} className="quiet" aria-pressed={media.mic} onClick={()=>controls.current({...media,mic:!media.mic})}>Audio sample</button>
          <button disabled={!live} className="quiet" aria-pressed={media.camera} onClick={()=>controls.current({...media,camera:!media.camera})}>Camera sample</button>
          <button disabled={!live} className="quiet" onClick={()=>controls.current("interrupt")}>Interrupt</button>
          <button onClick={()=>stop.current()}>End call</button>
        </div>}
      </section>
      <section><h2>{real?"Gemini captions":"Sample captions"}</h2>
        <div role="log">{captions.length===0 && <p>Enable an audio or camera sample during the call to test the connection.</p>}
        {captions.map((text,i)=><p key={i}>{text}</p>)}</div>
        {live && interrupted && <p>Interruption received</p>}
        {stats && <output>{stats}</output>}
      </section>
    </div>
    <section className="mt-5">
      <small>Reduced demo subset · Mock deterministic bundle filter · VTO blocked</small>
      <h2 className="mt-1">Outfit recommendations</h2>
      <form className="mt-4 flex flex-wrap items-end gap-3" onSubmit={recommend}>
        <label className="grid min-w-[240px] flex-1 gap-1">
          <span>Styling request</span>
          <input
            type="text"
            className="rounded-lg border border-[#d6c8b6] bg-white px-3 py-2"
            value={prompt}
            onChange={e=>setPrompt(e.target.value)}
            minLength={3}
            required
          />
        </label>
        <label className="grid w-36 gap-1">
          <span>Budget (AED)</span>
          <input
            type="number"
            min={1}
            max={20000}
            placeholder="Profile"
            className="rounded-lg border border-[#d6c8b6] bg-white px-3 py-2"
            value={budgetAed}
            onChange={e=>setBudgetAed(e.target.value)}
          />
        </label>
        <label className="flex items-center gap-2 pb-2">
          <input type="checkbox" checked={includeShoes} onChange={e=>setIncludeShoes(e.target.checked)}/>
          <span>Include shoes</span>
        </label>
        <button type="submit" disabled={outfitBusy || !provider}>
          {outfitBusy ? "Filtering…" : "Get outfit recommendation"}
        </button>
      </form>
      {outfitError && <p role="alert">{outfitError}</p>}
      {outfitResult && outfitResult.status === "unsatisfiable" && (
        <p role="status" className="mt-4">{outfitResult.reason}</p>
      )}
      {outfitResult && outfitResult.outfits.length > 0 && (
        <div className="mt-5 grid gap-4 md:grid-cols-2">
          {outfitResult.outfits.map(outfit => (
            <article key={outfit.rank} className="rounded-2xl border border-[#e3d9cb] bg-[#faf7f1] p-4">
              <div className="flex items-baseline justify-between gap-2">
                <h3 className="font-serif text-xl">Look {outfit.rank}</h3>
                <span className="text-sm font-semibold">{outfit.currency} {outfit.total_aed.toFixed(2)}</span>
              </div>
              <p className="mt-1 mb-3 text-sm text-[#6b564e]">{outfit.reason}</p>
              <ul className="grid gap-2">
                {outfit.items.map(item => (
                  <li key={item.product_id} className="rounded-xl border border-[#e3d9cb] bg-white p-3 text-sm">
                    <div className="flex justify-between gap-2">
                      <strong>{item.name}</strong>
                      <span>AED {item.price_aed.toFixed(2)}</span>
                    </div>
                    <div className="mt-1 text-xs text-[#6b564e]">
                      {item.category} · {item.primary_color} · material: {item.material ?? "unknown"} · sizes: {item.sizes.join(", ") || "unknown"}
                    </div>
                    <div className="mt-1 text-xs uppercase tracking-wider text-[#80384a]">
                      Placeholder only · VTO {item.vto}
                    </div>
                  </li>
                ))}
              </ul>
            </article>
          ))}
        </div>
      )}
    </section>
  </main>;
}

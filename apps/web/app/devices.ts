import {useCallback,useEffect,useRef,useState} from "react";

type Input = "mic" | "camera";

export function useDevices(){
  const video=useRef<HTMLVideoElement>(null);
  const streams=useRef<Partial<Record<Input,MediaStream>>>({});
  const generation=useRef(0);
  const [pending,setPending]=useState(false);
  const [error,setError]=useState("");
  const [enabled,setEnabled]=useState({mic:false,camera:false});
  const release=useCallback(()=>{
    generation.current++;
    for(const stream of Object.values(streams.current)) stream.getTracks().forEach(t=>t.stop());
    streams.current={};
    if(video.current) video.current.srcObject=null;
    setEnabled({mic:false,camera:false});
  },[]);
  useEffect(()=>{
    window.addEventListener("pagehide",release);
    window.addEventListener("studio:leave",release);
    return ()=>{
      window.removeEventListener("pagehide",release);
      window.removeEventListener("studio:leave",release);
      release();
    };
  },[release]);

  async function toggle(kind:Input){
    setError("");
    const previous=streams.current[kind];
    if(previous){
      previous.getTracks().forEach(t=>t.stop());
      delete streams.current[kind];
      if(kind==="camera" && video.current) video.current.srcObject=null;
      setEnabled(v=>({...v,[kind]:false}));
      return;
    }
    const id=generation.current;
    setPending(true);
    try{
      const stream=await navigator.mediaDevices.getUserMedia(kind==="mic"?
        {audio:{channelCount:1,echoCancellation:true,noiseSuppression:true}}:
        {video:{width:{ideal:640},height:{ideal:480},facingMode:"user"}});
      if(generation.current!==id){stream.getTracks().forEach(t=>t.stop());return;}
      streams.current[kind]=stream;
      if(kind==="camera" && video.current) video.current.srcObject=stream;
      stream.getTracks()[0].onended=()=>{
        if(streams.current[kind]===stream) void toggle(kind);
      };
      setEnabled(v=>({...v,[kind]:true}));
    }catch{
      setError("Device unavailable. Check Chrome site permissions and close other apps using it.");
    }finally{setPending(false);}
  }

  async function prepare(send:(data:Uint8Array<ArrayBuffer>)=>void){
    const stream=streams.current.mic;
    if(!stream) return ()=>{};
    const ctx=new AudioContext({sampleRate:16000});
    try{
      await ctx.resume();
      await ctx.audioWorklet.addModule("/pcm.js");
      const node=new AudioWorkletNode(ctx,"studio-pcm",{channelCount:1,channelCountMode:"explicit"});
      node.port.onmessage=e=>send(e.data);
      ctx.createMediaStreamSource(stream).connect(node);
      node.connect(ctx.destination);
      return ()=>{node.port.close();node.disconnect();void ctx.close();};
    }catch(e){await ctx.close();throw e;}
  }

  function setActive(kind:Input, active:boolean){
    streams.current[kind]?.getTracks().forEach(t=>t.enabled=active);
  }
  return {video,enabled,error,pending,prepare,toggle,release,setActive};
}

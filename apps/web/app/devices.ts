import {useCallback,useEffect,useRef} from "react";

type Input = "mic" | "camera";

export function useDevices(){
  const video=useRef<HTMLVideoElement>(null);
  const streams=useRef<Partial<Record<Input,MediaStream>>>({});
  const generation=useRef(0);
  const release=useCallback(()=>{
    generation.current++;
    for(const stream of Object.values(streams.current)) stream.getTracks().forEach(t=>t.stop());
    streams.current={};
    if(video.current) video.current.srcObject=null;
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

  async function acquire(){
    const id=generation.current;
    const stream=await navigator.mediaDevices.getUserMedia({
      audio:{channelCount:1,echoCancellation:true,noiseSuppression:true},
      video:{width:{ideal:1280},height:{ideal:960},facingMode:"user"}
    });
    if(id!==generation.current){stream.getTracks().forEach(t=>t.stop());return;}
    streams.current.mic=new MediaStream(stream.getAudioTracks());
    streams.current.camera=new MediaStream(stream.getVideoTracks());
    if(video.current)video.current.srcObject=streams.current.camera;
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
  return {video,acquire,prepare,release,setActive};
}

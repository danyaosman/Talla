"use client";

import {useState} from "react";
import {request} from "./api";
import {describe,fieldName,type Proposal} from "./preferences";

export default function MemoryReview({proposal,close}:{proposal:Proposal;close:(saved:boolean)=>void}){
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  const {field,before,after}=proposal;
  async function confirm(){
    setBusy(true);
    try{
      await request("/profile","PUT",after);
      close(true);
    }catch(e){
      setError(e instanceof Error?e.message:"Check Style Memory before trying again.");
      setBusy(false);
    }
  }
  return <div className="memory-review" role="region" aria-label="Review style memory">
    <div aria-live="polite">
      <h2>Update Style Memory?</h2>
      <p>{fieldName(field)} &middot; {describe(before,field)||"Not set"} &rarr; {describe(after,field)||"Not set"}</p>
      <p className="caption">Applies to future styling requests.</p>
      {error && <p role="alert">{error}</p>}
    </div>
    <div className="flex gap-2">
      <button disabled={busy} onClick={confirm}>{busy?"Saving...":proposal.action==="forget"?"Confirm removal":"Save preference"}</button>
      <button className="quiet" disabled={busy} onClick={()=>close(false)}>Dismiss</button>
    </div>
  </div>;
}

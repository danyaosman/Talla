"use client";

import {useCallback,useEffect,useRef,useState} from "react";
import {request} from "./api";
import type {Recommendation} from "./collection";

type Line={product:string;name:string;retailer:string;color:string;price:number;quantity:number;
  options:string[];size:string|null;catalogPrice?:number;sandboxSize:boolean;subtotal:number;availability:string;version:number};
type Costs={subtotal:number;tax:number;included:boolean;shipping:number;total:number};
type Quote={id:string;digest:string;expires:number;sessionId:string;version:number;outfitId:string;costs:Costs};
type Receipt={reference:string;shopifyId:string;name:string;payment:string;at:string;costs:Costs};
type Bag={id:string;sessionId:string;revision:number;status:string;lines:Line[];subtotal:number;error?:string;
  quote?:Quote;receipt?:Receipt;events:{name:string;at:number}[]};
type Action="add"|"update"|"remove"|"replace"|"clear"|"quote";
export type ShoppingActions={add:(id?:string)=>void;items:string[];disabled:boolean};
const price=(n:number)=>"AED "+Math.floor(n/100)+"."+String(n%100).padStart(2,"0");

export function useShopping(result:Recommendation|null,restore:(r:Recommendation)=>void){
  const [bag,setBag]=useState<Bag>();
  const [open,setOpen]=useState(false);
  const [busy,setBusy]=useState("");
  const [error,setError]=useState("");
  const [images,setImages]=useState<Record<string,string>>({});
  const [now,tick]=useState(Date.now());
  const lock=useRef(false);
  const generation=useRef(0);
  const close=useRef<HTMLButtonElement>(null);
  const trigger=useRef<HTMLButtonElement>(null);
  const refresh=useCallback(async()=>{
    const seq=++generation.current;
    try{
      const value=await request("/shopping") as Bag;
      if(generation.current===seq)setBag(value);
      return value;
    }catch(e){
      if(generation.current===seq)setError(e instanceof Error?e.message:"Shopping bag unavailable.");
    }
  },[]);
  useEffect(()=>{
    let valid=true;
    void refresh().then(async data=>{
      if(!result && data?.sessionId && data.lines.length && !data.receipt){
        try{
          const {snapshot}=await request("/sessions/"+data.sessionId);
          if(valid && snapshot.currentLook)restore({...snapshot.currentLook,sessionId:data.sessionId});
        }catch{/* An expired session requires a fresh look. */}
      }
    });
    return ()=>{valid=false;};
  },[result,refresh]);
  useEffect(()=>{
    if(!open)return;
    close.current?.focus({preventScroll:true});
    const timer=setInterval(()=>tick(Date.now()),1000);
    function key(e:KeyboardEvent){if(e.key==="Escape")dismiss();}
    window.addEventListener("keydown",key);
    request("/catalog").then(c=>setImages(Object.fromEntries(c.items.map((i:{product_id:string;image_urls:string[]})=>
      [i.product_id,i.image_urls[0]])))).catch(()=>{});
    return ()=>{clearInterval(timer);window.removeEventListener("keydown",key);};
  },[open]);
  function dismiss(){setOpen(false);trigger.current?.focus({preventScroll:true});}
  const pending=["submitting","draft","unknown"].includes(bag?.status||"");
  const receipt=bag?.receipt;
  const frozen=!!busy||pending||!!receipt;
  const lines=bag?.lines||[];
  const count=lines.reduce((n,l)=>n+l.quantity,0);
  const q=bag?.quote;
  const fresh=!!q && q.expires*1000>now && result?.version===q.version &&
    result.outfitId===q.outfitId && result.sessionId===q.sessionId;
  const costs=receipt?.costs||((fresh||pending)?q?.costs:undefined);

  function incoming(value?:Bag,message?:string){
    setOpen(true);
    setError(message||"");
    if(value){generation.current++;setBag(value);}
    else void refresh();
  }
  async function post(path:string,body:object,title:string){
    if(lock.current)return;
    lock.current=true;generation.current++;
    setBusy(title);setOpen(true);setError("");
    try{
      const next=await request("/shopping/"+path,"POST",body);
      generation.current++;setBag(next);tick(Date.now());
    }catch(e){
      setError(e instanceof Error?e.message:"Unable to confirm the result. Check the bag.");
      await refresh();
    }finally{lock.current=false;setBusy("");}
  }
  function edit(action:Action,id?:string,extra:object={}){
    if(!result||!bag||frozen){incoming();return;}
    void post("sessions/"+result.sessionId,{action,items:id?[id]:[],bagId:bag.id,revision:bag.revision,
      outfitId:result.outfitId,version:result.version,...extra},action==="quote"?"Checking Shopify prices and inventory...":
      action==="replace"?"Finding an alternative...":"Updating bag...");
  }
  const actions:ShoppingActions={items:receipt?[]:lines.map(i=>i.product),disabled:!!busy,
    add:id=>edit("add",id)};
  const drawer=<>
    <button ref={trigger} className="quiet bag-toggle" aria-expanded={open} aria-controls="bag-drawer"
      aria-label={"Shopping bag, "+(receipt?0:count)+" items"} onClick={()=>{if(open)dismiss();else incoming();}}>
      <svg width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" aria-hidden>
        <path d="M5 7h14l2 14H3L5 7Zm3 2V6a4 4 0 1 1 8 0v3"/></svg>
      Bag <span>{receipt?0:count}</span>
    </button>
    {open && <aside id="bag-drawer" aria-label="Shopping bag" className="bag">
      <div className="bag-row"><h2>{receipt?"Sandbox receipt":"Shopping bag"}</h2>
        <button ref={close} className="quiet" onClick={dismiss} aria-label="Close shopping bag">Close</button></div>
      <p className="bag-note">Shopify sandbox &middot; No payment or fulfillment. Retailer stock is unverified.</p>
      {!receipt && !pending && <p>{fresh?"Shopify sandbox prices":"Catalog prices"}. Sizes and inventory are for sandbox use only.</p>}
      {!lines.length && <p>Add a garment or outfit from your recommendations.</p>}
      {lines.map(i=><article key={i.product}>
        {images[i.product] && <img src={images[i.product]} alt="" referrerPolicy="no-referrer"/>}
        <div>
          <small>{i.retailer}</small><h3>{i.name}</h3>
          <div>{i.color} &middot; {price(i.price)} each</div>
          {i.catalogPrice!==undefined && i.catalogPrice!==i.price && <div>Catalog price {price(i.catalogPrice)}</div>}
          <div>{i.quantity} &times; {i.size||"Select size"} &middot; {price(i.subtotal)}</div>
          {!receipt && !pending && <>
            <div className="bag-tools">
              <select disabled={frozen||!result} aria-label={"Size for "+i.name} value={i.size||""}
                onChange={e=>edit("update",i.product,{size:e.target.value})}>
                <option value="" disabled>Size</option>{i.options.map(s=><option key={s}>{s}</option>)}
              </select>
              <select disabled={frozen||!result} aria-label={"Quantity for "+i.name} value={i.quantity}
                onChange={e=>edit("update",i.product,{quantity:Number(e.target.value)})}>
                {Array.from({length:10},(_,j)=><option key={j} value={j+1}>Qty {j+1}</option>)}
              </select>
              <button className="quiet" disabled={frozen||!result} onClick={()=>edit("remove",i.product)}>Remove</button>
              <button className="quiet" disabled={frozen||!result} onClick={()=>edit("replace",i.product)}>Replace</button>
            </div>
            <div className="caption">{i.sandboxSize?"Test size only":"Catalog sizes"} &middot; {i.availability}</div>
          </>}
        </div>
      </article>)}
      {!!lines.length && <div className="bag-costs">
        <div>Subtotal <span>{price(bag!.subtotal)}</span></div>
        {costs?<><div>Tax {costs.included?"(included)":""}<span>{price(costs.tax)}</span></div>
          <div>Shipping <span>{price(costs.shipping)}</span></div>
          <div className="total">Shopify total <span>{price(costs.total)}</span></div></>:
          <p>Review to check inventory, tax, shipping and final total.</p>}
      </div>}
      {error && <p role="alert">{error}</p>}
      {bag?.error && <p role="alert">{bag.error}</p>}
      {busy && <p role="status">{busy}</p>}
      {receipt?<div className="bag-note">
        <h3>Shopify {receipt.name}</h3>
        <p>Your demo order has been created successfully. No payment has been charged.</p>
        <div>{receipt.shopifyId}</div><div>Talla {receipt.reference}</div>
        <p>{new Date(receipt.at).toLocaleString()} &middot; Payment {receipt.payment}</p>
        <button disabled={!!busy} onClick={()=>post("new/"+bag!.id,{},"Opening bag...")}>Start a new bag</button>
      </div>:pending?<div className="bag-note">
        <p>Order awaiting verification. Do not resubmit.</p>
        <button disabled={!!busy} onClick={()=>post("reconcile",{},"Checking Shopify...")}>Check order status</button>
      </div>:!!lines.length && <>
        {!result && <p>Request a new look to continue with this saved bag.</p>}
        {q && !fresh && <p>Quote changed or expired. Review again.</p>}
        {fresh && q && bag?.status==="quoted"?<>
          <p>Sandbox quote valid until {new Date(q.expires*1000).toLocaleTimeString()}. No real payment or fulfillment.</p>
          <button disabled={!!busy} onClick={()=>post("confirm",{quoteId:q.id,digest:q.digest,mode:"sandbox"},
            "Submitting this quote...")}>Confirm demo order</button>
        </>:<button disabled={!!busy||!result||lines.some(i=>!i.size)} onClick={()=>edit("quote")}>Review order</button>}
        <button className="quiet ml-2" disabled={!!busy||!result} onClick={()=>edit("clear")}>Clear bag</button>
      </>}
      {bag && !!bag.events.length && <details className="mt-3"><summary>{bag.events.at(-1)?.name}</summary>
        {bag.events.map((e,n)=><div key={n}>{new Date(e.at*1000).toLocaleTimeString()} &middot; {e.name}</div>)}</details>}
      <button className="quiet mt-3" disabled={!!busy} onClick={()=>incoming()}>Refresh bag</button>
    </aside>}
  </>;
  return {drawer,actions,incoming};
}

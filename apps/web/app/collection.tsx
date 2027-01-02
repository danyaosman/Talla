"use client";

import { useEffect, useRef, useState } from "react";
import type {ShoppingActions} from "./shopping";
import TryOn from "./try-on";
import Image from "next/image";
import { request } from "./api";

type Product = {
  product_id:string; category:string; name:string; retailer:string; brand:string;
  primary_color:string; material:string|null; sizes:string[]; gender:string;
  price_minor:number; url:string; verified:string;
  image_urls:string[]; image_count:number;
};

export type Recommendation = {
  sessionId:string; outfitId:string; version:number; rank?:number;
  mode:string; status:string; reason?:string; feasible_count:number;
  constraints:{requested?:string[];owned?:string[];gender:string; budget:number|null; inclusive:boolean; occasion:string};
  outfits:{rank:number; total_minor:number; reason:string; items:Product[]}[];
};

const money = (value:number) => "AED " + (value/100).toFixed(2);
export const palette:Record<string,string> = {
  black:"#292528", white:"#fff", "off white":"#fffbef", navy:"#172f4e",
  "navy blue":"#263652", "dark navy":"#152134", grey:"#a29994", silver:"#c9c7c6",
  beige:"#dfc9ad", brown:"#805542", blue:"#6496be", green:"#507459", charcoal:"#4e5056",
  "pastel yellow":"#f3dd91", chocolate:"#72452c", "dark green":"#214732",
  stone:"#b6aa95", "mid-blue":"#5377a0", "deep blue":"#273e66"
};

function displayName(name:string,brand:string){
  const title=name.toLowerCase().startsWith(brand.toLowerCase()+" ")?name.slice(brand.length).trim():name;
  return title.split(/\s+[|\u2013\u2014]\s+/)[0]||name;
}

function Gallery({item}:{item:Product}) {
  const track=useRef<HTMLDivElement>(null);
  const [index,setIndex]=useState(0);
  const [failed,setFailed]=useState<string[]>([]);
  const urls=item.image_urls;
  const multiple=urls.length>1;
  function goTo(target:number) {
    const el=track.current;
    const next=(target+urls.length)%urls.length;
    if(el) el.scrollTo({left:next*el.clientWidth});
  }

  return <div className="product-gallery relative mb-4 aspect-[3/4] w-full overflow-hidden rounded-xl bg-surface"
    role="group" aria-label={item.name+" photos"} aria-roledescription={multiple?"carousel":undefined}
    onKeyDown={event=>{
      if(!multiple || !["ArrowLeft","ArrowRight"].includes(event.key)) return;
      event.preventDefault();
      goTo(index+(event.key==="ArrowLeft"?-1:1));
    }}>
    {!urls.length && <div className="grid h-full place-items-center text-sm">No photo listed</div>}
    <div ref={track} tabIndex={multiple?0:undefined}
      className="flex h-full snap-x snap-mandatory overflow-x-auto overscroll-x-contain motion-safe:scroll-smooth [scrollbar-width:none] [&::-webkit-scrollbar]:hidden"
      onScroll={({currentTarget:el})=>{
        if(el.clientWidth) setIndex(Math.max(0,Math.min(urls.length-1,Math.round(el.scrollLeft/el.clientWidth))));
      }}>
      {urls.map((url,i)=><div key={i} className="relative grid h-full w-full shrink-0 snap-center place-items-center">
        {failed.includes(url) ? "Photo unavailable" :
          <Image src={url} fill unoptimized className="object-cover" loading="lazy"
            referrerPolicy="no-referrer" alt={item.name+" view "+(i+1)}
            onError={()=>setFailed(previous=>[...previous,url])}/>}
      </div>)}
    </div>
    {multiple && <>
      {[-1,1].map(step=><button key={step} type="button"
        className={"photo-arrow "+(step<0?"left-2":"right-2")}
        title={step<0?"Previous photo":"Next photo"} aria-label={step<0?"Previous photo":"Next photo"} onClick={()=>goTo(index+step)}>
        <svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <path d={step<0?"M15 5l-7 7 7 7":"M9 5l7 7-7 7"} strokeLinecap="round" strokeLinejoin="round"/>
        </svg>
      </button>)}
      <div className="absolute bottom-3 left-1/2 flex -translate-x-1/2 rounded-full bg-ink/60 px-1 backdrop-blur-sm">
        {urls.map((_,i)=><button key={i} type="button" className="photo-dot"
          title={"Go to photo "+(i+1)} aria-label={"Go to photo "+(i+1)} aria-current={index===i?"true":undefined}
          onClick={()=>goTo(i)}/>)}
      </div>
    </>}
  </div>;
}

function Card({item}:{item:Product}) {
  return <article className="flex min-w-0 flex-col rounded-2xl border border-line bg-surface p-4">
    <Gallery item={item}/>
    <div className="flex items-center justify-between gap-2 text-xs text-muted">
      <span>{item.brand} · {item.category}</span>
      <span className="shrink-0 font-medium">{money(item.price_minor)}</span>
    </div>
    <h3 className="my-3 font-sans text-base font-medium leading-snug">{item.name}</h3>
    <div className="flex items-center gap-2 text-sm">
      <span aria-hidden className="inline-block size-4 rounded-full border border-line"
        style={{background:palette[item.primary_color.toLowerCase()] || "var(--secondary)"}}/>
      {item.primary_color}
    </div>
    <div className="my-2 text-sm">{item.material || "Material unknown"}</div>
    <div className="mb-4 text-xs">Listed sizes · {item.sizes.join(" / ") || "Unknown"}</div>
    <footer className="mt-auto flex flex-wrap justify-between gap-2 border-t border-line pt-3 text-xs">
      <span>{item.product_id}</span>
      <a className="retailer underline" href={item.url} target="_blank" rel="noreferrer">{item.retailer} ↗</a>
    </footer>
  </article>;
}

function Cards({items}:{items:Product[]}) {
  return <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-3">
    {items.map(item=><Card key={item.product_id} item={item}/>)}
  </div>;
}

export function OutfitPanel({result,onChange,intent,video,locks,toggleLock,shopping}:{shopping:ShoppingActions;result:Recommendation|null;
  onChange:(r:Recommendation)=>void;intent:{action:string}|null;video:HTMLVideoElement|null;locks:string[];toggleLock:(id:string)=>void}) {
  const [slot,setSlot]=useState<HTMLDivElement|null>(null);
  const [overflow,setOverflow]=useState(false);
  const lookIndex=(result?.rank||1)-1;
  const [open,setOpen]=useState(false);
  const [changing,setChanging]=useState(false);
  const [message,setMessage]=useState("");
  async function change(rank:number,replaceId?:string){
    if(!result || changing)return;
    if(locks.some(id=>replaceId===id || !result.outfits[rank-1]?.items.some(i=>i.product_id===id))){
      setMessage("Unlock your pieces before switching looks.");return;
    }
    setMessage("");setChanging(true);
    try{
      const next=await request("/sessions/"+result.sessionId+"/looks","POST",{
        outfitId:result.outfitId,version:result.version,rank,replaceId
      });
      onChange(next);
    }catch(e){setMessage(e instanceof Error?e.message:"No replacement available.");}
    finally{setChanging(false);}
  }
  const strip=useRef<HTMLDivElement>(null);
  const [index,setIndex]=useState(0);
  useEffect(()=>{
    const row=strip.current,card=row?.children[index];
    if(row && card instanceof HTMLElement)row.scrollLeft=card.offsetLeft;
  },[index]);
  const look=result?.outfits[lookIndex];
  const item=look?.items[index];
  const owned=result?.constraints.owned||[];
  const heading=!look?"Your selection":look.items.length===1?
    "Your "+look.items[0].category:result?.constraints.requested?.length||owned.length?"The finishing pieces":"Your complete look";
  useEffect(()=>{
    const row=strip.current;
    if(!row)return;
    const observer=new ResizeObserver(()=>setOverflow(row.scrollWidth>row.clientWidth+1));
    observer.observe(row);
    for(const card of row.children)observer.observe(card);
    return ()=>observer.disconnect();
  },[look]);
  useEffect(()=>{
    if(!intent || !look)return;
    if(intent.action==="preview"){
      setOpen(true);
      return;
    }
    const role=look.items.findIndex(i=>i.category===intent.action ||
        (intent.action==="top" && i.category==="shirt") ||
        (intent.action==="bottom" && ["trousers","jeans","skirt"].includes(i.category)));
    if(role<0){setMessage("That piece is not in this look.");return;}
    setIndex(role);
    setMessage("Select Replace on the highlighted piece to keep the others.");
  },[intent,look]);
  return <><section aria-label="Recommendations" className="outfit-panel">
    <div className="flex flex-wrap items-center justify-between gap-2">
      <h2>{heading}</h2>
      {!!owned.length && <div className="owned-list">{owned.map(name=>
        <span key={name}>Your {name} &middot; Owned &amp; locked</span>)}</div>}
      {look && result && <button className="quiet" disabled={changing} onClick={async()=>{
        try{
          await request("/looks","POST",{sessionId:result.sessionId,outfitId:result.outfitId,version:result.version,rank:look.rank});
          setMessage("Outfit saved in My Looks.");
        }catch(e){setMessage(e instanceof Error?e.message:"Could not verify save.");}
      }}>Save outfit</button>}
      {look && <span className="total"><span>New items</span> {money(look.total_minor)}</span>}
      {result && result.outfits.length>1 && <select aria-label="Choose look" className="rounded-full border px-3 py-1 text-sm"
        disabled={changing} value={lookIndex} onChange={event=>void change(Number(event.target.value)+1)}>
        {result.outfits.map((o,i)=><option key={o.rank} value={i}>Look {o.rank}</option>)}
      </select>}
    </div>
    {result && look && item ? <>
      <div className="look-strip" ref={strip} aria-label="Recommended pieces" role="group">
        {look.items.map((piece,i)=><article key={piece.product_id} className={overflow&&i===index?"chosen":""}>
          <Gallery item={piece}/>
          <div className="piece-copy">
            <a href={piece.url} target="_blank" rel="noreferrer">{piece.retailer} &#8599;</a>
            <h3 title={piece.name}>{displayName(piece.name,piece.brand)}</h3>
            <b>{money(piece.price_minor)}</b>
            <div className="piece-price">
              <button className="piece-lock" aria-pressed={locks.includes(piece.product_id)}
                aria-label={"Lock "+piece.name+" against manual replacement"}
                title={locks.includes(piece.product_id)?"Unlock piece":"Lock against manual replacement"}
                onClick={()=>toggleLock(piece.product_id)}>
                <svg aria-hidden="true" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8">
                  <rect x="5" y="10" width="14" height="11" rx="3"/>
                  <path d={locks.includes(piece.product_id)?"M8 10V7a4 4 0 0 1 8 0v3":"M8 10V7a4 4 0 0 1 8 0"}/>
                </svg>
              </button>
              <button disabled={shopping.disabled||shopping.items.includes(piece.product_id)}
                aria-label={"Add "+piece.name+" to bag"} onClick={()=>shopping.add(piece.product_id)}>
                {shopping.items.includes(piece.product_id)?"In bag":"+ Bag"}</button>
              <button data-coach="edit" className="quiet" disabled={changing||locks.includes(piece.product_id)} aria-label={"Replace "+piece.name}
                onClick={()=>{setIndex(i);void change(look.rank,piece.product_id);}}>Replace</button>
            </div>
          </div>
        </article>)}
      </div>
      <div className="look-actions">
        {overflow && <><button className="quiet item-step" aria-label="Previous item" title="Previous item" onClick={()=>setIndex((index+look.items.length-1)%look.items.length)}>&larr;</button>
        <span>{index+1} / {look.items.length}</span>
        <button className="quiet item-step" aria-label="Next item" title="Next item" onClick={()=>setIndex((index+1)%look.items.length)}>&rarr;</button></>}
        {look.items.length>1 && <button data-coach="bag" className="quiet ml-auto" disabled={changing||shopping.disabled||look.items.every(i=>shopping.items.includes(i.product_id))} onClick={()=>shopping.add()}>Add new pieces</button>}
        {locks.length>0 && <span className="caption">Locks apply to manual Studio changes only.</span>}
        <details className="look-note">
          <summary>Styling notes</summary>
        <p>{look.reason}</p>
        {look.items.map(piece=><p key={piece.product_id}>{piece.brand} &middot; {piece.name} &middot; {piece.primary_color} &middot; {piece.material||"Material unknown"}</p>)}
        {result.constraints.budget == null ? "No budget limit" : `${result.constraints.inclusive?"At most":"Under"} ${money(result.constraints.budget)}`} &middot; Stock unverified
        </details>
      </div>
    </> : <div className="empty-look" role="status">
      {result?.reason || "Ask your stylist for a look or choose your preferences below."}
    </div>}
    {changing && <div role="status">Checking alternatives...</div>}
    {message && <div role="status">{message}</div>}
  </section>
  <section aria-label="Virtual try-on" className="preview-panel">
    <h2>Virtual try-on</h2>
    {!open && <div className="preview-rest">
      <svg aria-hidden="true" width="64" height="60" viewBox="0 0 64 60" fill="none" stroke="currentColor" strokeWidth="1.5">
        <path d="M25 15a7 7 0 1 1 10 6q-3 1-3 6L5 43q-4 4 2 5h50q6-1 2-5L32 27"/>
      </svg>
      <h3>See it on you</h3>
      <p>{look?"Use a full-length photo to see how your selection comes together.":"Choose pieces with your stylist or build a look below."}</p>
      {look && <button data-coach="preview" disabled={changing} onClick={()=>setOpen(true)}>Try it on</button>}
    </div>}
    {open && result && look && <TryOn slot={slot} result={result} rank={look.rank} video={video} close={()=>setOpen(false)}/>}
  <div className="photo-tools" ref={setSlot}/></section></>;
}

export function Styling({onResult,prepare}:{onResult:(value:Recommendation|null)=>void;prepare:(text:string)=>boolean}) {
  const [products,setProducts]=useState<Product[]>([]);
  const [loadError,setLoadError]=useState(false);
  const [filter,setFilter]=useState("");
  const [section,setSection]=useState("");
  const [category,setCategory]=useState("");

  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  useEffect(()=>{
    request("/catalog").then(data=>setProducts(data.items)).catch(()=>setLoadError(true));
  },[]);


  async function submit(event:React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const fields = Object.fromEntries(new FormData(event.currentTarget));
    if(prepare(String(fields.prompt)))return;
    setBusy(true);
    setError("");
    // Keep the validated look visible until a replacement is available.
    try {
      const next=await request("/outfits/recommend","POST",{
        prompt:fields.prompt,structure:fields.structure,gender:fields.gender||null,
        inclusive:fields.limit!=="under", shoes:fields.shoes?true:null,
        modest:fields.modest?true:null,budget_aed:fields.amount?Number(fields.amount):null
      });
      if(next.outfits.length)onResult(next);
      else setError(next.reason || "No matching outfit in this collection.");
    } catch(e) { setError(e instanceof Error?e.message:"Could not create a look."); }
    finally { setBusy(false); }
  }
  const visible = products.filter(p=>(!section || p.gender===section) && (!category || p.category===category)
    && [p.product_id,p.name,p.material,p.primary_color,p.retailer,p.brand].join(" ").toLowerCase().includes(filter.toLowerCase().trim()));
  return <section className="collection">
    <small>UAE collection · {products.length} listings</small>
    <h2 className="mt-2">Build a look</h2>
    <p className="text-sm">Prices and sizes may change. Retailer stock is unverified.</p>
    <form onSubmit={submit} className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
      <label className="col-span-full">Styling request
        <input name="prompt" required minLength={3} maxLength={300} defaultValue="Smart casual Dubai outfit"/>
      </label>
      <label>Collection<select name="gender"><option value="">Use profile</option><option value="women">Women</option><option value="men">Men</option></select></label>
      <label>Outfit<select name="structure"><option value="any">Any</option><option value="separates">Separates</option><option value="dress">Dress</option><option value="abaya">Abaya + base</option></select></label>
      <label>Limit<select aria-label="Limit" name="limit"><option>At most</option><option value="under">Under</option></select></label>
      <label>Budget (AED)<input type="number" name="amount" min="1" max="20000" placeholder="Use profile"/></label>
      <label><input type="checkbox" name="shoes"/> Include shoes</label>
      <label><input type="checkbox" name="modest"/> Long sleeves and long bottoms</label>
      <button className="sm:col-span-2" disabled={busy}>{busy?"Finding looks…":"Get outfit recommendation"}</button>
    </form>
    {error && <p role="alert">{error}</p>}
    <details className="mt-6 border-t border-line pt-5">
      <summary className="cursor-pointer font-serif font-medium text-xl">Browse the collection</summary>
      {loadError && <p role="alert">The collection is unavailable. Refresh the page or try again later.</p>}
      <div className="my-4 grid gap-3 sm:grid-cols-3">
        <input aria-label="Search catalog" placeholder="Search name, brand, fabric…" value={filter} onChange={e=>setFilter(e.target.value)}/>
        <select aria-label="Filter section" value={section} onChange={e=>setSection(e.target.value)}><option value="">All sections</option><option value="women">Women</option><option value="men">Men</option></select>
        <select aria-label="Filter category" value={category} onChange={e=>setCategory(e.target.value)}><option value="">All categories</option>
          {Array.from(new Set(products.map(p=>p.category))).sort().map(c=><option key={c}>{c}</option>)}
        </select>
      </div>
      {!visible.length && <p>No matching listings.</p>}
      <Cards items={visible}/>
    </details>
  </section>;
}

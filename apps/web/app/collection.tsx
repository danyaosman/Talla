"use client";

import { useEffect, useState } from "react";
import { request } from "./api";

type Product = {
  product_id:string; category:string; name:string; retailer:string; brand:string;
  primary_color:string; material:string|null; sizes:string[]; gender:string;
  price_minor:number; url:string; verified:string;
};

export type Recommendation = {
  mode:string; status:string; reason?:string; feasible_count:number;
  constraints:{gender:string; budget:number; inclusive:boolean; occasion:string};
  outfits:{rank:number; total_minor:number; reason:string; items:Product[]}[];
};

const money = (value:number) => "AED " + (value/100).toFixed(2);
const palette:Record<string,string> = {
  black:"#292528", white:"#fff", "off white":"#fffbef", navy:"#172f4e",
  "navy blue":"#263652", "dark navy":"#152134", grey:"#a29994", silver:"#c9c7c6",
  beige:"#dfc9ad", brown:"#805542", blue:"#6496be", green:"#507459", charcoal:"#4e5056",
  "pastel yellow":"#f3dd91", chocolate:"#72452c", "dark green":"#214732",
  stone:"#b6aa95", "mid-blue":"#5377a0", "deep blue":"#273e66"
};

function Card({item}:{item:Product}) {
  return <article className="flex min-w-0 flex-col rounded-2xl border border-[#e2d6c6] bg-white p-4">
    <div className="flex items-center justify-between gap-2 text-xs text-[#745a55]">
      <span>{item.brand} · {item.category}</span>
      <span className="shrink-0 font-semibold">{money(item.price_minor)}</span>
    </div>
    <h3 className="my-3 font-serif text-xl leading-tight">{item.name}</h3>
    <div className="flex items-center gap-2 text-sm">
      <span aria-hidden className="inline-block size-4 rounded-full border border-black/20"
        style={{background:palette[item.primary_color.toLowerCase()] || "#ddd"}}/>
      {item.primary_color}
    </div>
    <div className="my-2 text-sm">{item.material || "Material unknown"}</div>
    <div className="mb-4 text-xs">Listed sizes · {item.sizes.join(" / ") || "Unknown"}</div>
    <footer className="mt-auto flex flex-wrap justify-between gap-2 border-t border-[#eee7dd] pt-3 text-xs">
      <span>{item.product_id}</span>
      <a className="underline" href={item.url} target="_blank" rel="noreferrer">{item.retailer} ↗</a>
    </footer>
  </article>;
}

function Cards({items}:{items:Product[]}) {
  return <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-3">
    {items.map(item=><Card key={item.product_id} item={item}/>)}
  </div>;
}

export function Styling({spoken}:{spoken:Recommendation|null}) {
  const [products,setProducts]=useState<Product[]>([]);
  const [loadError,setLoadError]=useState(false);
  const [filter,setFilter]=useState("");
  const [section,setSection]=useState("");
  const [category,setCategory]=useState("");
  const [result,setResult]=useState<Recommendation|null>(null);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  useEffect(()=>{
    request("/catalog").then(data=>setProducts(data.items)).catch(()=>setLoadError(true));
  },[]);
  useEffect(()=>{ if(spoken){setResult(spoken);setError("");} },[spoken]);

  async function submit(event:React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const fields = Object.fromEntries(new FormData(event.currentTarget));
    setBusy(true);
    setError("");
    setResult(null);
    try {
      setResult(await request("/outfits/recommend","POST",{
        prompt:fields.prompt,structure:fields.structure,gender:fields.gender||null,
        inclusive:fields.limit!=="under", shoes:fields.shoes?true:null,
        modest:fields.modest?true:null,budget_aed:fields.amount?Number(fields.amount):null
      }));
    } catch { setError("Could not create a look. Check the budget and try again."); }
    finally { setBusy(false); }
  }
  const visible = products.filter(p=>(!section || p.gender===section) && (!category || p.category===category)
    && [p.product_id,p.name,p.material,p.primary_color,p.retailer,p.brand].join(" ").toLowerCase().includes(filter.toLowerCase().trim()));
  return <section className="collection">
    <small>UAE research snapshot · {products.length} listings</small>
    <h2 className="mt-2">Build a look</h2>
    <p className="text-sm">Prices and sizes reflect the research snapshot. Stock is unverified. Color swatches are illustrative. Product photos and virtual try-on are unavailable.</p>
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
    {result && <div aria-live="polite">
      <p className="text-sm">{result.mode==="mock"?"Local ranking · No AI call":"ADK Style Director"} · {result.constraints.gender} · {result.constraints.inclusive?"At most":"Under"} {money(result.constraints.budget)} · {result.feasible_count} eligible combinations</p>
      {result.reason && <p role="status">{result.reason}</p>}
      {result.outfits.map(o=><div key={o.rank} className="my-6">
        <h3 className="flex justify-between font-serif text-2xl">Look {o.rank}<span>{money(o.total_minor)}</span></h3>
        <p className="text-sm">{o.reason}</p><Cards items={o.items}/>
      </div>)}
    </div>}
    <details className="mt-6 border-t border-[#e2d6c6] pt-5">
      <summary className="cursor-pointer font-serif text-2xl">Browse the collection</summary>
      {loadError && <p role="alert">Catalog unavailable. Check the local API and snapshot files.</p>}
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

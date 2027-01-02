"use client";

import {useEffect,useRef,useState} from "react";
import {Privacy} from "../gate";
import {ProfileFieldsSkeleton} from "../skeleton";
import {Photo} from "../try-on";
import {signOut} from "firebase/auth";
import {request,studioAuth} from "../api";
import {palette} from "../collection";
import {describe,fieldName,labels,title,type Key,type ListKey,type Profile,type ProfileResponse} from "../preferences";

const tabs=["Style DNA","My Fit","My Wardrobe","My Looks","Style Memory","Account & Privacy"] as const;
type Tab=typeof tabs[number];
const icons=[
  undefined,
  "M3 8l5-5 13 13-5 5zM7 12l2-2m1 5 3-3m0 6 2-2",
  "M8 4 2 7l2 5 3-1v10h10V11l3 1 2-5-6-3a4 4 0 0 1-8 0Z",
  "M12 21 3 12C-2 5 7 0 12 7c5-7 14-2 9 5Z",
  "M10 5c0 6 3 8 8 8-6 0-8 3-8 8 0-5-2-8-8-8 6 0 8-2 8-8ZM19 2v6m-3-3h6",
  "M12 2l3 2 4 1 1 4 2 3-2 3-1 4-4 1-3 2-3-2-4-1-1-4-2-3 2-3 1-4 4-1ZM16 12a4 4 0 1 0-8 0 4 4 0 0 0 8 0"
];
function Icon({index}:{index:number}){
  if(index===0)return <img src="/brand/fingerprint.png" width={19} height={19} className="shrink-0" alt=""/>;
  return <svg aria-hidden="true" viewBox="0 0 24 24" width="19" height="19" fill="none" stroke="currentColor" strokeWidth="1.55" strokeLinejoin="round" strokeLinecap="round">
    <path d={index<0?"M16 7a4 4 0 1 0-8 0 4 4 0 0 0 8 0ZM4 22a8 8 0 0 1 16 0":icons[index]}/>
  </svg>;
}
const art=["TALLA-M-002","TALLA-W-003","TALLA-W-009"];
const intro:Record<Tab,string>={
  "Style DNA":"Your style, your way.","My Fit":"Made for your proportions",
  "My Wardrobe":"My Wardrobe","My Looks":"My Looks","Style Memory":"What Talla remembers",
  "Account & Privacy":"Privacy & Data",
};
function errorText(e:unknown){return e instanceof Error?e.message:"Please try again.";}

export default function ProfilePage(){
  const [tab,setTab]=useState<Tab>("Style DNA");
  const [data,setData]=useState<ProfileResponse>();
  const [profile,setProfile]=useState<Profile>();
  const [images,setImages]=useState<Record<string,string>>({});
  const [error,setError]=useState("");
  const [status,setStatus]=useState("");
  const [saving,setSaving]=useState(false);
  const [reset,setReset]=useState(false);
  const pane=useRef<HTMLDivElement>(null);
  useEffect(()=>{
    let active=true;
    request("/profile").then((value:ProfileResponse)=>{
      if(!value.options || !value.categories)throw Error("Restart the updated Studio service, then refresh this page.");
      if(active){setData(value);setProfile(value.profile);}
    }).catch(e=>{if(active)setError(errorText(e));});
    request("/catalog").then(c=>{
      if(active)setImages(Object.fromEntries(c.items.map((p:{product_id:string;image_urls:string[]})=>
        [p.product_id,p.image_urls[0]])));
    }).catch(()=>{/* Style tiles remain selectable without imagery. */});
    return ()=>{active=false;};
  },[]);
  const dirty=JSON.stringify(data?.profile)!==JSON.stringify(profile);
  function navigate(next:Tab){
    setTab(next);setReset(false);setStatus("");
    if(pane.current)pane.current.scrollTop=0;
  }
  function update(patch:Partial<Profile>){
    setProfile(p=>p?{...p,...patch}:p);
    setError("");setStatus("");setReset(false);
  }
  async function save(next:Profile){
    if(!data||saving)return;
    if(next.budget_aed!==null && (!Number.isInteger(next.budget_aed)||next.budget_aed<1||next.budget_aed>20000)){
      setError("Choose a whole AED amount between 1 and 20,000 in Style DNA.");return;
    }
    if(Object.values(next.sizes).some(v=>!/^[a-z0-9][a-z0-9 .+\/-]{0,15}$/i.test(v))){
      setError("Check My Fit. Use a short clothing size such as M or 40.");return;
    }
    setSaving(true);setError("");setStatus("");
    try{
      const {profile:saved}=await request("/profile","PUT",next);
      setData({...data,profile:saved});setProfile(saved);
      setReset(false);setStatus("Saved to Style Memory.");
    }catch(e){setError(errorText(e));}
    finally{setSaving(false);}
  }
  function toggle(key:ListKey,value:string){
    if(!profile)return;
    const values=profile[key];
    const patch:Partial<Profile>={[key]:values.includes(value)?values.filter(x=>x!==value):[...values,value]};
    if(key==="colors"||key==="disliked_colors"){
      const opposite=key==="colors"?"disliked_colors":"colors";
      patch[opposite]=profile[opposite].filter(x=>x!==value);
    }
    update(patch);
  }
  function choices(key:ListKey){
    if(!data||!profile)return null;
    const color=key==="colors"||key==="disliked_colors";
    return <fieldset className="preferences" key={key}>
      <legend>{labels[key]}</legend>
      <div className={key==="styles"?"aesthetics":"pref-options"}>
        {data.options[key].map((v,i)=>{
          const tile=key==="styles"&&i<3;
          const active=profile[key].includes(v);
          return <button key={v} type="button" className={tile?"aesthetic":color?"swatch":"option"}
            title={title(v)} aria-label={title(v)} aria-pressed={active} onClick={()=>toggle(key,v)}>
            {tile && <span className="style-art">{images[art[i]]&&<img src={images[art[i]]} alt=""
              referrerPolicy="no-referrer" onError={e=>{e.currentTarget.hidden=true;}}/>}
              {active&&<span aria-hidden="true">&#10003;</span>}</span>}
            {color?<span style={{background:palette[v]||"var(--secondary)"}}/>:title(v)}
          </button>;
        })}
      </div>
      {color&&<p className="caption">{describe(profile,key)||(key==="colors"?"Choose any colors you love.":"These colors will be excluded.")}</p>}
    </fieldset>;
  }
  function forget(key:string){
    if(!profile)return;
    if(Object.hasOwn(labels,key)){
      update({[key]:Array.isArray(profile[key as Key])?[]:null});
    }else{
      const sizes={...profile.sizes};delete sizes[key];update({sizes});
    }
  }
  const keys=data&&profile?[...Object.keys(labels),...data.categories].filter(k=>describe(profile,k)):[];
  const editable=tab==="Style DNA"||tab==="My Fit"||tab==="Style Memory";
  return <main className="profile-shell">
    <aside className="profile-side">
      <div className="profile-mark"><Icon index={-1}/></div>
      <h1>My profile</h1><p>Your personal style space</p>
      <nav aria-label="Profile sections">
        {tabs.map((t,i)=><button type="button" key={t} aria-current={t===tab?"true":undefined}
          onClick={()=>navigate(t)}><Icon index={i}/>{t}</button>)}
      </nav>
    </aside>
    <form className="profile-form" onSubmit={event=>{event.preventDefault();if(profile&&dirty&&editable)void save(profile);}}>
      <div className="profile-pane" ref={pane} tabIndex={0} aria-label={tab}>
        <h2>{intro[tab]}</h2>
        {tab==="Account & Privacy"&&<>
          <p>Your preferences are linked to your private account. Sign out on shared devices.</p>
          <p>Your confirmed preferences help Talla style future looks. Temporary requests stay separate. To remove your preferences, clear Style Memory before signing out.</p>
          <button className="quiet" type="button" onClick={()=>navigate("Style Memory")}>Manage Style Memory</button>
          <DataControls/>
          <Privacy/>
        </>}
        {tab==="My Wardrobe"&&<p>Wardrobe editing is coming later. You can already tell your stylist what you own during a call.</p>}
        {tab==="My Looks"&&<SavedLooks/>}
        {!data&&!error&&editable&&<ProfileFieldsSkeleton/>}
        {profile&&data&&<fieldset disabled={saving} className="profile-fields">
          {tab==="Style DNA"&&<>
            <p>Choose what feels like you. Every preference is optional.</p>
            {choices("styles")}
            {choices("colors")}
            <div className="profile-grid">
              <label>Usual outfit budget (AED)
                <input type="number" min="1" max="20000" step="1" placeholder="Not set" value={profile.budget_aed??""}
                  onChange={e=>update({budget_aed:e.target.value===""?null:Number(e.target.value)})}/>
              </label>
              <label>Collection<select value={profile.gender||""} onChange={e=>update({gender:(e.target.value||null) as Profile["gender"]})}>
                <option value="">No preference</option><option value="women">Women</option><option value="men">Men</option>
              </select></label>
            </div>
            <p className="caption">A budget or collection you request for one look overrides your usual choice.</p>
            {choices("disliked_colors")}{choices("preferred_materials")}{choices("patterns")}{choices("occasions")}{choices("retailers")}
          </>}
          {tab==="My Fit"&&<>
            <p>Enter the sizes you know. Talla only recommends pieces with a listed match for those sizes.</p>
            {choices("fits")}
            <h3>Clothing sizes</h3>
            <p className="caption">Shirt, trouser, skirt and jeans sizes take priority over general top and bottom sizes.</p>
            <div className="profile-grid">{data.categories.map(c=><label key={c}>{title(c)}
              <input value={profile.sizes[c]||""} maxLength={16} placeholder="Not set"
                onChange={e=>{
                  const sizes={...profile.sizes};
                  if(e.target.value)sizes[c]=e.target.value;else delete sizes[c];
                  update({sizes});
                }}/></label>)}</div>
            <h3>Coverage</h3>
            <p className="caption">Preferred guides ranking. Required excludes pieces with missing or incompatible coverage.</p>
            <div className="profile-grid">{(["sleeves","length"] as const).map(k=><label key={k}>{labels[k]}
              <select value={profile[k]||""} onChange={e=>update({[k]:e.target.value||null})}>
                <option value="">No preference</option><option value="prefer">Preferred</option><option value="require">Required</option>
              </select></label>)}</div>
          </>}
          {tab==="Style Memory"&&<>
            <p>Only choices you confirm are saved. During a call, say "Remember that I like linen" or "Forget my shoe size," then review the change in Studio.</p>
            {dirty&&<p className="caption">Showing your edits. Save to confirm them.</p>}
            {!keys.length&&<p>No preferences selected.</p>}
            {keys.map(key=><div className="memory-line" key={key}>
              <div><h3>{fieldName(key)}</h3><span>{describe(profile,key)}</span></div>
              <button type="button" className="quiet" aria-label={"Edit "+fieldName(key)}
                onClick={()=>navigate(!Object.hasOwn(labels,key)||["fits","sleeves","length"].includes(key)?"My Fit":"Style DNA")}>Edit</button>
              <button type="button" className="quiet" aria-label={"Forget "+fieldName(key)} onClick={()=>forget(key)}>Forget</button>
            </div>)}
            {keys.length>0&&!reset&&<button className="quiet mt-4" type="button" onClick={()=>setReset(true)}>Clear Style Memory</button>}
            {reset&&<div className="memory-line"><span>Clear all saved preferences and unsaved edits?</span>
              <button type="button" onClick={()=>void save({...profile,gender:null,budget_aed:null,sizes:{},colors:[],styles:[],fits:[],preferred_materials:[],retailers:[],disliked_colors:[],patterns:[],occasions:[],sleeves:null,length:null,modest:false})}>Confirm</button>
              <button type="button" className="quiet" onClick={()=>setReset(false)}>Cancel</button>
            </div>}
          </>}
        </fieldset>}
      </div>
      <footer>{error&&<span role="alert">{error}</span>}
        {dirty&&!editable&&<span>Unsaved changes in Style Memory</span>}
        {editable&&<><span role="status">{status||(dirty?"Unsaved changes":"")}</span>
          {dirty&&<button type="button" className="quiet" disabled={saving} onClick={()=>{setProfile(data?.profile);setError("");setReset(false);}}>Discard</button>}
          <button type="submit" disabled={!dirty||saving}>{saving?"Saving...":"Save preferences"}</button></>}
      </footer>
    </form>
  </main>;
}

type SavedLook={id:string;names:string[];parts:number};

function SavedLooks(){
  const [items,setItems]=useState<SavedLook[]>([]);
  const [message,setMessage]=useState("Loading saved looks...");
  const [open,setOpen]=useState("");
  useEffect(()=>{
    let active=true;
    request("/looks").then((rows:SavedLook[])=>{
      if(active){setItems(rows.reverse());setMessage("");}
    }).catch(()=>{if(active)setMessage("Could not load saved looks. Reopen My Looks to retry.");});
    return ()=>{active=false;};
  },[]);
  return <>
    {message?<p role="status">{message}</p>:!items.length&&<p>Save an outfit or try-on in Studio to see it here.</p>}
    {items.map(item=><div className="my-3 rounded-xl border border-line p-3" key={item.id}>
      <p>{item.parts?"Try-on":"Outfit"} &middot; {item.names.join(", ")}</p>
      {item.parts>0&&<button type="button" className="quiet" aria-expanded={open===item.id}
        onClick={()=>setOpen(open===item.id?"":item.id)}>{open===item.id?"Hide":"View"} try-on</button>}
      <button type="button" className="quiet" onClick={async()=>{
        if(!window.confirm("Delete this saved item?"))return;
        try{
          await request("/looks/"+item.id,"DELETE");
          setItems(rows=>rows.filter(row=>row.id!==item.id));setMessage("");
        }catch{setMessage("Could not verify deletion. Reopen My Looks to check.");}
      }}>Delete {item.parts?"try-on":"outfit"}</button>
      {open===item.id&&<Photo saved id={item.id} alt="Saved virtual try-on"/>}
    </div>)}
  </>;
}

function DataControls(){
  const [error,setError]=useState("");
  const [busy,setBusy]=useState(false);
  async function remove(account:boolean){
    if(!window.confirm(account?
      "Permanently delete your account, preferences, saved looks and bag? Shopify records and downloads remain.":
      "Delete your profile preferences, clear memory and end the styling session? Saved looks and bag will remain."))return;
    setBusy(true);
    try{
      const auth=studioAuth(), uid=auth.currentUser?.uid;
      await request(account?"/account":"/profile","DELETE");
      if(account){
        try{localStorage.removeItem("talla:privacy:"+uid);localStorage.removeItem("talla:coach:v1:"+uid);}catch{}
        await signOut(auth);
      }else location.reload();
    }catch(e){setError(e instanceof Error?e.message:"Check deletion status before retrying.");setBusy(false);}
  }
  return <>
    <details><summary>Saved outfits &amp; try-ons</summary><SavedLooks/></details>
    <p>Deleting profile data clears Style Memory and ends your session. Your saved looks and bag remain.</p>
    <button className="quiet" type="button" disabled={busy} onClick={()=>void remove(false)}>Delete profile data</button>
    <button className="quiet" type="button" disabled={busy} onClick={()=>void remove(true)}>Delete account &amp; data</button>
    {error&&<p role="alert">{error}</p>}
  </>;
}

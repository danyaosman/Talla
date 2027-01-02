"use client";

import {useEffect, useLayoutEffect, useRef, useState} from "react";
import {createPortal} from "react-dom";
import {studioAuth} from "./api";

const examples = [
  "Dubai dinner outfit with shoes under AED 500.",
  "Smart casual work outfit under AED 400.",
  "Match my black trousers with a top and shoes.",
  "A modest evening look under AED 600.",
];

const hints = {
  start: ["Start your styling session", "Tap to speak with Talla."],
  talk: ["Try saying", ""],
  edit: ["Make it yours", "Ask Talla to change a colour, replace an item or show another look."],
  preview: ["See how it looks on you", "Capture or upload a photo to preview your outfit."],
  bag: ["Love this look?", "Ask Talla to add it to your shopping bag."],
};
type Hint = keyof typeof hints;
type Target = {hint:Hint; element:HTMLElement};
const targets: Record<Hint,string> = {
  start: '.control.phone[aria-label="Start call"]:enabled',
  talk: ".transcript",
  edit: '[data-coach="edit"]:enabled',
  preview: '[data-coach="preview"]:enabled',
  bag: '[data-coach="bag"]:enabled',
};

function position(card:HTMLElement, anchor:HTMLElement, hint:Hint) {
  const viewport = window.visualViewport;
  const left = viewport?.offsetLeft ?? 0;
  const top = viewport?.offsetTop ?? 0;
  const right = left + Math.min(viewport?.width ?? innerWidth, document.documentElement.clientWidth, document.body.clientWidth);
  const bottom = top + (viewport?.height ?? innerHeight);
  const ceiling = Math.max(top, document.querySelector("header")?.getBoundingClientRect().bottom ?? 0);
  const box = anchor.getBoundingClientRect();
  const center = box.left + box.width/2;
  if (!box.width || center < left || center > right || box.bottom <= ceiling || (box.top >= bottom && hint!=="talk")) return false;
  card.style.maxWidth = Math.max(0,right-left-24)+"px";
  const {offsetWidth:w,offsetHeight:h} = card;
  const preferred = center-w/2;
  const x = Math.max(left+12, Math.min(preferred,right-w-12));
  const controls = document.querySelector(".controls")!.getBoundingClientRect();
  const above = hint==="talk" ? controls.top : box.top;
  const below = box.bottom;
  const placements = [
    {y:above-h-14, side:"bottom"},
    {y:below+14, side:"top"}
  ];
  const panel = document.querySelector(".call-panel")!.getBoundingClientRect();
  if (hint==="talk") {
    placements.reverse();
    // Keep the live transcript readable on phones.
    if (innerWidth>=768) placements.unshift({y:panel.bottom+10,side:"top"});
  }
  if (hint==="start") placements.push({y:panel.bottom+12,side:"top"});
  // Keep the product name, price and actions readable on short selection panels.
  if (hint==="edit") {
    const actions=anchor.closest(".outfit-panel")?.querySelector(".look-actions");
    if(actions && actions.getBoundingClientRect().bottom<bottom-12-h){
      placements.unshift({y:actions.getBoundingClientRect().bottom+12,side:"top"});
    }
  }
  const protectedAreas = document.querySelectorAll(".control,.call-info,.call-status,.outfit-panel button,.preview-panel button,.look-note summary");
  for (const {y,side} of placements) {
    if (y<ceiling+8 || y+h>bottom-10) continue;
    if (Array.from(protectedAreas).some(el=>{
      const r=el.getBoundingClientRect();
      return r.width && r.left<x+w && r.right>x && r.bottom>y && r.top<y+h;
    })) continue;
    card.style.left=x+"px";
    card.style.top=y+"px";
    card.dataset.side=side;
    card.style.setProperty("--tip",Math.min(w-18,Math.max(18,center-x))+"px");
    return true;
  }
  return false;
}

function Coach({target, dismiss}:{target:Target;dismiss:()=>void}) {
  const {hint,element}=target;
  const ref=useRef<HTMLDivElement>(null);
  const [index,cycle]=useState(0);
  const closing=useRef<number|null>(null);
  useEffect(()=>()=>{if(closing.current!==null)window.clearTimeout(closing.current)},[]);
  function close(){
    if(closing.current!==null)return;
    if(window.matchMedia("(prefers-reduced-motion: reduce)").matches)return dismiss();
    ref.current!.dataset.closing="true";
    closing.current=window.setTimeout(dismiss,150);
  }
  useLayoutEffect(()=>{
    const card=ref.current!;
    function place(){
      card.dataset.shown=String(element.isConnected && position(card,element,hint));
    }
    function escape(event:KeyboardEvent){
      if(event.key==="Escape" && card.dataset.shown==="true" && !event.defaultPrevented) close();
    }
    const observer=new ResizeObserver(place);
    for(const node of [card,element,...document.querySelectorAll(".studio-pair,header,.call-panel")])observer.observe(node);
    place();
    window.addEventListener("scroll",place,true);
    window.addEventListener("resize",place);
    window.visualViewport?.addEventListener("resize",place);
    window.visualViewport?.addEventListener("scroll",place);
    window.addEventListener("keydown",escape);
    return ()=>{
      observer.disconnect();
      window.removeEventListener("scroll",place,true);
      window.removeEventListener("resize",place);
      window.visualViewport?.removeEventListener("resize",place);
      window.visualViewport?.removeEventListener("scroll",place);
      window.removeEventListener("keydown",escape);
    };
  },[element,hint,dismiss]);
  const [title,body]=hints[hint];
  return <div ref={ref} className="studio-coach" data-hint={hint} role="region" aria-label={title}>
    <button type="button" className="coach-close" aria-label="Dismiss hint" onClick={close}>&times;</button>
    <div aria-live="polite" aria-atomic="true">
      <h2>{title}</h2>
      {hint==="talk" && <p className="coach-example">&ldquo;{examples[index]}&rdquo;</p>}
      {body && <p>{body}</p>}
    </div>
    {hint==="talk" && <button type="button" aria-label="Next example" className="coach-next" onClick={()=>cycle((index+1)%examples.length)}>
      Next <span aria-hidden="true">&rarr;</span>
    </button>}
  </div>;
}

export default function StudioOnboarding({busy,look,added}:{busy:boolean;look:string;added:boolean}){
  const [root,setRoot]=useState<HTMLElement|null>(null);
  const [target,setTarget]=useState<Target|null>(null);
  const completed=useRef(new Set<Hint>());
  const key=useRef("");
  const previous=useRef("");
  const [revision,refresh]=useState(0);

  function complete(...ids:Hint[]){
    if(ids.every(id=>completed.current.has(id)))return;
    ids.forEach(id=>completed.current.add(id));
    try { localStorage.setItem(key.current,JSON.stringify([...completed.current])); } catch { /* In-memory only. */ }
  }

  useEffect(()=>{
    const user=studioAuth().currentUser;
    if(!user)return;
    key.current="talla:coach:v1:"+user.uid;
    try {
      const saved:unknown=JSON.parse(localStorage.getItem(key.current) || "[]");
      if(Array.isArray(saved))completed.current=new Set(saved.filter(id=>Object.hasOwn(hints,id)));
    } catch { /* Storage may be blocked or malformed. */ }
    const node=document.createElement("div");
    node.id="studio-coach-root";
    document.body.appendChild(node);
    setRoot(node);
    return ()=>node.remove();
  },[]);

  useLayoutEffect(()=>{
    if(!root)return;
    if(busy)complete("start");
    if(look)complete("start","talk");
    if(look && previous.current && previous.current!==look)complete("edit");
    previous.current=look;
    if(added)complete("bag");
    function update(){
      if(document.querySelector(".preview-panel .reference,.preview-panel .tryon"))complete("preview");
      const blocked=document.querySelector("dialog[open],.bag,.bag-preview,.memory-review,.preview-panel .reference,.preview-panel .creating");
      const options:Hint[]=look?["edit","preview","bag"]:["start","talk"];
      if(!blocked)for(const hint of options){
        if(completed.current.has(hint))continue;
        const element=Array.from(document.querySelectorAll<HTMLElement>(targets[hint])).find(el=>{
          const strip=el.closest(".look-strip")?.getBoundingClientRect();
          const box=el.getBoundingClientRect();
          return box.width && (!strip || (box.left>=strip.left && box.right<=strip.right));
        });
        if(element){
          setTarget(old=>old?.hint===hint && old.element===element ? old : {hint,element});
          return;
        }
      }
      setTarget(null);
    }
    update();
    const observer=new MutationObserver(update);
    observer.observe(document.querySelector(".studio")!,{subtree:true,childList:true,attributes:true,attributeFilter:["open","disabled","class"]});
    observer.observe(document.querySelector("header")!,{subtree:true,childList:true,attributes:true,attributeFilter:["open"]});
    const strip=document.querySelector(".look-strip");
    strip?.addEventListener("scroll",update);
    window.addEventListener("resize",update);
    return ()=>{observer.disconnect();strip?.removeEventListener("scroll",update);window.removeEventListener("resize",update)};
  },[root,busy,look,added,revision]);

  if(!root || !target)return null;
  return createPortal(<Coach key={target.hint} target={target} dismiss={()=>{
    complete(target.hint);
    refresh(n=>n+1);
  }}/>,root);
}

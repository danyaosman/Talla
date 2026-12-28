export const labels={
  styles:"Fashion aesthetics",colors:"Favorite colors",disliked_colors:"Colors to avoid",
  preferred_materials:"Materials",patterns:"Patterns",occasions:"Occasions",
  retailers:"Preferred retailers",fits:"Preferred fit",
  budget_aed:"Usual outfit budget",gender:"Collection",sleeves:"Long sleeves",length:"Long bottoms & dresses",
};
export type ListKey="styles"|"colors"|"disliked_colors"|"preferred_materials"|"patterns"|"occasions"|"retailers"|"fits";
export type Key=keyof typeof labels;
export type Profile=Record<ListKey,string[]> & {
  revision:number; gender:"men"|"women"|null; budget_aed:number|null; modest:boolean;
  sizes:Record<string,string>; sleeves:"prefer"|"require"|null;length:"prefer"|"require"|null;
};
export type ProfileResponse={profile:Profile;options:Record<ListKey,string[]>;categories:string[]};
export type Proposal={action:"remember"|"update"|"forget";field:string;before:Profile;after:Profile};
export const title=(s:string)=>s.charAt(0).toUpperCase()+s.slice(1);
export const fieldName=(key:string)=>Object.hasOwn(labels,key)?labels[key as Key]:title(key)+" size";
export function describe(p:Profile,key:string){
  const value=Object.hasOwn(labels,key)?p[key as Key]:p.sizes[key];
  if(Array.isArray(value))return value.map(title).join(", ");
  if(!value)return "";
  if(key==="budget_aed")return "AED "+value;
  if(key==="sleeves"||key==="length")return value==="prefer"?"Preferred":"Required";
  return title(String(value));
}

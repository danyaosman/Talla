"use client";
import { initializeApp, getApps } from "firebase/app";
import { signOut, connectAuthEmulator, initializeAuth, indexedDBLocalPersistence, getAuth } from "firebase/auth";

const mode=process.env.NEXT_PUBLIC_TALLA_AUTH_MODE || "emulator";
const hosted=mode==="production";
const origin=hosted ? process.env.NEXT_PUBLIC_TALLA_API_ORIGIN : "http://127.0.0.1:8015";
export const api=origin+"/v1";

export function studioAuth() {
  const config=hosted ? {
    projectId:process.env.NEXT_PUBLIC_FIREBASE_PROJECT_ID,
    apiKey:process.env.NEXT_PUBLIC_FIREBASE_API_KEY,
    appId:process.env.NEXT_PUBLIC_FIREBASE_APP_ID,
    authDomain:process.env.NEXT_PUBLIC_FIREBASE_AUTH_DOMAIN
  } : {projectId:"demo-talla",apiKey:"demo-only"};
  if(hosted ? location.protocol!=="https:" || !origin || !/^https:\/\/[a-z0-9-]+(?:[.][a-z0-9-]+)+$/.test(origin)
    || Object.values(config).some(value=>!value) || config.projectId?.startsWith("demo-")
    : mode!=="emulator" || location.hostname!=="127.0.0.1") throw Error("Invalid authentication configuration");
  if(getApps().length)return getAuth();
  const auth=initializeAuth(initializeApp(config),{persistence:indexedDBLocalPersistence});
  if(!hosted)connectAuthEmulator(auth,"http://127.0.0.1:9099",{disableWarnings:true});
  return auth;
}

export async function accessToken(refresh=false){
  const auth=studioAuth(), user=auth.currentUser;
  if(!user)throw Error("Sign in again");
  try{
    const token=await user.getIdToken(refresh);
    if(auth.currentUser!==user)throw Error();
    return token;
  }catch{
    if(auth.currentUser===user)await signOut(auth);
    throw Error("Sign in again");
  }
}

export async function privateRequest(path:string,method="GET",body?:unknown,uploadConsent?:string) {
  const user=studioAuth().currentUser;
  const token = await accessToken();
  if (!token) throw Error("Sign in again");
  const response = await fetch(api + path, {
    method, redirect:"error", cache: "no-store",
    headers: {Authorization: "Bearer " + token,
      ...(uploadConsent?{"Upload-Consent-Id":uploadConsent}:{"Content-Type":"application/json"}),
      "Idempotency-Key": crypto.randomUUID()},
    body: body instanceof FormData ? body : body === undefined ? undefined : JSON.stringify(body)
  }).catch((error:unknown)=>{
    if(error instanceof TypeError)throw new TypeError(path==="/shopping/confirm"
      ?"We lost the connection. Check order status before trying again."
      :"We could not reach the Studio. Check your connection and refresh.");
    throw error;
  });
  if(studioAuth().currentUser!==user)throw Error("Sign in again");
  if(response.status===401){
    await signOut(studioAuth());
    throw Error("Sign in again");
  }
  if (!response.ok) {
    const error=await response.json().catch(()=>null);
    const message=error?.safeMessage;
    const help:Record<string,string>={
      "Director failed or returned an invalid selection":"I couldn't put this selection together. Try a different piece or budget.",
      "Invalid preview response.":"The preview could not be verified. Check its status before trying again.",
      "Session expired.":"Your session ended. Start a new styling session to continue.",
      "Gemini preview unavailable.":"Try-on is unavailable right now. Keep your selection and try again later.",
      "Shopify rejected the query. Check app permissions and API version.":"Shopify declined this request. Ask the store owner to check app permissions and API version."
    };
    throw Error(help[message] || message || "We couldn't finish that request. Refresh the Studio and check your selection.");
  }
  return response;
}

export async function request(path: string, method = "GET", body?: unknown) {
  const response=await privateRequest(path,method,body);
  return response.status === 204 ? null : response.json();
}

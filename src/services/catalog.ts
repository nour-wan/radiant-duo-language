import { categories, industries, products } from "@/data/catalog";
import type { Inquiry } from "@/types/catalog";
const apiUrl=import.meta.env["VITE_API_URL"];
export async function getProducts():Promise<import("@/types/catalog").Product[]>{ if(apiUrl){const r=await fetch(`${apiUrl}/products`);if(r.ok)return r.json() as Promise<import("@/types/catalog").Product[]>} return products }
export async function getProductBySlug(slug:string){return (await getProducts()).find((p:any)=>p.slug===slug)}
export async function getCategories(){return categories}
export async function getIndustries(){return industries}
// Contact / quote form → the company API, which saves it, emails info@alasfoodstuff.com and alerts the admin app.
const inquiryUrl=import.meta.env["VITE_INQUIRY_URL"]||"https://api.alasfoodstuff.com/api/v1/site/inquiries/";
export async function submitInquiry(data:Inquiry){const r=await fetch(inquiryUrl,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(data)});if(!r.ok)throw new Error(r.status===429?"rate":"failed");return {ok:true}}

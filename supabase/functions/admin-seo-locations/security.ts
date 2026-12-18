import { z } from "npm:zod@4.4.3";

export async function verifySeoToken(req: Request, password: string | undefined, allowedEmails: Set<string>): Promise<boolean> {
  const token = req.headers.get("x-admin-token") || "";
  const email = (req.headers.get("x-admin-email") || "").trim().toLowerCase();
  if (!password || !token || !allowedEmails.has(email)) return false;
  const encoder = new TextEncoder();
  const key = await crypto.subtle.importKey("raw", encoder.encode(password),
    { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  const signature = await crypto.subtle.sign("HMAC", key, encoder.encode(`admin-session:${email}`));
  return token === btoa(String.fromCharCode(...new Uint8Array(signature)));
}

const editableFields = {
  slug: z.string().trim().min(1).max(200).regex(/^[a-z0-9]+(?:-[a-z0-9]+)*$/),
  location_name: z.string().trim().min(1).max(300),
  h1: z.string().trim().min(1).max(500),
  seo_title: z.string().trim().min(1).max(500),
  seo_description: z.string().max(2000),
  keywords: z.string().max(2000),
  page_type: z.enum(["district", "static"]),
  route_path: z.string().max(500).regex(/^\/(?!\/)[^\\\u0000-\u001f]*$/).nullable(),
  intro_text: z.string().max(20000),
  seo_text: z.string().max(100000),
  is_active: z.boolean(),
  sort_order: z.number().int().min(-100000).max(100000),
};

// The current editor sends these read-only fields back; accept but never write them.
const readOnlyFields = { id: z.string().optional(), created_at: z.string().optional(), updated_at: z.string().optional() };
const createPayload = z.object({ ...editableFields, ...readOnlyFields }).strict();
const updatePayload = z.object({ ...editableFields, ...readOnlyFields }).partial().strict();
export const seoActionSchema = z.discriminatedUnion("action", [
  z.object({ action: z.literal("create"), data: createPayload }).strict(),
  z.object({ action: z.literal("update"), id: z.string().uuid(), data: updatePayload }).strict(),
  z.object({ action: z.literal("delete"), id: z.string().uuid() }).strict(),
]);

export function editableSeoData(payload: Record<string, unknown>): Record<string, unknown> {
  return Object.fromEntries(Object.keys(editableFields)
    .filter((key) => Object.prototype.hasOwnProperty.call(payload, key))
    .map((key) => [key, payload[key]]));
}
import { createClient } from "https://esm.sh/@supabase/supabase-js@2.49.1";
import { corsHeaders } from "https://esm.sh/@supabase/supabase-js@2.95.0/cors";
import { verifySeoToken, seoActionSchema, editableSeoData } from "./security.ts";

const SUPABASE_URL = Deno.env.get("SUPABASE_URL")!;
const SERVICE_ROLE_KEY = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!;
const ADMIN_PASSWORD = Deno.env.get("ADMIN_PASSWORD");
const ALLOWED_EMAILS = new Set(
  (Deno.env.get("ADMIN_EMAILS") || "suvorovalud@yandex.ru,info@tyumen.info")
    .split(",")
    .map((e) => e.trim().toLowerCase())
);

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") {
    return new Response("ok", { headers: { ...corsHeaders, "Access-Control-Allow-Headers": `${corsHeaders["Access-Control-Allow-Headers"]}, x-admin-token, x-admin-email` } });
  }

  if (!(await verifySeoToken(req, ADMIN_PASSWORD, ALLOWED_EMAILS))) {
    return new Response(JSON.stringify({ error: "Unauthorized" }), {
      status: 401,
      headers: { ...corsHeaders, "Content-Type": "application/json" },
    });
  }

  const supabase = createClient(SUPABASE_URL, SERVICE_ROLE_KEY);

  try {
    if (req.method === "GET") {
      const { data, error } = await supabase
        .from("seo_locations")
        .select("*")
        .order("sort_order");
      if (error) throw error;
      return new Response(JSON.stringify(data), {
        headers: { ...corsHeaders, "Content-Type": "application/json" },
      });
    }

    if (req.method === "POST") {
      const parsed = seoActionSchema.safeParse(await req.json().catch(() => null));
      if (!parsed.success) {
        return new Response(JSON.stringify({ error: "Некорректные поля SEO-страницы" }), {
          status: 400, headers: { ...corsHeaders, "Content-Type": "application/json" },
        });
      }
      const body = parsed.data;
      if (body.action === "create") {
        const payload = body.data;
        const { error } = await supabase.from("seo_locations").insert({
          slug: payload.slug,
          location_name: payload.location_name,
          h1: payload.h1,
          seo_title: payload.seo_title,
          seo_description: payload.seo_description || "",
          keywords: payload.keywords || "",
          page_type: payload.page_type || "district",
          route_path: payload.route_path || null,
          intro_text: payload.intro_text || "",
          seo_text: payload.seo_text || "",
          is_active: payload.is_active ?? true,
          sort_order: payload.sort_order ?? 0,
        });
        if (error) throw error;
        return new Response(JSON.stringify({ ok: true }), {
          headers: { ...corsHeaders, "Content-Type": "application/json" },
        });
      }

      if (body.action === "update") {
        const updateData = { ...editableSeoData(body.data), updated_at: new Date().toISOString() };
        const { error } = await supabase.from("seo_locations").update(updateData).eq("id", body.id);
        if (error) throw error;
        return new Response(JSON.stringify({ ok: true }), {
          headers: { ...corsHeaders, "Content-Type": "application/json" },
        });
      }

      if (body.action === "delete") {
        const { error } = await supabase.from("seo_locations").delete().eq("id", body.id);
        if (error) throw error;
        return new Response(JSON.stringify({ ok: true }), {
          headers: { ...corsHeaders, "Content-Type": "application/json" },
        });
      }

      return new Response(JSON.stringify({ error: "Unknown action" }), {
        status: 400,
        headers: { ...corsHeaders, "Content-Type": "application/json" },
      });
    }

    return new Response(JSON.stringify({ error: "Method not allowed" }), {
      status: 405,
      headers: { ...corsHeaders, "Content-Type": "application/json" },
    });
  } catch (e: any) {
    return new Response(JSON.stringify({ error: e.message }), {
      status: 500,
      headers: { ...corsHeaders, "Content-Type": "application/json" },
    });
  }
});

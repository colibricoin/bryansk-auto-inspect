import { describe, expect, it } from "vitest";
import { execFileSync } from "node:child_process";
import { pathToFileURL } from "node:url";
import { resolve } from "node:path";
import { csvCell } from "@/lib/csv";

function denoCheck(script: string) {
  execFileSync("deno", ["eval", "--node-modules-dir=none", script], {
    encoding: "utf8", stdio: "pipe", timeout: 30000,
  });
}
const securityUrl = pathToFileURL(resolve("supabase/functions/admin-seo-locations/security.ts")).href;
const htmlUrl = pathToFileURL(resolve("supabase/functions/send-notification/html.ts")).href;

describe("spreadsheet export", () => {
  it.each(["=HYPERLINK(\"https://bad.example\")", "+123456", "-1+1", "@SUM(1)", "  =1+1", "\t=1+1", "\nformula"])("neutralizes %s", (value) => {
    expect(csvCell(value).startsWith('"\'')).toBe(true);
  });
  it("preserves normal text and escapes embedded quotes", () => {
    expect(csvCell('Иван, "клиент"')).toBe('"Иван, ""клиент"""');
  });
});

describe("notification HTML", () => {
  it("renders submitted markup as text, not links or HTML", () => {
    denoCheck(`import { escapeEmailHtml } from ${JSON.stringify(htmlUrl)};
      const escaped = escapeEmailHtml('<a href="https://bad.example">Click & go</a>');
      if (escaped.includes('<a') || !escaped.includes('&lt;a') || !escaped.includes('&amp;')) throw Error('HTML injection');
      if (escapeEmailHtml("'\\\"") !== '&#39;&quot;') throw Error('attribute escape failed');`);
  });
});

describe("SEO administration", () => {
  it("accepts only the existing login HMAC for allowed administrators", () => {
    denoCheck(`import { verifySeoToken } from ${JSON.stringify(securityUrl)};
      const password='test-only-password', email='info@tyumen.info', allowed=new Set([email]);
      const enc=new TextEncoder();
      const key=await crypto.subtle.importKey('raw',enc.encode(password),{name:'HMAC',hash:'SHA-256'},false,['sign']);
      const sig=await crypto.subtle.sign('HMAC',key,enc.encode('admin-session:'+email));
      const token=btoa(String.fromCharCode(...new Uint8Array(sig)));
      const req=(e:string,t:string)=>new Request('http://localhost',{headers:{'x-admin-email':e,'x-admin-token':t}});
      if (!(await verifySeoToken(req(email,token),password,allowed))) throw Error('valid token rejected');
      for (const [e,t,p] of [[email,token,undefined],['other@example.org',token,password],[email,'admin123',password],[email,'',password]]) {
        if (await verifySeoToken(req(e!,t!),p,allowed)) throw Error('unauthorized caller accepted');
      }
      const hex=Array.from(enc.encode(email+':'+password)).map(x=>x.toString(16).padStart(2,'0')).join('');
      if (await verifySeoToken(req(email,hex),password,allowed)) throw Error('legacy secret encoding accepted');`);
  });
  it("rejects unexpected update fields and excludes immutable fields", () => {
    denoCheck(`import { seoActionSchema, editableSeoData } from ${JSON.stringify(securityUrl)};
      const id='10342589-5aff-4261-a48b-24a0081c4a7c';
      if(seoActionSchema.safeParse({action:'update',id,data:{owner_id:id}}).success) throw Error('unexpected field accepted');
      const parsed=seoActionSchema.parse({action:'update',id,data:{is_active:false,id,created_at:'old',updated_at:'fake'}});
      if(parsed.action!=='update') throw Error('wrong action');
      const output=editableSeoData(parsed.data);
      if(Object.keys(output).join(',')!=='is_active'||output.is_active!==false) throw Error('immutable fields written');
      if(seoActionSchema.safeParse({action:'delete',id:'not-a-uuid'}).success) throw Error('invalid id');`);
  });
  it("accepts existing editor data and active-state toggles", () => {
    denoCheck(`import { seoActionSchema } from ${JSON.stringify(securityUrl)};
      const payload={id:'',slug:'test-district',location_name:'Брянск',h1:'Техосмотр',seo_title:'Техосмотр Брянск',seo_description:'',keywords:'',page_type:'district',route_path:null,intro_text:'',seo_text:'',is_active:true,sort_order:1};
      if(!seoActionSchema.safeParse({action:'create',data:payload}).success) throw Error('editor data rejected');
      if(!seoActionSchema.safeParse({action:'update',id:'10342589-5aff-4261-a48b-24a0081c4a7c',data:{is_active:false}}).success) throw Error('toggle rejected');`);
  });
});
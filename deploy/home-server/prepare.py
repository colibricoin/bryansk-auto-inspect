#!/usr/bin/env python3
"""Prepare an isolated home installation; never modifies the running Cloud app."""
import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
import tempfile
from urllib.parse import urlparse

UPSTREAM_REVISION = "ac671e0049f7c58830ea71379733cf64b151bf9c"
OLD_ORIGIN = "https://bryansk-auto-inspect.lovable.app"
EXCLUDED = {".git", "node_modules", "dist", ".oj-cache", ".env", ".lovable", "server", "backups", "__pycache__"}


def validate_url(value):
    parsed = urlparse(value)
    if (parsed.scheme not in ("http", "https") or not parsed.hostname
            or parsed.username or parsed.password or parsed.query or parsed.fragment
            or parsed.path not in ("", "/")):
        raise ValueError("Укажи полный адрес сайта без пути, логина, пароля и параметров.")
    return value.rstrip("/")


def ignore_source(_directory, names):
    return [name for name in names if name in EXCLUDED or name.startswith(".env.")
            or name.endswith((".tsbuildinfo", ".sql", ".zip", ".tar.gz"))]


def extract_docker(archive, destination):
    prefix = f"supabase-{UPSTREAM_REVISION}/docker/"
    with tarfile.open(archive, "r|gz") as bundle:
        for member in bundle:
            if not member.name.startswith(prefix):
                continue
            relative = Path(member.name[len(prefix):])
            if relative.is_absolute() or ".." in relative.parts or member.issym() or member.islnk():
                raise ValueError("Небезопасный путь в архиве комплекта базы.")
            target = destination / relative
            if member.isdir():
                target.mkdir(parents=True, exist_ok=True)
            elif member.isfile():
                target.parent.mkdir(parents=True, exist_ok=True)
                with bundle.extractfile(member) as source, target.open("wb") as output:
                    shutil.copyfileobj(source, output)
                target.chmod(member.mode & 0o777)
    if not (destination / "docker-compose.yml").exists():
        raise ValueError("В архиве отсутствует конфигурация базы.")


def portable_seo_auth(source):
    """Match the existing login HMAC rather than the old incompatible hex check."""
    if 'import { verifySeoToken, seoActionSchema, editableSeoData } from "./security.ts"' in source:
        return source
    start = source.index("function verifyToken(req: Request): boolean {")
    end = source.index("\nDeno.serve", start)
    replacement = '''async function verifyToken(req: Request): Promise<boolean> {
  const token = req.headers.get("x-admin-token") || "";
  const email = (req.headers.get("x-admin-email") || "").trim().toLowerCase();
  if (!ADMIN_PASSWORD || !ALLOWED_EMAILS.has(email) || !token) return false;
  const encoder = new TextEncoder();
  const key = await crypto.subtle.importKey("raw", encoder.encode(ADMIN_PASSWORD),
    { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  const signature = await crypto.subtle.sign("HMAC", key, encoder.encode(`admin-session:${email}`));
  const expected = btoa(String.fromCharCode(...new Uint8Array(signature)));
  return token === expected;
}
'''
    source = source[:start] + replacement + source[end:]
    source = source.replace('if (!verifyToken(req))', 'if (!(await verifyToken(req)))')
    source = source.replace('Deno.env.get("ADMIN_PASSWORD") || "admin123"', 'Deno.env.get("ADMIN_PASSWORD") || ""')
    return source


def update_environment(path, updates):
    lines = path.read_text().splitlines()
    remaining = dict(updates)
    for i, line in enumerate(lines):
        key = line.split("=", 1)[0]
        if key in remaining:
            lines[i] = f"{key}={remaining.pop(key)}"
    lines.extend(f"{key}={value}" for key, value in remaining.items())
    path.write_text("\n".join(lines) + "\n")
    path.chmod(0o600)


def prepare(source, output, site_url, bind_ip, upstream_archive=None):
    source, output = source.resolve(), output.resolve()
    site_url = validate_url(site_url)
    if output == source or source in output.parents:
        raise ValueError("Каталог установки должен быть вне каталога исходников.")
    if output.exists():
        raise ValueError("Каталог установки уже существует. Повторная подготовка запрещена, чтобы не затереть базу и ключи.")
    output.mkdir(parents=True, mode=0o700)
    app, server = output / "app", output / "server"
    shutil.copytree(source, app, ignore=ignore_source)
    # Local deployment copies only: do not change the current project's URLs.
    for path in [app / "index.html", *(app / "src").rglob("*.tsx"),
                 *(app / "src").rglob("*.ts"), app / "public/robots.txt", app / "public/sitemap.xml"]:
        if path.is_file() and "integrations/supabase" not in str(path):
            text = path.read_text()
            changed = text.replace(OLD_ORIGIN, site_url)
            if changed != text:
                path.write_text(changed)
    shutil.copyfile(source / "deploy/home-server/.dockerignore.template", app / ".dockerignore")
    server.mkdir()
    if upstream_archive:
        extract_docker(upstream_archive, server)
    else:
        with tempfile.TemporaryDirectory() as temp:
            archive = Path(temp) / "upstream.tar.gz"
            subprocess.run(["curl", "--fail", "--location", "--retry", "3",
                            f"https://codeload.github.com/supabase/supabase/tar.gz/{UPSTREAM_REVISION}",
                            "--output", str(archive)], check=True)
            extract_docker(archive, server)
    shutil.copyfile(server / ".env.example", server / ".env")
    # The official utility generates real home-server keys, with its output suppressed.
    subprocess.run(["sh", "utils/generate-keys.sh", "--update-env"], cwd=server,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    (server / ".env.old").unlink(missing_ok=True)
    admin_source = (source / "supabase/functions/admin-auth/index.ts").read_text()
    allowed = re.search(r"const ALLOWED_ADMIN_EMAILS = new Set\(\[([\s\S]*?)\]\)", admin_source)
    if not allowed:
        raise ValueError("Не удалось сохранить список разрешённых администраторов.")
    emails = re.findall(r'"([^"\n]+)"', allowed.group(1))
    # Generate a password locally, not a copy of any Cloud secret.
    password = subprocess.check_output(["openssl", "rand", "-hex", "24"], text=True).strip()
    update_environment(server / ".env", {
        "COMPOSE_FILE": "docker-compose.yml:compose.home.yml",
        "SUPABASE_PUBLIC_URL": site_url,
        "API_EXTERNAL_URL": site_url + "/api/auth/v1",
        "SITE_URL": site_url,
        "DISABLE_SIGNUP": "true", "ENABLE_EMAIL_SIGNUP": "false",
        "ENABLE_PHONE_SIGNUP": "false", "ENABLE_ANONYMOUS_USERS": "false",
        "ENABLE_EMAIL_AUTOCONFIRM": "false", "FUNCTIONS_VERIFY_JWT": "false",
        "OPENAI_API_KEY": "", "POOLER_TENANT_ID": "home-inspect",
        "ADMIN_PASSWORD": password, "ADMIN_EMAILS": ",".join(emails),
        "RESEND_API_KEY": "", "WEB_BIND_IP": bind_ip, "WEB_PORT": "8088",
    })
    shutil.copyfile(source / "deploy/home-server/compose.home.yml", server / "compose.home.yml")
    functions = server / "volumes/functions"
    for entry in (app / "supabase/functions").iterdir():
        if entry.is_dir():
            shutil.copytree(entry, functions / entry.name, dirs_exist_ok=True)
    seo = functions / "admin-seo-locations/index.ts"
    seo.write_text(portable_seo_auth(seo.read_text()))
    # Gateway-generated MCP source stays SDK-owned. No MCP source edits here.
    (output / "installation.json").write_text(json.dumps({
        "upstream_revision": UPSTREAM_REVISION, "site_url": site_url,
        "database_imported": False, "cloud_unchanged": True,
    }, ensure_ascii=False, indent=2) + "\n")
    print("Комплект подготовлен. База ещё не импортирована, контейнеры не запущены.")
    print("Настройки и новый пароль админки: server/.env (не отправляй этот файл в чат).")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--site-url", required=True)
    parser.add_argument("--bind-ip", default="127.0.0.1")
    parser.add_argument("--upstream-archive", type=Path)
    args = parser.parse_args()
    prepare(Path(__file__).resolve().parents[2], args.output, args.site_url,
            args.bind_ip, args.upstream_archive)
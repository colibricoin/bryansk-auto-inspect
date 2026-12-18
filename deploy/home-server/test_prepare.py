import importlib.util
import io
from pathlib import Path
import subprocess
import tarfile
import tempfile
import unittest

spec = importlib.util.spec_from_file_location("home_prepare", Path(__file__).with_name("prepare.py"))
deploy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(deploy)


class HomeDeploymentTests(unittest.TestCase):
    def test_public_domain_is_preserved(self):
        self.assertEqual(deploy.validate_url("https://tehosmotrbryansk.ru/"), "https://tehosmotrbryansk.ru")

    def test_credentials_and_non_origin_urls_are_rejected(self):
        for url in ["https://user:password@example.org", "https://example.org/path", "https://example.org?q=1", "file:///tmp", "example.org"]:
            with self.subTest(url=url), self.assertRaises(ValueError):
                deploy.validate_url(url)

    def test_source_copy_excludes_secrets_and_repository_metadata(self):
        names = [".git", ".env", ".env.production", "node_modules", "src", "public", "package.json", "backups"]
        excluded = deploy.ignore_source("", names)
        self.assertEqual(set(excluded), {".git", ".env", ".env.production", "node_modules", "backups"})

    def test_existing_installation_cannot_be_overwritten(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source, output = root / "source", root / "home"
            source.mkdir(); output.mkdir()
            sentinel = output / "database-sentinel"
            sentinel.write_text("existing database")
            with self.assertRaises(ValueError):
                deploy.prepare(source, output, "https://tehosmotrbryansk.ru", "127.0.0.1")
            self.assertEqual(sentinel.read_text(), "existing database")

    def test_installation_inside_source_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp)
            with self.assertRaises(ValueError):
                deploy.prepare(source, source / "home", "https://tehosmotrbryansk.ru", "127.0.0.1")

    def test_tar_path_traversal_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            archive = root / "bad.tar.gz"
            with tarfile.open(archive, "w:gz") as bundle:
                member = tarfile.TarInfo(f"supabase-{deploy.UPSTREAM_REVISION}/docker/../escape")
                member.size = 1
                bundle.addfile(member, io.BytesIO(b"x"))
            with self.assertRaises(ValueError):
                deploy.extract_docker(archive, root / "output")
            self.assertFalse((root / "escape").exists())

    def test_environment_file_is_private_and_retains_existing_settings(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / ".env"
            path.write_text("SITE_URL=old\nPOSTGRES_HOST=db\n")
            deploy.update_environment(path, {"SITE_URL": "https://tehosmotrbryansk.ru", "WEB_BIND_IP": "127.0.0.1"})
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            self.assertIn("POSTGRES_HOST=db\n", path.read_text())
            self.assertIn("SITE_URL=https://tehosmotrbryansk.ru\n", path.read_text())

    def test_home_seo_accepts_login_hmac_and_rejects_wrong_caller(self):
        source = (Path(__file__).resolve().parents[2] / "supabase/functions/admin-seo-locations/index.ts").read_text()
        patched = deploy.portable_seo_auth(source)
        if "verifySeoToken" in patched:
            security = (Path(__file__).resolve().parents[2] / "supabase/functions/admin-seo-locations/security.ts").read_text()
            function = security[security.index("export async function verifySeoToken"):security.index("\nconst editableFields")].replace("export async function", "async function")
            function += '\nconst verifyToken = (req: Request) => verifySeoToken(req, ADMIN_PASSWORD, ALLOWED_EMAILS);\n'
        else:
            function = patched[patched.index("async function verifyToken"):patched.index("\nDeno.serve")]
        script = '''const ADMIN_PASSWORD = "local-test-only-password";
const ALLOWED_EMAILS = new Set(["info@tyumen.info"]);
''' + function + '''
const email = "info@tyumen.info";
const encoder = new TextEncoder();
const key = await crypto.subtle.importKey("raw", encoder.encode(ADMIN_PASSWORD), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
const sig = await crypto.subtle.sign("HMAC", key, encoder.encode(`admin-session:${email}`));
const token = btoa(String.fromCharCode(...new Uint8Array(sig)));
const request = (email: string, token: string) => new Request("http://localhost", { headers: { "x-admin-email": email, "x-admin-token": token } });
if (!(await verifyToken(request(email, token)))) throw Error("valid login HMAC rejected");
if (await verifyToken(request("stranger@example.org", token))) throw Error("wrong caller accepted");
if (await verifyToken(request(email, "wrong"))) throw Error("wrong token accepted");
if (await verifyToken(request(email, ""))) throw Error("empty token accepted");
const oldHex = Array.from(encoder.encode(email + ":" + ADMIN_PASSWORD)).map(x => x.toString(16).padStart(2,"0")).join("");
if (await verifyToken(request(email, oldHex))) throw Error("old hex token accepted");
'''
        subprocess.run(["deno", "eval", script], check=True, capture_output=True, text=True)


if __name__ == "__main__":
    unittest.main()
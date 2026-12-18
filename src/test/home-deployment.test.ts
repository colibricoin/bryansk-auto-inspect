import { execFileSync } from "node:child_process";
import { describe, expect, it } from "vitest";

describe("home server preparation", () => {
  it("preserves the chosen domain, private files, existing installations and admin identity", () => {
    const output = execFileSync("python3", [
      "-m", "unittest", "discover", "-s", "deploy/home-server", "-p", "test_prepare.py", "-v",
    ], { cwd: process.cwd(), encoding: "utf8", stdio: "pipe" });
    expect(output).toBe("");
  });
});
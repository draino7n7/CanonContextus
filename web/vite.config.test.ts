import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { readPackageVersion, resolveBuildMetadata } from "./vite.config.ts";

const SAMPLE_SHA256 =
  "b276ea61a2b3c4d5e6f708192a3b4c5d6e7f8091a2b3c4d5e6f708192a3b4c5d";

describe("vite.config build metadata helpers", () => {
  it("reads and normalizes version from web/package.json", () => {
    const webDir = dirname(fileURLToPath(import.meta.url));
    const version = readPackageVersion(resolve(webDir, "package.json"));
    expect(version).toMatch(/^\d+\.\d+\.\d+/);
    expect(readPackageVersion(resolve(webDir, "does-not-exist.json"))).toBe(
      "0.0.0",
    );
  });

  it("marks exact release when HEAD matches v<VERSION> tag with 64-char SHA-256 hash", () => {
    const result = resolveBuildMetadata({
      version: "0.1.0",
      runGit: (args) => {
        if (args[0] === "rev-parse") {
          return `${SAMPLE_SHA256}\n`;
        }
        if (args[0] === "tag") {
          return "v0.1.0\n";
        }
        throw new Error(`Unexpected git args: ${args.join(" ")}`);
      },
    });

    expect(result).toEqual({
      version: "0.1.0",
      commitSha: SAMPLE_SHA256,
      isExactRelease: true,
    });
  });

  it("marks exact release when HEAD matches unprefixed <VERSION> tag and normalizes v-prefixed version", () => {
    const result = resolveBuildMetadata({
      version: "v0.1.0",
      runGit: (args) => {
        if (args[0] === "rev-parse") {
          return `${SAMPLE_SHA256}\n`;
        }
        if (args[0] === "tag") {
          return "0.1.0\n";
        }
        return "";
      },
    });

    expect(result).toEqual({
      version: "0.1.0",
      commitSha: SAMPLE_SHA256,
      isExactRelease: true,
    });
  });

  it("marks ahead-of-release when HEAD is not tagged with v<VERSION>", () => {
    const result = resolveBuildMetadata({
      version: "0.1.0",
      runGit: (args) => {
        if (args[0] === "rev-parse") {
          return `${SAMPLE_SHA256}\n`;
        }
        if (args[0] === "tag") {
          return "v0.0.9\n";
        }
        return "";
      },
    });

    expect(result).toEqual({
      version: "0.1.0",
      commitSha: SAMPLE_SHA256,
      isExactRelease: false,
    });
  });

  it("falls back cleanly when git or .git is unavailable", () => {
    const result = resolveBuildMetadata({
      version: "0.1.0",
      runGit: () => {
        throw new Error("fatal: not a git repository");
      },
    });

    expect(result).toEqual({
      version: "0.1.0",
      commitSha: "",
      isExactRelease: false,
    });
  });

  it("resolves live repository HEAD in this SHA-256 Git workspace", () => {
    const webDir = dirname(fileURLToPath(import.meta.url));
    const version = readPackageVersion(resolve(webDir, "package.json"));
    const result = resolveBuildMetadata({ version, cwd: webDir });

    expect(result.version).toBe(version);
    expect(result.commitSha).toMatch(/^[0-9a-f]{64}$/);
  });
});

import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";
import {
  doesTagPointAtVersion,
  normalizeCommitSha,
  normalizeVersionNumber,
  parseHeadTagsOutput,
  type BuildVersionMetadata,
} from "./src/lib/releaseVersion.ts";

export type GitRunner = (args: readonly string[], cwd: string) => string;

export interface ResolveBuildMetadataOptions {
  version: string;
  cwd?: string;
  runGit?: GitRunner;
}

function defaultGitRunner(args: readonly string[], cwd: string): string {
  return execFileSync("git", [...args], {
    cwd,
    encoding: "utf-8",
    stdio: ["ignore", "pipe", "ignore"],
  });
}

/**
 * Reads only the normalized `"version"` string from `package.json` at config
 * load time so the full package manifest is never bundled into client code.
 */
export function readPackageVersion(packageJsonPath: string): string {
  try {
    const raw = readFileSync(packageJsonPath, "utf-8");
    const parsed: unknown = JSON.parse(raw);
    if (
      typeof parsed === "object" &&
      parsed !== null &&
      "version" in parsed &&
      typeof (parsed as { version: unknown }).version === "string"
    ) {
      return normalizeVersionNumber((parsed as { version: string }).version);
    }
  } catch {
    // Fall back safely when package.json cannot be read or parsed.
  }
  return "0.0.0";
}

/**
 * Resolves the software version, current Git commit hash (supporting 64-char
 * Git SHA-256 hashes as well as standard hex hashes), and whether `HEAD` is
 * tagged with the current release version. Gracefully degrades to release-only
 * metadata when `git` or `.git` is unavailable.
 */
export function resolveBuildMetadata({
  version,
  cwd = process.cwd(),
  runGit = defaultGitRunner,
}: ResolveBuildMetadataOptions): BuildVersionMetadata {
  const normalizedVersion = normalizeVersionNumber(version);
  let commitSha = "";

  try {
    const rawHead = runGit(["rev-parse", "HEAD"], cwd);
    commitSha = normalizeCommitSha(rawHead);
  } catch {
    return {
      version: normalizedVersion,
      commitSha: "",
      isExactRelease: false,
    };
  }

  if (!commitSha) {
    return {
      version: normalizedVersion,
      commitSha: "",
      isExactRelease: false,
    };
  }

  let isExactRelease = false;
  try {
    const rawTags = runGit(["tag", "--points-at", "HEAD"], cwd);
    const tags = parseHeadTagsOutput(rawTags);
    isExactRelease = doesTagPointAtVersion(tags, normalizedVersion);
  } catch {
    isExactRelease = false;
  }

  return {
    version: normalizedVersion,
    commitSha,
    isExactRelease,
  };
}

const configDir = dirname(fileURLToPath(import.meta.url));
const packageVersion = readPackageVersion(resolve(configDir, "package.json"));
const buildMetadata = resolveBuildMetadata({
  version: packageVersion,
  cwd: configDir,
});

const configuredBase = process.env.VITE_BASE_URL?.trim();
const base = configuredBase
  ? configuredBase.endsWith("/")
    ? configuredBase
    : `${configuredBase}/`
  : "/";

export default defineConfig({
  base,
  plugins: [react()],
  define: {
    __APP_VERSION__: JSON.stringify(buildMetadata.version),
    __APP_COMMIT_SHA__: JSON.stringify(buildMetadata.commitSha),
    __APP_IS_EXACT_RELEASE__: JSON.stringify(buildMetadata.isExactRelease),
  },
  test: {
    environment: "jsdom",
    setupFiles: ["./src/test/setup.ts"],
    css: true,
    restoreMocks: true,
  },
});

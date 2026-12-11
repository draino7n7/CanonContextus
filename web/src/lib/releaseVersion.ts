export const REPOSITORY_URL = "https://github.com/draino7n7/CanonContextus";

export interface BuildVersionMetadata {
  version: string;
  commitSha: string;
  isExactRelease: boolean;
}

export interface FooterReleaseDisplay {
  normalizedVersion: string;
  displayTag: string;
  releaseUrl: string;
  showCommit: boolean;
  fullCommitSha: string;
  shortCommitSha: string;
  commitUrl: string;
}

const HEX_COMMIT_SHA_RE = /^[0-9a-f]{7,128}$/i;

/**
 * Strips any leading "v" prefixes and whitespace so version strings normalize
 * consistently (for example, "0.1.0" and "v0.1.0" both yield "0.1.0").
 */
export function normalizeVersionNumber(rawVersion: string): string {
  const cleaned = rawVersion.trim().replace(/^v+/i, "");
  return cleaned.length > 0 ? cleaned : "0.0.0";
}

/**
 * Formats a normalized single-v release tag (for example, "v0.1.0").
 */
export function formatReleaseTag(rawVersion: string): string {
  return `v${normalizeVersionNumber(rawVersion)}`;
}

/**
 * Normalizes a Git commit hash (supporting 64-char SHA-256 and 40-char SHA-1),
 * returning an empty string when no valid hex commit hash is present.
 */
export function normalizeCommitSha(rawSha: string): string {
  const cleaned = rawSha.trim().toLowerCase();
  return HEX_COMMIT_SHA_RE.test(cleaned) ? cleaned : "";
}

/**
 * Splits line-delimited `git tag --points-at HEAD` output into trimmed tag names.
 */
export function parseHeadTagsOutput(rawTagsOutput: string): string[] {
  return rawTagsOutput
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter((line) => line.length > 0);
}

/**
 * Checks whether `v<VERSION>` or `<VERSION>` appears in the tags pointing at HEAD.
 */
export function doesTagPointAtVersion(
  tags: readonly string[],
  rawVersion: string,
): boolean {
  const bareVersion = normalizeVersionNumber(rawVersion);
  const prefixedVersion = `v${bareVersion}`;
  return tags.some(
    (tag) => tag === prefixedVersion || tag === bareVersion,
  );
}

/**
 * Computes release tag and deployed commit link details for the site footer.
 */
export function resolveFooterReleaseDisplay(
  metadata: BuildVersionMetadata,
): FooterReleaseDisplay {
  const normalizedVersion = normalizeVersionNumber(metadata.version);
  const displayTag = `v${normalizedVersion}`;
  const releaseUrl = `${REPOSITORY_URL}/releases/tag/${encodeURIComponent(displayTag)}`;
  const fullCommitSha = normalizeCommitSha(metadata.commitSha);
  const showCommit = !metadata.isExactRelease && fullCommitSha.length >= 7;
  const shortCommitSha = showCommit ? fullCommitSha.slice(0, 7) : "";
  const commitUrl = showCommit
    ? `${REPOSITORY_URL}/commit/${fullCommitSha}`
    : "";

  return {
    normalizedVersion,
    displayTag,
    releaseUrl,
    showCommit,
    fullCommitSha,
    shortCommitSha,
    commitUrl,
  };
}

export const CANONICAL_NODE_ID_RE = /^([a-z0-9]+(?:-[a-z0-9]+)*):([^\s|/\\]+)$/;

export function isValidCanonicalNodeId(value: string): boolean {
  const trimmed = value.trim();
  if (!CANONICAL_NODE_ID_RE.test(trimmed)) {
    return false;
  }
  if (trimmed.includes("..")) {
    return false;
  }
  return true;
}

export function splitCanonicalNodeId(
  nodeId: string,
): { work: string; localId: string; canonicalId: string } | null {
  const trimmed = nodeId.trim();
  if (!isValidCanonicalNodeId(trimmed)) {
    return null;
  }
  const match = CANONICAL_NODE_ID_RE.exec(trimmed);
  if (!match) {
    return null;
  }
  const work = match[1];
  const localId = match[2];
  if (!work || !localId) {
    return null;
  }
  return { work, localId, canonicalId: `${work}:${localId}` };
}

function safeDecodeComponent(segment: string): string {
  try {
    return decodeURIComponent(segment);
  } catch {
    return segment;
  }
}

/**
 * Parse a URL hash study chain (`#work:local_id|work:local_id|...`).
 * Safely strips empty, duplicate, and malformed tokens while preserving order.
 */
export function parseStudyChainHash(rawHash: string): string[] {
  const stripped = rawHash.replace(/^#/, "").trim();
  if (!stripped) {
    return [];
  }

  const decoded = stripped.includes("%7C") || stripped.includes("%7c")
    ? safeDecodeComponent(stripped)
    : stripped;

  const seen = new Set<string>();
  const normalized: string[] = [];

  for (const part of decoded.split("|")) {
    const candidate = safeDecodeComponent(part.trim());
    if (!candidate) {
      continue;
    }
    const parsed = splitCanonicalNodeId(candidate);
    if (!parsed) {
      continue;
    }
    if (seen.has(parsed.canonicalId)) {
      continue;
    }
    seen.add(parsed.canonicalId);
    normalized.push(parsed.canonicalId);
  }

  return normalized;
}

/**
 * Serialize a list of canonical node IDs to a readable pipe-delimited URL hash.
 * Returns empty string when the study chain is empty.
 */
export function serializeStudyChainHash(nodeIds: readonly string[]): string {
  const seen = new Set<string>();
  const valid: string[] = [];

  for (const id of nodeIds) {
    const parsed = splitCanonicalNodeId(id);
    if (!parsed || seen.has(parsed.canonicalId)) {
      continue;
    }
    seen.add(parsed.canonicalId);
    valid.push(parsed.canonicalId);
  }

  return valid.length > 0 ? `#${valid.join("|")}` : "";
}

export function studyChainsEqual(
  left: readonly string[],
  right: readonly string[],
): boolean {
  if (left.length !== right.length) {
    return false;
  }
  return left.every((item, idx) => item === right[idx]);
}

export function buildStudyShareUrl(
  nodeIds: readonly string[],
  currentLocation: Pick<Location, "origin" | "pathname" | "search"> = window.location,
): string {
  const hash = serializeStudyChainHash(nodeIds);
  return `${currentLocation.origin}${currentLocation.pathname}${currentLocation.search}${hash}`;
}

export function readWindowStudyChainHash(): string[] {
  if (typeof window === "undefined") {
    return [];
  }
  return parseStudyChainHash(window.location.hash);
}

export function syncWindowStudyChainHash(nodeIds: readonly string[]): string {
  const nextHash = serializeStudyChainHash(nodeIds);
  if (typeof window === "undefined") {
    return nextHash;
  }

  const currentNormalized = serializeStudyChainHash(
    parseStudyChainHash(window.location.hash),
  );
  if (currentNormalized === nextHash && window.location.hash === nextHash) {
    return nextHash;
  }

  if (nextHash === "") {
    if (window.location.hash !== "") {
      window.history.pushState(
        null,
        "",
        `${window.location.pathname}${window.location.search}`,
      );
    }
    return "";
  }

  window.location.hash = nextHash;
  return nextHash;
}

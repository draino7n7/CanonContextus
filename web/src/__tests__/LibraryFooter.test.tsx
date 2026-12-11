import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { LibraryFooter } from "../components/LibraryFooter";
import {
  doesTagPointAtVersion,
  formatReleaseTag,
  normalizeCommitSha,
  normalizeVersionNumber,
  parseHeadTagsOutput,
  REPOSITORY_URL,
  resolveFooterReleaseDisplay,
} from "../lib/releaseVersion";

const SAMPLE_SHA256 =
  "b276ea61a2b3c4d5e6f708192a3b4c5d6e7f8091a2b3c4d5e6f708192a3b4c5d";

describe("releaseVersion helpers", () => {
  it("normalizes version prefixes without duplicating v", () => {
    expect(normalizeVersionNumber("0.1.0")).toBe("0.1.0");
    expect(normalizeVersionNumber("v0.1.0")).toBe("0.1.0");
    expect(normalizeVersionNumber("V0.1.0")).toBe("0.1.0");
    expect(normalizeVersionNumber("vv0.1.0")).toBe("0.1.0");
    expect(normalizeVersionNumber("   ")).toBe("0.0.0");

    expect(formatReleaseTag("0.1.0")).toBe("v0.1.0");
    expect(formatReleaseTag("v0.1.0")).toBe("v0.1.0");
    expect(formatReleaseTag("vv0.1.0")).toBe("v0.1.0");
  });

  it("supports 64-char SHA-256 and 40-char SHA-1 hashes while rejecting invalid strings", () => {
    expect(normalizeCommitSha(SAMPLE_SHA256.toUpperCase())).toBe(SAMPLE_SHA256);
    expect(
      normalizeCommitSha("0123456789abcdef0123456789abcdef01234567"),
    ).toBe("0123456789abcdef0123456789abcdef01234567");
    expect(normalizeCommitSha("")).toBe("");
    expect(normalizeCommitSha("not-a-sha")).toBe("");
    expect(normalizeCommitSha("abc123")).toBe("");
  });

  it("parses HEAD tags and matches v-prefixed or unprefixed version tags", () => {
    const tags = parseHeadTagsOutput("release-candidate\r\nv0.1.0\n");
    expect(tags).toEqual(["release-candidate", "v0.1.0"]);
    expect(doesTagPointAtVersion(tags, "0.1.0")).toBe(true);
    expect(doesTagPointAtVersion(tags, "v0.1.0")).toBe(true);
    expect(doesTagPointAtVersion(["0.1.0"], "v0.1.0")).toBe(true);
    expect(doesTagPointAtVersion(["v0.0.9"], "0.1.0")).toBe(false);
  });

  it("resolves exact release, ahead-of-release, and missing-git display metadata", () => {
    expect(
      resolveFooterReleaseDisplay({
        version: "0.1.0",
        commitSha: SAMPLE_SHA256,
        isExactRelease: true,
      }),
    ).toEqual({
      normalizedVersion: "0.1.0",
      displayTag: "v0.1.0",
      releaseUrl: `${REPOSITORY_URL}/releases/tag/v0.1.0`,
      showCommit: false,
      fullCommitSha: SAMPLE_SHA256,
      shortCommitSha: "",
      commitUrl: "",
    });

    expect(
      resolveFooterReleaseDisplay({
        version: "v0.1.0",
        commitSha: SAMPLE_SHA256,
        isExactRelease: false,
      }),
    ).toEqual({
      normalizedVersion: "0.1.0",
      displayTag: "v0.1.0",
      releaseUrl: `${REPOSITORY_URL}/releases/tag/v0.1.0`,
      showCommit: true,
      fullCommitSha: SAMPLE_SHA256,
      shortCommitSha: "b276ea6",
      commitUrl: `${REPOSITORY_URL}/commit/${SAMPLE_SHA256}`,
    });

    expect(
      resolveFooterReleaseDisplay({
        version: "0.1.0",
        commitSha: "",
        isExactRelease: false,
      }).showCommit,
    ).toBe(false);
  });
});

describe("LibraryFooter", () => {
  it("renders only the release tag link on an exact tagged release", () => {
    render(
      <LibraryFooter
        version="0.1.0"
        commitSha={SAMPLE_SHA256}
        isExactRelease={true}
      />,
    );

    const releaseLink = screen.getByRole("link", { name: "v0.1.0" });
    expect(releaseLink).toHaveAttribute(
      "href",
      `${REPOSITORY_URL}/releases/tag/v0.1.0`,
    );
    expect(releaseLink).toHaveAttribute("target", "_blank");
    expect(releaseLink).toHaveAttribute("rel", "noopener noreferrer");
    expect(
      screen.queryByRole("link", { name: /Deployed commit/i }),
    ).not.toBeInTheDocument();
  });

  it("renders release tag and 7-char SHA-256 commit link when ahead of release tag", () => {
    render(
      <LibraryFooter
        version="0.1.0"
        commitSha={SAMPLE_SHA256}
        isExactRelease={false}
      />,
    );

    const releaseLink = screen.getByRole("link", { name: "v0.1.0" });
    expect(releaseLink).toHaveAttribute(
      "href",
      `${REPOSITORY_URL}/releases/tag/v0.1.0`,
    );

    const commitLink = screen.getByRole("link", {
      name: "Deployed commit b276ea6 on GitHub",
    });
    expect(commitLink).toHaveTextContent("(b276ea6)");
    expect(commitLink).toHaveAttribute(
      "href",
      `${REPOSITORY_URL}/commit/${SAMPLE_SHA256}`,
    );
    expect(commitLink).toHaveAttribute("target", "_blank");
    expect(commitLink).toHaveAttribute("rel", "noopener noreferrer");
  });

  it("normalizes v-prefixed version inputs without doubling the v prefix", () => {
    render(
      <LibraryFooter
        version="v0.1.0"
        commitSha={SAMPLE_SHA256}
        isExactRelease={true}
      />,
    );

    expect(screen.getByRole("link", { name: "v0.1.0" })).toBeInTheDocument();
    expect(screen.queryByText(/vv0\.1\.0/i)).not.toBeInTheDocument();
  });

  it("gracefully renders release-only metadata when git commit SHA is unavailable", () => {
    render(
      <LibraryFooter
        version="0.1.0"
        commitSha=""
        isExactRelease={false}
      />,
    );

    const releaseLink = screen.getByRole("link", { name: "v0.1.0" });
    expect(releaseLink).toHaveAttribute(
      "href",
      `${REPOSITORY_URL}/releases/tag/v0.1.0`,
    );
    expect(
      screen.queryByRole("link", { name: /Deployed commit/i }),
    ).not.toBeInTheDocument();
  });
});

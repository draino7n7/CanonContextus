import { resolveFooterReleaseDisplay } from "../lib/releaseVersion";

export interface LibraryFooterProps {
  version?: string;
  commitSha?: string;
  isExactRelease?: boolean;
}

export function LibraryFooter({
  version = typeof __APP_VERSION__ !== "undefined" ? __APP_VERSION__ : "0.0.0",
  commitSha = typeof __APP_COMMIT_SHA__ !== "undefined" ? __APP_COMMIT_SHA__ : "",
  isExactRelease = typeof __APP_IS_EXACT_RELEASE__ !== "undefined"
    ? __APP_IS_EXACT_RELEASE__
    : false,
}: LibraryFooterProps = {}) {
  const release = resolveFooterReleaseDisplay({
    version,
    commitSha,
    isExactRelease,
  });

  return (
    <footer className="library-footer" aria-label="Site Footer">
      <div className="library-footer__inner">
        <p className="library-footer__summary">
          <strong>Canon Contextus</strong>: Open-Source Catholic Digital Library
          dedicated to the Public Domain.
        </p>
        <nav className="library-footer__links" aria-label="Project Links">
          <a
            href="https://github.com/draino7n7/CanonContextus"
            target="_blank"
            rel="noopener noreferrer"
          >
            GitHub Repository
          </a>
          <a
            href="https://github.com/draino7n7/CanonContextus/blob/main/LICENSE"
            target="_blank"
            rel="noopener noreferrer"
          >
            Public Domain (The Unlicense)
          </a>
          <a href="mailto:contact@canoncontextus.org">
            contact@canoncontextus.org
          </a>
          <span className="library-footer__version">
            <a
              className="library-footer__release-link"
              href={release.releaseUrl}
              target="_blank"
              rel="noopener noreferrer"
              title={`Release ${release.displayTag} on GitHub`}
            >
              {release.displayTag}
            </a>
            {release.showCommit && (
              <>
                {" "}
                <a
                  className="library-footer__commit-link"
                  href={release.commitUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  aria-label={`Deployed commit ${release.shortCommitSha} on GitHub`}
                  title={`Commit ${release.fullCommitSha} on GitHub`}
                >
                  ({release.shortCommitSha})
                </a>
              </>
            )}
          </span>
        </nav>
      </div>
    </footer>
  );
}

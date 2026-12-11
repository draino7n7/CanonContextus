export function LibraryFooter() {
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
        </nav>
      </div>
    </footer>
  );
}

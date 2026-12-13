// "Made by Atharv Gogia" footer, from the atharv-footer template. The GitHub and
// LinkedIn links are fixed by the template; the sign-off, repository and notes are Saarthi's.
import './footer.css'

export default function AuthorFooter() {
  return (
    <footer className="ag-footer">
      <div className="ag-footer-header">
        <div className="ag-footer-signature">
          <p className="ag-footer-maker">Made by <strong><span className="ag-footer-mark" aria-hidden="true"></span><span>Atharv Gogia</span></strong></p>
          <p className="ag-footer-goodbye">Hope you find your scheme.</p>
        </div>
        <nav className="ag-footer-links" aria-label="Author and project">
          <a href="https://github.com/AtharvGogia" rel="me">
            <svg viewBox="0 0 16 16" fill="currentColor" aria-hidden="true" focusable="false"><path d="M6.766 11.328c-2.063-.25-3.516-1.734-3.516-3.656 0-.781.281-1.625.75-2.188-.203-.515-.172-1.609.063-2.062.625-.078 1.468.25 1.968.703.594-.187 1.219-.281 1.985-.281.765 0 1.39.094 1.953.265.484-.437 1.344-.765 1.969-.687.218.422.25 1.515.046 2.047.5.593.766 1.39.766 2.203 0 1.922-1.453 3.375-3.547 3.64.531.344.89 1.094.89 1.954v1.625c0 .468.391.734.86.547C13.781 14.359 16 11.53 16 8.03 16 3.61 12.406 0 7.984 0 3.563 0 0 3.61 0 8.031a7.88 7.88 0 0 0 5.172 7.422c.422.156.828-.125.828-.547v-1.25c-.219.094-.5.156-.75.156-1.031 0-1.64-.562-2.078-1.609-.172-.422-.36-.672-.719-.719-.187-.015-.25-.093-.25-.187 0-.188.313-.328.625-.328.453 0 .844.281 1.25.86.313.452.64.655 1.031.655s.641-.14 1-.5c.266-.265.47-.5.657-.656"/></svg>
            GitHub
          </a>
          <a href="https://www.linkedin.com/in/atharv-gogia/" rel="me">
            <svg viewBox="0 0 68 68" fill="currentColor" aria-hidden="true" focusable="false"><path fillRule="evenodd" d="M5.6 68H62.4C65.492 68 68 65.492 68 62.4V5.6C68 2.508 65.492 0 62.4 0H5.6C2.508 0 0 2.508 0 5.6V62.4C0 65.492 2.508 68 5.6 68Z M26 26H35.5V30.782C36.774 28.228 40.484 25.5 45.39 25.5C54.794 25.5 58 29.75 58 39.844V58H48V41.968C48 36.656 46.962 33.75 43.084 33.75C37.842 33.75 36 37.734 36 41.968V58H26V26Z M10 58V26H20V58H10Z M21.1 15C21.1 18.368 18.368 21.1 15 21.1C11.632 21.1 8.9 18.368 8.9 15C8.9 11.63 11.632 8.9 15 8.9C18.368 8.9 21.1 11.63 21.1 15Z"/></svg>
            LinkedIn
          </a>
          <a href="https://github.com/AtharvGogia/Saarthi">
            <svg viewBox="0 0 16 16" fill="currentColor" aria-hidden="true" focusable="false"><path d="M3.75 2h3.5a.75.75 0 0 1 0 1.5h-3.5a.25.25 0 0 0-.25.25v8.5c0 .138.112.25.25.25h8.5a.25.25 0 0 0 .25-.25v-3.5a.75.75 0 0 1 1.5 0v3.5A1.75 1.75 0 0 1 12.25 14h-8.5A1.75 1.75 0 0 1 2 12.25v-8.5C2 2.784 2.784 2 3.75 2Zm6.854-1h4.146a.25.25 0 0 1 .25.25v4.146a.25.25 0 0 1-.427.177L13.03 4.03 9.28 7.78a.751.751 0 0 1-1.042-.018.751.751 0 0 1-.018-1.042l3.75-3.75-1.543-1.543A.25.25 0 0 1 10.604 1Z"/></svg>
            Project repository
          </a>
        </nav>
      </div>
      <div className="ag-footer-notes">
        <p>Answers come from official government scheme documents.</p>
      </div>
    </footer>
  )
}

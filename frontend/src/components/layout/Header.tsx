// Global header layout component (TASK-4.6).
import Link from "next/link";

export function Header() {
  return (
    <header className="site-header">
      <Link href="/" className="site-header__title">
        AI Facial Analysis
      </Link>
      <nav className="site-header__nav" aria-label="Primary">
        <Link href="/#how-it-works" className="site-header__link">
          How it works
        </Link>
        <Link href="/questionnaire" className="ui-button ui-button--primary ui-button--sm">
          Start my analysis
        </Link>
      </nav>
    </header>
  );
}

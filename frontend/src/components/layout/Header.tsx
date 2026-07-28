// Global header layout component (TASK-4.6).
import Link from "next/link";
import { Logo } from "./Logo";

export function Header() {
  return (
    <header className="site-header">
      <Link href="/" className="site-header__brand">
        <Logo />
        <span className="site-header__title">MyFace</span>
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

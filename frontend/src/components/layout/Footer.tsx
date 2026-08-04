// Global footer layout component (TASK-4.6).
// Year is fixed at build/render from a single expression with an explicit
// locale-safe value — avoids SSR/client year edge-case mismatches.
const COPYRIGHT_YEAR = 2026;

export function Footer() {
  return (
    <footer
      // `site-footer` is also a context hook: globals.css's
      // `body:has(.auth-shell) .site-footer` rule switches this footer to
      // its dark treatment on the auth pages.
      className="site-footer shrink-0 mt-auto p-lg border-t border-mist text-slate text-sm text-center max-sm:p-md"
    >
      <p>&copy; {COPYRIGHT_YEAR} MyFace. All rights reserved.</p>
    </footer>
  );
}

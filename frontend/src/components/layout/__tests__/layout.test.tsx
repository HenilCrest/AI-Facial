// Smoke + behaviour tests for the global layout components (TASK-12.1
// coverage consolidation).
//
// Header/Footer/Logo/PageContainer are `TESTING_PLAN.md` §1.6 **Lower** tier
// (styling/theming) — smoke-level only. `ErrorBoundary` is not: it is the
// app-wide guard against a render error becoming a white screen
// (`ARCHITECTURE.md` §10's "no silent failures" posture), so its catch and
// recover paths are exercised properly.
import { render, screen } from "@/test-utils";
import { render as rtlRender } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { SessionProvider } from "@/hooks/useSession";
import { ErrorBoundary } from "../ErrorBoundary";
import { Footer } from "../Footer";
import { Header } from "../Header";
import { Logo } from "../Logo";
import { PageContainer } from "../PageContainer";

const usePathname = jest.fn(() => "/");
const replace = jest.fn();
jest.mock("next/navigation", () => ({
  usePathname: () => usePathname(),
  useRouter: () => ({ push: jest.fn(), replace }),
}));

describe("Header", () => {
  beforeEach(() => {
    usePathname.mockReturnValue("/");
  });

  it("renders the brand link and How it works, no Pricing entry (BRD.md §9)", () => {
    render(<Header />);

    expect(screen.getByRole("navigation", { name: "Primary" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /MyFace/ })).toHaveAttribute("href", "/");
    expect(screen.getByRole("link", { name: "How it works" })).toHaveAttribute(
      "href",
      "/#how-it-works",
    );
    expect(screen.queryByText(/pricing/i)).not.toBeInTheDocument();
  });

  it("shows Sign in / Sign up when signed out", async () => {
    rtlRender(
      <SessionProvider value={{ user: null, isLoading: false, error: null }}>
        <Header />
      </SessionProvider>,
    );

    expect(await screen.findByRole("link", { name: "Sign in" })).toHaveAttribute("href", "/signin");
    expect(screen.getByRole("link", { name: "Sign up" })).toHaveAttribute("href", "/signup");
    expect(screen.queryByRole("link", { name: "Dashboard" })).not.toBeInTheDocument();
  });

  it("shows How it works / Dashboard / Sign out on the homepage when signed in", async () => {
    render(<Header />);

    expect(screen.getByRole("link", { name: "How it works" })).toBeInTheDocument();
    expect(await screen.findByRole("link", { name: "Dashboard" })).toHaveAttribute(
      "href",
      "/dashboard",
    );
    expect(screen.getByRole("button", { name: "Sign out" })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Sign in" })).not.toBeInTheDocument();
  });

  it("hides How it works / Dashboard on non-home pages when signed in, keeping Sign out", async () => {
    usePathname.mockReturnValue("/questionnaire");
    render(<Header />);

    expect(screen.queryByRole("link", { name: "How it works" })).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Dashboard" })).not.toBeInTheDocument();
    expect(await screen.findByRole("button", { name: "Sign out" })).toBeInTheDocument();
  });

  it("shows Sign in / Sign up while the session is still loading (guest chrome)", async () => {
    // Avoid waiting forever on a hung `/auth/me` — guest links appear as
    // soon as we've mounted with `user: null`, then swap if a session arrives.
    rtlRender(
      <SessionProvider value={{ user: null, isLoading: true, error: null }}>
        <Header />
      </SessionProvider>,
    );

    expect(screen.getByRole("navigation", { name: "Primary" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "How it works" })).toBeInTheDocument();
    expect(await screen.findByRole("link", { name: "Sign in" })).toHaveAttribute("href", "/signin");
    expect(screen.getByRole("link", { name: "Sign up" })).toHaveAttribute("href", "/signup");
    expect(screen.queryByRole("link", { name: "Dashboard" })).not.toBeInTheDocument();
  });

  it("hides How it works / Sign out while analysis is generating or confirming payment", () => {
    usePathname.mockReturnValue("/analysis/analysis-1");
    render(<Header />);

    expect(screen.getByRole("link", { name: /MyFace/ })).toBeInTheDocument();
    expect(screen.queryByRole("navigation", { name: "Primary" })).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "How it works" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Sign out" })).not.toBeInTheDocument();
  });
});

describe("Footer", () => {
  it("renders the copyright line", () => {
    render(<Footer />);

    expect(screen.getByText(/2026 MyFace/)).toBeInTheDocument();
  });
});

describe("Logo", () => {
  it("is decorative, so it is hidden from assistive technology", () => {
    // The adjacent "MyFace" wordmark carries the accessible name; a second
    // announcement of the same brand would be noise.
    const { container } = render(<Logo />);

    const svg = container.querySelector("svg");
    expect(svg).toHaveAttribute("aria-hidden", "true");
    expect(svg).toHaveAttribute("width", "28");
  });

  it("honours an explicit size", () => {
    const { container } = render(<Logo size={64} />);

    expect(container.querySelector("svg")).toHaveAttribute("width", "64");
  });
});

describe("PageContainer", () => {
  it("renders its children inside the page's main landmark", () => {
    render(
      <PageContainer>
        <p>Page body</p>
      </PageContainer>,
    );

    expect(screen.getByRole("main")).toContainElement(screen.getByText("Page body"));
  });
});

describe("ErrorBoundary", () => {
  // React logs caught render errors to console.error by design; silencing it
  // keeps the intentional throw below from looking like a real test failure.
  let consoleError: jest.SpyInstance;

  beforeEach(() => {
    consoleError = jest.spyOn(console, "error").mockImplementation(() => {});
  });

  afterEach(() => {
    consoleError.mockRestore();
  });

  function Boom({ shouldThrow }: { shouldThrow: boolean }) {
    if (shouldThrow) {
      throw new Error("render exploded");
    }
    return <p>Rendered fine</p>;
  }

  it("renders its children when nothing throws", () => {
    render(
      <ErrorBoundary>
        <Boom shouldThrow={false} />
      </ErrorBoundary>,
    );

    expect(screen.getByText("Rendered fine")).toBeInTheDocument();
  });

  it("shows a recoverable alert instead of crashing when a child throws", () => {
    render(
      <ErrorBoundary>
        <Boom shouldThrow />
      </ErrorBoundary>,
    );

    expect(screen.getByRole("alert")).toHaveTextContent("Something went wrong.");
    expect(screen.getByRole("button", { name: "Try again" })).toBeInTheDocument();
  });

  it("logs the caught error rather than swallowing it", () => {
    render(
      <ErrorBoundary>
        <Boom shouldThrow />
      </ErrorBoundary>,
    );

    expect(consoleError).toHaveBeenCalledWith(
      "Unhandled render error caught by ErrorBoundary:",
      expect.objectContaining({ message: "render exploded" }),
      expect.anything(),
    );
  });

  it("re-renders its children after Try again clears the error", async () => {
    const user = userEvent.setup();

    function Recoverable() {
      return (
        <ErrorBoundary>
          <Boom shouldThrow={false} />
        </ErrorBoundary>
      );
    }

    const { rerender } = render(
      <ErrorBoundary>
        <Boom shouldThrow />
      </ErrorBoundary>,
    );
    expect(screen.getByRole("alert")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Try again" }));
    rerender(<Recoverable />);

    expect(screen.getByText("Rendered fine")).toBeInTheDocument();
  });
});

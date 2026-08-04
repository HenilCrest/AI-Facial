// Component tests for the sign up route (TASK-5.6): `POST /api/v1/auth/signup` (§8.0.1).
import { render as rtlRender, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { SessionProvider } from "@/hooks/useSession";
import SignupPage from "../page";
import { ApiError } from "@/services/apiClient";
import { userService } from "@/services/userService";

jest.mock("@/services/userService", () => ({
  userService: { signup: jest.fn() },
}));

const replace = jest.fn();
jest.mock("next/navigation", () => ({
  useRouter: () => ({ push: jest.fn(), replace }),
}));

const mockedUserService = userService as jest.Mocked<typeof userService>;

const SIGNED_OUT = { user: null, isLoading: false, error: null } as const;

function renderSignup() {
  return rtlRender(
    <SessionProvider value={SIGNED_OUT}>
      <SignupPage />
    </SessionProvider>,
  );
}

beforeEach(() => {
  jest.clearAllMocks();
  window.sessionStorage.clear();
  Object.defineProperty(window, "location", {
    configurable: true,
    value: { href: "http://localhost/signup", search: "" },
  });
});

it("renders the signup form", async () => {
  renderSignup();

  expect(await screen.findByLabelText("Email")).toBeInTheDocument();
  expect(screen.getByLabelText("Password")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Sign up" })).toBeInTheDocument();
});

it("submits email/password and redirects to the fallback dashboard on success", async () => {
  mockedUserService.signup.mockResolvedValue({
    id: "u1",
    email: "jane@example.com",
    created_at: "2026-01-01T00:00:00Z",
  });
  const user = userEvent.setup();

  renderSignup();
  await user.type(await screen.findByLabelText("Email"), "jane@example.com");
  await user.type(screen.getByLabelText("Password"), "correct-horse-battery");
  await user.click(screen.getByRole("button", { name: "Sign up" }));

  expect(mockedUserService.signup).toHaveBeenCalledWith({
    email: "jane@example.com",
    password: "correct-horse-battery",
  });
  await waitFor(() => expect(replace).toHaveBeenCalledWith("/dashboard"));
});

it("redirects to a recorded intent (e.g. Questionnaire) instead of the dashboard when one exists", async () => {
  window.sessionStorage.setItem("auth_redirect_intent", "/questionnaire");
  mockedUserService.signup.mockResolvedValue({
    id: "u1",
    email: "jane@example.com",
    created_at: "2026-01-01T00:00:00Z",
  });
  const user = userEvent.setup();

  renderSignup();
  await user.type(await screen.findByLabelText("Email"), "jane@example.com");
  await user.type(screen.getByLabelText("Password"), "correct-horse-battery");
  await user.click(screen.getByRole("button", { name: "Sign up" }));

  await waitFor(() => expect(replace).toHaveBeenCalledWith("/questionnaire"));
});

it("shows a duplicate-email error without redirecting", async () => {
  mockedUserService.signup.mockRejectedValue(new ApiError("This email is already registered.", 409));
  const user = userEvent.setup();

  renderSignup();
  await user.type(await screen.findByLabelText("Email"), "jane@example.com");
  await user.type(screen.getByLabelText("Password"), "correct-horse-battery");
  await user.click(screen.getByRole("button", { name: "Sign up" }));

  expect(await screen.findByRole("alert")).toHaveTextContent("This email is already registered.");
  expect(replace).not.toHaveBeenCalled();
});

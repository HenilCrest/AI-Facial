// Component tests for the sign in route (TASK-5.6): `POST /api/v1/auth/signin` (§8.0.2).
import { render as rtlRender, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { SessionProvider } from "@/hooks/useSession";
import SigninPage from "../page";
import { ApiError } from "@/services/apiClient";
import { userService } from "@/services/userService";

jest.mock("@/services/userService", () => ({
  userService: { signin: jest.fn() },
}));

const replace = jest.fn();
jest.mock("next/navigation", () => ({
  useRouter: () => ({ push: jest.fn(), replace }),
}));

const mockedUserService = userService as jest.Mocked<typeof userService>;

const SIGNED_OUT = { user: null, isLoading: false, error: null } as const;

function renderSignin() {
  return rtlRender(
    <SessionProvider value={SIGNED_OUT}>
      <SigninPage />
    </SessionProvider>,
  );
}

beforeEach(() => {
  jest.clearAllMocks();
  window.sessionStorage.clear();
  Object.defineProperty(window, "location", {
    configurable: true,
    value: { href: "http://localhost/signin", search: "" },
  });
});

it("renders the signin form", async () => {
  renderSignin();

  expect(await screen.findByLabelText("Email")).toBeInTheDocument();
  expect(screen.getByLabelText("Password")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Sign in" })).toBeInTheDocument();
});

it("submits credentials and redirects to the dashboard on success", async () => {
  mockedUserService.signin.mockResolvedValue({
    id: "u1",
    email: "jane@example.com",
    created_at: "2026-01-01T00:00:00Z",
  });
  const user = userEvent.setup();

  renderSignin();
  await user.type(await screen.findByLabelText("Email"), "jane@example.com");
  await user.type(screen.getByLabelText("Password"), "correct-horse-battery");
  await user.click(screen.getByRole("button", { name: "Sign in" }));

  expect(mockedUserService.signin).toHaveBeenCalledWith({
    email: "jane@example.com",
    password: "correct-horse-battery",
  });
  await waitFor(() => expect(replace).toHaveBeenCalledWith("/dashboard"));
});

it("shows an identical-shape error for wrong credentials without redirecting", async () => {
  mockedUserService.signin.mockRejectedValue(new ApiError("The email or password is incorrect.", 401));
  const user = userEvent.setup();

  renderSignin();
  await user.type(await screen.findByLabelText("Email"), "jane@example.com");
  await user.type(screen.getByLabelText("Password"), "wrong-password");
  await user.click(screen.getByRole("button", { name: "Sign in" }));

  expect(await screen.findByRole("alert")).toHaveTextContent("The email or password is incorrect.");
  expect(replace).not.toHaveBeenCalled();
});

// Unit tests for the shared API client (TASK-12.1 coverage consolidation).
//
// `apiClient` is the single point every module service passes through, so its
// envelope-unwrapping and error-mapping behaviour (API_SPEC.md §5/§6) is
// exercised here once rather than re-tested in each service's own file.
// `fetch` is stubbed at the global level — these are unit tests of the
// client's own logic, not of the network.
import { ApiError, apiClient, setAuthToken } from "../apiClient";

function jsonResponse(body: unknown, status = 200): Response {
  return {
    status,
    ok: status >= 200 && status < 300,
    json: async () => body,
    headers: new Headers(),
  } as unknown as Response;
}

const mockFetch = jest.fn();

beforeEach(() => {
  mockFetch.mockReset();
  global.fetch = mockFetch as unknown as typeof fetch;
  // Module-level state — reset so a token set by one test cannot leak into
  // the next (`apiClient.ts`'s `authToken` is a module singleton by design).
  setAuthToken(null);
});

describe("envelope unwrapping", () => {
  it("returns only the `data` field of a successful envelope", async () => {
    mockFetch.mockResolvedValue(
      jsonResponse({ success: true, message: "", data: { id: "abc" }, errors: [] }),
    );

    await expect(apiClient.get("/api/v1/reports/abc")).resolves.toEqual({ id: "abc" });
  });

  it("throws ApiError carrying the envelope message, status and field errors", async () => {
    mockFetch.mockResolvedValue(
      jsonResponse(
        {
          success: false,
          message: "The request failed validation.",
          data: null,
          errors: [{ field: "responses", code: "missing" }],
        },
        422,
      ),
    );

    const error = (await apiClient
      .post("/api/v1/questionnaire/responses", {})
      .catch((e) => e)) as ApiError;

    expect(error).toBeInstanceOf(ApiError);
    expect(error.message).toBe("The request failed validation.");
    expect(error.status).toBe(422);
    expect(error.errors).toEqual([{ field: "responses", code: "missing" }]);
  });

  it("throws a readable ApiError when the body is not JSON at all", async () => {
    mockFetch.mockResolvedValue({
      status: 502,
      ok: false,
      json: async () => {
        throw new SyntaxError("Unexpected token < in JSON");
      },
      headers: new Headers(),
    } as unknown as Response);

    const error = (await apiClient.get("/api/v1/reports").catch((e) => e)) as ApiError;

    expect(error).toBeInstanceOf(ApiError);
    expect(error.message).toBe("The server returned an unreadable response.");
    expect(error.status).toBe(502);
  });

  it("maps an outright network failure to status 0 with retry guidance", async () => {
    // `ARCHITECTURE.md` §10's "Network failure (client <-> backend)" row:
    // client-side retry with visible messaging.
    mockFetch.mockRejectedValue(new TypeError("Failed to fetch"));

    const error = (await apiClient.get("/api/v1/reports").catch((e) => e)) as ApiError;

    expect(error).toBeInstanceOf(ApiError);
    expect(error.status).toBe(0);
    expect(error.message).toMatch(/Unable to reach the server/);
  });
});

describe("request construction", () => {
  beforeEach(() => {
    mockFetch.mockResolvedValue(jsonResponse({ success: true, message: "", data: {}, errors: [] }));
  });

  it("sends the session cookie on every request (API_SPEC.md §4)", async () => {
    await apiClient.get("/api/v1/reports");

    expect(mockFetch.mock.calls[0][1]).toMatchObject({ credentials: "include" });
  });

  it("JSON-encodes a body and sets Content-Type for it", async () => {
    await apiClient.post("/api/v1/analysis", { questionnaire_response_id: "q1" });

    const init = mockFetch.mock.calls[0][1];
    expect(init.method).toBe("POST");
    expect(init.body).toBe(JSON.stringify({ questionnaire_response_id: "q1" }));
    expect(init.headers["Content-Type"]).toBe("application/json");
  });

  it("passes FormData through untouched, letting the browser set the multipart boundary", async () => {
    // Setting Content-Type manually on a multipart body omits the boundary
    // and makes the upload unparseable server-side (`API_SPEC.md` §8.4).
    const formData = new FormData();
    formData.append("file", new File(["x"], "face.jpg", { type: "image/jpeg" }));

    await apiClient.post("/api/v1/images/upload", formData);

    const init = mockFetch.mock.calls[0][1];
    expect(init.body).toBe(formData);
    expect(init.headers["Content-Type"]).toBeUndefined();
  });

  it("omits a body and Content-Type entirely for GET", async () => {
    await apiClient.get("/api/v1/questionnaire");

    const init = mockFetch.mock.calls[0][1];
    expect(init.body).toBeUndefined();
    expect(init.headers["Content-Type"]).toBeUndefined();
  });

  it("attaches a bearer token once set, and stops once cleared", async () => {
    setAuthToken("token-123");
    await apiClient.get("/api/v1/reports");
    expect(mockFetch.mock.calls[0][1].headers.Authorization).toBe("Bearer token-123");

    setAuthToken(null);
    await apiClient.get("/api/v1/reports");
    expect(mockFetch.mock.calls[1][1].headers.Authorization).toBeUndefined();
  });

  it("merges caller-supplied headers and forwards the abort signal", async () => {
    const controller = new AbortController();

    await apiClient.get("/api/v1/reports", {
      headers: { "X-Trace": "t1" },
      signal: controller.signal,
    });

    const init = mockFetch.mock.calls[0][1];
    expect(init.headers["X-Trace"]).toBe("t1");
    expect(init.signal).toBe(controller.signal);
  });

  it.each([
    ["put", "PUT"],
    ["patch", "PATCH"],
    ["delete", "DELETE"],
  ])("issues the correct HTTP verb for %s", async (method, expected) => {
    await (apiClient as unknown as Record<string, (p: string) => Promise<unknown>>)[method](
      "/api/v1/reports/abc",
    );

    expect(mockFetch.mock.calls[0][1].method).toBe(expected);
  });
});

describe("getRaw", () => {
  it("returns the Response untouched, without envelope unwrapping", async () => {
    // Binary endpoints (`/download`, `/photo`) return a file body, not an
    // envelope — unwrapping would corrupt them (`reportService.ts`).
    const raw = jsonResponse({ not: "an envelope" });
    mockFetch.mockResolvedValue(raw);

    await expect(apiClient.getRaw("/api/v1/reports/abc/download")).resolves.toBe(raw);
  });

  it("maps a network failure to the same status-0 ApiError", async () => {
    mockFetch.mockRejectedValue(new TypeError("Failed to fetch"));

    const error = (await apiClient
      .getRaw("/api/v1/reports/abc/download")
      .catch((e) => e)) as ApiError;

    expect(error).toBeInstanceOf(ApiError);
    expect(error.status).toBe(0);
  });
});

// Unit tests for the per-module API services (TASK-12.1 coverage
// consolidation).
//
// These assert the one thing each service is actually responsible for: that
// it calls the **path, verb and body shape API_SPEC.md documents**. The
// envelope/error behaviour they inherit is covered once in
// `apiClient.test.ts`, so `apiClient` is mocked here rather than `fetch` —
// that keeps each assertion about the service's own contract, per
// `TESTING_PLAN.md` §20's warning against tests that only assert a mock
// returned what it was told to.
import { analysisService } from "../analysisService";
import { ApiError } from "../apiClient";
import { captureService } from "../captureService";
import { paymentService } from "../paymentService";
import { questionnaireService } from "../questionnaireService";
import { FEATURE_AREAS, reportService } from "../reportService";
import { uploadService } from "../uploadService";
import { userService } from "../userService";

jest.mock("../apiClient", () => {
  const actual = jest.requireActual("../apiClient");
  return {
    ...actual,
    apiClient: {
      get: jest.fn(),
      post: jest.fn(),
      put: jest.fn(),
      delete: jest.fn(),
      getRaw: jest.fn(),
    },
  };
});

// eslint-disable-next-line @typescript-eslint/no-require-imports
const { apiClient } = require("../apiClient") as {
  apiClient: { get: jest.Mock; post: jest.Mock; put: jest.Mock; delete: jest.Mock; getRaw: jest.Mock };
};

beforeEach(() => {
  apiClient.get.mockReset();
  apiClient.post.mockReset();
  apiClient.put.mockReset();
  apiClient.delete.mockReset();
  apiClient.getRaw.mockReset();
});

describe("questionnaireService (API_SPEC.md §8.1-8.3)", () => {
  it("GETs the questionnaire definition", async () => {
    apiClient.get.mockResolvedValue({ version: "1.0", questions: [] });

    await expect(questionnaireService.getDefinition()).resolves.toEqual({
      version: "1.0",
      questions: [],
    });
    expect(apiClient.get).toHaveBeenCalledWith("/api/v1/questionnaire");
  });

  it("POSTs responses with the documented snake_case body", async () => {
    apiClient.post.mockResolvedValue({ id: "r1" });

    await questionnaireService.submitResponse({ q_gender: "Female" }, true);

    expect(apiClient.post).toHaveBeenCalledWith("/api/v1/questionnaire/responses", {
      responses: { q_gender: "Female" },
      completed: true,
    });
  });

  it("GETs a single response by id", async () => {
    apiClient.get.mockResolvedValue({ id: "r1" });

    await questionnaireService.getResponse("r1");

    expect(apiClient.get).toHaveBeenCalledWith("/api/v1/questionnaire/responses/r1");
  });
});

describe("uploadService (API_SPEC.md §8.4-8.5)", () => {
  it("POSTs the photo as multipart FormData under the `file` field", async () => {
    apiClient.post.mockResolvedValue({ id: "i1", validation_status: "valid" });
    const file = new File(["bytes"], "face.jpg", { type: "image/jpeg" });

    await uploadService.uploadImage(file);

    const [path, body] = apiClient.post.mock.calls[0];
    expect(path).toBe("/api/v1/images/upload");
    expect(body).toBeInstanceOf(FormData);
    expect((body as FormData).get("file")).toBe(file);
  });

  it("GETs a single image's validation status", async () => {
    apiClient.get.mockResolvedValue({ id: "i1", validation_status: "rejected" });

    await uploadService.getImageStatus("i1");

    expect(apiClient.get).toHaveBeenCalledWith("/api/v1/images/i1");
  });
});

describe("analysisService (API_SPEC.md §8.6-8.7)", () => {
  it("POSTs the questionnaire/image pair with snake_case keys", async () => {
    apiClient.post.mockResolvedValue({ id: "a1", status: "pending" });

    await analysisService.createAnalysis("q1", "i1");

    expect(apiClient.post).toHaveBeenCalledWith("/api/v1/analysis", {
      questionnaire_response_id: "q1",
      uploaded_image_id: "i1",
    });
  });

  it("GETs the status poll endpoint", async () => {
    apiClient.get.mockResolvedValue({ id: "a1", status: "completed" });

    await analysisService.getStatus("a1");

    expect(apiClient.get).toHaveBeenCalledWith("/api/v1/analysis/a1");
  });

  it("POSTs the questionnaire/capture-set pair for the Phase 2 variant (PHASE2_API_SPEC.md §12.2)", async () => {
    apiClient.post.mockResolvedValue({ id: "a1", status: "pending" });

    await analysisService.createAnalysisFromCaptureSet("q1", "c1");

    expect(apiClient.post).toHaveBeenCalledWith("/api/v1/analysis", {
      questionnaire_response_id: "q1",
      pose_capture_set_id: "c1",
    });
  });
});

describe("captureService (PHASE2_API_SPEC.md §4, §6, §10)", () => {
  it("POSTs to get-or-create the caller's capture set", async () => {
    apiClient.post.mockResolvedValue({
      id: "c1",
      status: "in_progress",
      poses_completed: 0,
      poses_total: 7,
      created_at: "2026-08-06T00:00:00Z",
    });

    await captureService.createOrResumeCaptureSet();

    expect(apiClient.post).toHaveBeenCalledWith("/api/v1/capture-sets", {});
  });

  it("GETs the active capture set", async () => {
    apiClient.get.mockResolvedValue(null);

    await expect(captureService.getActiveCaptureSet()).resolves.toBeNull();
    expect(apiClient.get).toHaveBeenCalledWith("/api/v1/capture-sets/active");
  });

  it("GETs a capture set's state and derived progress", async () => {
    apiClient.get.mockResolvedValue({ id: "c1", poses: {} });

    await captureService.getCaptureSet("c1");

    expect(apiClient.get).toHaveBeenCalledWith("/api/v1/capture-sets/c1");
  });

  it("PUTs the pose image as multipart FormData with capture_source", async () => {
    apiClient.put.mockResolvedValue({
      capture_set_id: "c1",
      pose_type: "FRONT_FACE",
      status: "VALIDATING",
      capture_source: "camera",
    });
    const file = new File(["bytes"], "front.jpg", { type: "image/jpeg" });

    await captureService.submitPose("c1", "FRONT_FACE", file, "camera");

    const [path, body] = apiClient.put.mock.calls[0];
    expect(path).toBe("/api/v1/capture-sets/c1/poses/FRONT_FACE");
    expect(body).toBeInstanceOf(FormData);
    expect((body as FormData).get("file")).toBe(file);
    expect((body as FormData).get("capture_source")).toBe("camera");
  });

  it("GETs a single pose slot's full validation detail", async () => {
    apiClient.get.mockResolvedValue({ pose_type: "LEFT_PROFILE", status: "REJECTED" });

    await captureService.getPoseDetail("c1", "LEFT_PROFILE");

    expect(apiClient.get).toHaveBeenCalledWith("/api/v1/capture-sets/c1/poses/LEFT_PROFILE");
  });

  it("DELETEs a pose slot, returning it to PENDING", async () => {
    apiClient.delete.mockResolvedValue({
      capture_set_id: "c1",
      pose_type: "SMILE",
      status: "PENDING",
    });

    await captureService.removePose("c1", "SMILE");

    expect(apiClient.delete).toHaveBeenCalledWith("/api/v1/capture-sets/c1/poses/SMILE");
  });
});

describe("paymentService (API_SPEC.md §8.8/§8.10)", () => {
  it("POSTs the analysis id to create a checkout session", async () => {
    apiClient.post.mockResolvedValue({ payment_id: "p1", checkout_url: "https://stripe.test/s" });

    await paymentService.createCheckout("a1");

    expect(apiClient.post).toHaveBeenCalledWith("/api/v1/payments/checkout", {
      facial_analysis_id: "a1",
    });
  });

  it("GETs payment status by payment id", async () => {
    apiClient.get.mockResolvedValue({ id: "p1", status: "succeeded" });

    await paymentService.getStatus("p1");

    expect(apiClient.get).toHaveBeenCalledWith("/api/v1/payments/p1");
  });
});

describe("reportService (API_SPEC.md §8.11-8.15)", () => {
  it("exposes exactly the 11 confirmed feature areas", () => {
    // The count is load-bearing: the PDF and the on-screen report both
    // render one section per area (`REPORT_TEMPLATE.md` §6).
    expect(FEATURE_AREAS).toHaveLength(11);
    expect(FEATURE_AREAS.map((a) => a.key)).toEqual([
      "hair",
      "brows",
      "eyes",
      "nose",
      "cheeks",
      "jaw",
      "lips",
      "chin",
      "skin",
      "neck",
      "ears",
    ]);
  });

  it("GETs the paginated report list with page/page_size query params", async () => {
    apiClient.get.mockResolvedValue({ reports: [], page: 2, page_size: 20, total: 0 });

    await reportService.listReports(2, 20);

    expect(apiClient.get).toHaveBeenCalledWith("/api/v1/reports?page=2&page_size=20");
  });

  it("GETs a single report detail", async () => {
    apiClient.get.mockResolvedValue({ id: "a1", is_unlocked: false, analysis_content: null });

    await reportService.getReport("a1");

    expect(apiClient.get).toHaveBeenCalledWith("/api/v1/reports/a1");
  });

  describe("binary photo endpoints", () => {
    function rawResponse(ok: boolean, body: unknown, status = ok ? 200 : 404): Response {
      return {
        ok,
        status,
        blob: async () => body as Blob,
        json: async () => body,
        headers: new Headers(),
      } as unknown as Response;
    }

    it("returns the photo blob on 200", async () => {
      const blob = new Blob(["img"], { type: "image/jpeg" });
      apiClient.getRaw.mockResolvedValue(rawResponse(true, blob));

      await expect(reportService.getReportPhoto("a1")).resolves.toBe(blob);
      expect(apiClient.getRaw).toHaveBeenCalledWith("/api/v1/reports/a1/photo");
    });

    it("returns a per-feature crop blob from the feature-key path", async () => {
      const blob = new Blob(["crop"], { type: "image/png" });
      apiClient.getRaw.mockResolvedValue(rawResponse(true, blob));

      await expect(reportService.getFeaturePhoto("a1", "eyes")).resolves.toBe(blob);
      expect(apiClient.getRaw).toHaveBeenCalledWith("/api/v1/reports/a1/photo/eyes");
    });

    it.each([
      ["getReportPhoto", () => reportService.getReportPhoto("a1")],
      ["getFeaturePhoto", () => reportService.getFeaturePhoto("a1", "eyes")],
    ])("%s surfaces an error envelope as ApiError", async (_name, call) => {
      apiClient.getRaw.mockResolvedValue(
        rawResponse(false, { success: false, message: "Not found.", errors: [] }, 404),
      );

      const error = (await call().catch((e) => e)) as ApiError;

      expect(error).toBeInstanceOf(ApiError);
      expect(error.message).toBe("Not found.");
      expect(error.status).toBe(404);
    });

    it.each([
      ["getReportPhoto", () => reportService.getReportPhoto("a1")],
      ["getFeaturePhoto", () => reportService.getFeaturePhoto("a1", "eyes")],
    ])("%s surfaces an unreadable body as ApiError", async (_name, call) => {
      apiClient.getRaw.mockResolvedValue({
        ok: false,
        status: 500,
        json: async () => {
          throw new SyntaxError("not json");
        },
        headers: new Headers(),
      } as unknown as Response);

      const error = (await call().catch((e) => e)) as ApiError;

      expect(error).toBeInstanceOf(ApiError);
      expect(error.message).toBe("The server returned an unreadable response.");
    });

    it.each([
      ["getReportPhoto", () => reportService.getReportPhoto("a1")],
      ["getFeaturePhoto", () => reportService.getFeaturePhoto("a1", "eyes")],
    ])("%s rejects a non-ok response that still claims success", async (_name, call) => {
      // Defensive branch: a `success: true` envelope on a non-2xx response is
      // contradictory, so it must never be mistaken for image bytes.
      apiClient.getRaw.mockResolvedValue({
        ok: false,
        status: 409,
        json: async () => ({ success: true, message: "Conflicting state.", errors: [] }),
        headers: new Headers(),
      } as unknown as Response);

      const error = (await call().catch((e) => e)) as ApiError;

      expect(error).toBeInstanceOf(ApiError);
      expect(error.status).toBe(409);
    });
  });

  describe("downloadReport (§8.13 — dual 200-PDF / 202-JSON response)", () => {
    it("returns a ready blob when the response is a PDF", async () => {
      const blob = new Blob(["%PDF-1.4"], { type: "application/pdf" });
      apiClient.getRaw.mockResolvedValue({
        ok: true,
        status: 200,
        blob: async () => blob,
        json: async () => ({}),
        headers: new Headers({ "content-type": "application/pdf" }),
      } as unknown as Response);

      await expect(reportService.downloadReport("a1")).resolves.toEqual({
        status: "ready",
        blob,
      });
      expect(apiClient.getRaw).toHaveBeenCalledWith("/api/v1/reports/a1/download");
    });

    it("reports `pending` for the 202 envelope while the PDF renders", async () => {
      apiClient.getRaw.mockResolvedValue({
        ok: true,
        status: 202,
        json: async () => ({ success: true, message: "Generating.", data: { status: "pending" } }),
        headers: new Headers({ "content-type": "application/json" }),
      } as unknown as Response);

      await expect(reportService.downloadReport("a1")).resolves.toEqual({ status: "pending" });
    });

    it("surfaces an error envelope as ApiError", async () => {
      apiClient.getRaw.mockResolvedValue({
        ok: false,
        status: 404,
        json: async () => ({ success: false, message: "Not found.", errors: [] }),
        headers: new Headers({ "content-type": "application/json" }),
      } as unknown as Response);

      const error = (await reportService.downloadReport("a1").catch((e) => e)) as ApiError;

      expect(error).toBeInstanceOf(ApiError);
      expect(error.status).toBe(404);
    });

    it("surfaces an unreadable non-PDF body as ApiError", async () => {
      apiClient.getRaw.mockResolvedValue({
        ok: false,
        status: 500,
        json: async () => {
          throw new SyntaxError("not json");
        },
        headers: new Headers(),
      } as unknown as Response);

      const error = (await reportService.downloadReport("a1").catch((e) => e)) as ApiError;

      expect(error).toBeInstanceOf(ApiError);
      expect(error.message).toBe("The server returned an unreadable response.");
    });
  });
});

describe("userService (API_SPEC.md §8.0.1-8.0.4)", () => {
  it("POSTs signup with email/password", async () => {
    apiClient.post.mockResolvedValue({ id: "u1", email: "jane@example.com" });

    await userService.signup({ email: "jane@example.com", password: "correct-horse-battery" });

    expect(apiClient.post).toHaveBeenCalledWith("/api/v1/auth/signup", {
      email: "jane@example.com",
      password: "correct-horse-battery",
    });
  });

  it("POSTs signin with email/password", async () => {
    apiClient.post.mockResolvedValue({ id: "u1", email: "jane@example.com" });

    await userService.signin({ email: "jane@example.com", password: "correct-horse-battery" });

    expect(apiClient.post).toHaveBeenCalledWith("/api/v1/auth/signin", {
      email: "jane@example.com",
      password: "correct-horse-battery",
    });
  });

  it("POSTs signout with no body", async () => {
    apiClient.post.mockResolvedValue(null);

    await userService.signout();

    expect(apiClient.post).toHaveBeenCalledWith("/api/v1/auth/signout");
  });

  it("GETs the current user", async () => {
    apiClient.get.mockResolvedValue({ id: "u1", email: "jane@example.com" });

    await userService.getCurrentUser();

    expect(apiClient.get).toHaveBeenCalledWith("/api/v1/auth/me");
  });
});

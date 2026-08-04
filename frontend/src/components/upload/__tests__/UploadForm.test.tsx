// Component tests for UploadForm (TASK-7.9): preview-before-submit, upload,
// poll-to-terminal, rejection messaging, and advancing to the Analysis step
// on success.
import { render, screen, waitFor } from "@/test-utils";
import userEvent from "@testing-library/user-event";
import { UploadForm } from "../UploadForm";
import { ApiError } from "@/services/apiClient";
import { uploadService } from "@/services/uploadService";

const push = jest.fn();
let searchParams = new URLSearchParams();
jest.mock("next/navigation", () => ({
  useRouter: () => ({ push }),
  useSearchParams: () => searchParams,
}));

jest.mock("@/services/uploadService", () => ({
  uploadService: {
    uploadImage: jest.fn(),
    getImageStatus: jest.fn(),
  },
}));

const mockedService = uploadService as jest.Mocked<typeof uploadService>;

// jsdom doesn't implement the Blob URL APIs the preview image relies on.
beforeAll(() => {
  URL.createObjectURL = jest.fn(() => "blob:mock-preview-url");
  URL.revokeObjectURL = jest.fn();
});

function makeFile(name = "photo.jpg", type = "image/jpeg"): File {
  return new File(["fake-bytes"], name, { type });
}

async function selectFile(file: File): Promise<void> {
  const input = screen.getByLabelText("Select a photo to upload");
  const user = userEvent.setup();
  await user.upload(input, file);
}

async function submitPending(): Promise<void> {
  const user = userEvent.setup();
  await user.click(await screen.findByRole("button", { name: "Submit photo" }));
}

/** Select a file and confirm it, landing the form in the "uploading" flow. */
async function selectAndSubmit(file: File): Promise<void> {
  await selectFile(file);
  await submitPending();
}

beforeEach(() => {
  jest.clearAllMocks();
  searchParams = new URLSearchParams();
});

it("shows guidance before any file is selected", () => {
  render(<UploadForm />);

  expect(screen.getByText(/even, soft lighting/i)).toBeInTheDocument();
  expect(screen.getByText(/drop your front-facing photo here/i)).toBeInTheDocument();
});

it("previews the selected file and waits for confirmation before uploading", async () => {
  render(<UploadForm />);

  await selectFile(makeFile());

  expect(screen.getByAltText("Your selected photo")).toHaveAttribute(
    "src",
    "blob:mock-preview-url",
  );
  expect(screen.getByRole("button", { name: "Submit photo" })).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Retake" })).toBeInTheDocument();
  expect(mockedService.uploadImage).not.toHaveBeenCalled();
});

it("returns to the picker and discards the preview on Retake", async () => {
  const user = userEvent.setup();
  render(<UploadForm />);
  await selectFile(makeFile());

  await user.click(screen.getByRole("button", { name: "Retake" }));

  expect(screen.queryByAltText("Your selected photo")).not.toBeInTheDocument();
  expect(screen.getByLabelText("Select a photo to upload")).toBeInTheDocument();
  expect(mockedService.uploadImage).not.toHaveBeenCalled();
});

it("uploads the confirmed file and shows the resolved valid status", async () => {
  mockedService.uploadImage.mockResolvedValue({
    id: "image-1",
    validation_status: "valid",
    mime_type: "image/jpeg",
    file_size_bytes: 1024,
    created_at: "2026-07-28T00:00:00Z",
    guideline_checks: [
      { id: "facing", passed: true },
      { id: "lighting", passed: true },
      { id: "framing", passed: true },
      { id: "clear", passed: true },
      { id: "expression", passed: true },
      { id: "distance", passed: true },
    ],
  });
  mockedService.getImageStatus.mockResolvedValue({
    id: "image-1",
    validation_status: "valid",
    rejection_reason: null,
  });

  render(<UploadForm />);
  await selectAndSubmit(makeFile());

  await waitFor(() => expect(mockedService.uploadImage).toHaveBeenCalledTimes(1));
  await waitFor(() =>
    expect(screen.getByRole("status")).toHaveTextContent(/photo looks good/i),
  );
  expect(screen.getByRole("button", { name: "Continue to analysis" })).toBeInTheDocument();
});

it("navigates to the analysis step, carrying the image id, on Continue", async () => {
  mockedService.uploadImage.mockResolvedValue({
    id: "image-42",
    validation_status: "valid",
    mime_type: "image/jpeg",
    file_size_bytes: 1024,
    created_at: "2026-07-28T00:00:00Z",
  });
  mockedService.getImageStatus.mockResolvedValue({
    id: "image-42",
    validation_status: "valid",
    rejection_reason: null,
  });
  const user = userEvent.setup();

  render(<UploadForm />);
  await selectAndSubmit(makeFile());
  await waitFor(() => screen.getByRole("button", { name: "Continue to analysis" }));

  await user.click(screen.getByRole("button", { name: "Continue to analysis" }));

  expect(push).toHaveBeenCalledWith("/analysis?imageId=image-42");
});

it("also carries the questionnaire response id through, when present in the URL", async () => {
  searchParams = new URLSearchParams({ responseId: "resp-9" });
  mockedService.uploadImage.mockResolvedValue({
    id: "image-42",
    validation_status: "valid",
    mime_type: "image/jpeg",
    file_size_bytes: 1024,
    created_at: "2026-07-28T00:00:00Z",
  });
  mockedService.getImageStatus.mockResolvedValue({
    id: "image-42",
    validation_status: "valid",
    rejection_reason: null,
  });
  const user = userEvent.setup();

  render(<UploadForm />);
  await selectAndSubmit(makeFile());
  await waitFor(() => screen.getByRole("button", { name: "Continue to analysis" }));

  await user.click(screen.getByRole("button", { name: "Continue to analysis" }));

  expect(push).toHaveBeenCalledWith("/analysis?imageId=image-42&responseId=resp-9");
});

it("shows the specific rejection reason and offers to try another photo", async () => {
  mockedService.uploadImage.mockRejectedValue(
    new ApiError("Image is too small to analyze.", 422, [
      { field: "facing", code: "guideline_failed", message: "Image is too small to analyze." },
      { field: "lighting", code: "guideline_failed", message: "Image is too small to analyze." },
      { field: "framing", code: "guideline_failed", message: "Image is too small to analyze." },
      { field: "clear", code: "guideline_failed", message: "Image is too small to analyze." },
      { field: "expression", code: "guideline_failed", message: "Image is too small to analyze." },
      { field: "distance", code: "guideline_failed", message: "Image is too small to analyze." },
    ]),
  );

  render(<UploadForm />);
  await selectAndSubmit(makeFile());

  expect(await screen.findByRole("alert")).toHaveTextContent("Image is too small to analyze.");
  expect(screen.getByRole("button", { name: "Try another photo" })).toBeInTheDocument();
});

it("surfaces an upload-time rejection (e.g. unsupported format) as a clear error", async () => {
  // The rejection is asserted via the mocked service response (as the
  // backend would return it for a mismatched/oversized file) rather than an
  // actual unsupported file, since `userEvent.upload` itself enforces the
  // input's `accept` attribute and would silently skip a non-matching file.
  mockedService.uploadImage.mockRejectedValue(
    new ApiError("The uploaded file exceeds the maximum allowed size.", 413),
  );

  render(<UploadForm />);
  await selectAndSubmit(makeFile());

  expect(await screen.findByRole("alert")).toHaveTextContent(
    "The uploaded file exceeds the maximum allowed size.",
  );
  expect(mockedService.getImageStatus).not.toHaveBeenCalled();
});

describe("camera capture", () => {
  const stopTrack = jest.fn();
  const getUserMedia = jest.fn();

  beforeEach(() => {
    stopTrack.mockClear();
    getUserMedia.mockReset();
    Object.defineProperty(navigator, "mediaDevices", {
      configurable: true,
      value: { getUserMedia },
    });
  });

  it("shows a mode toggle defaulting to upload", () => {
    render(<UploadForm />);

    expect(screen.getByRole("button", { name: "Upload a photo" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    expect(screen.getByRole("button", { name: "Take a photo" })).toHaveAttribute(
      "aria-pressed",
      "false",
    );
  });

  it("starts the camera and shows a Capture button once access is granted", async () => {
    getUserMedia.mockResolvedValue({ getTracks: () => [{ stop: stopTrack }] });
    const user = userEvent.setup();

    render(<UploadForm />);
    await user.click(screen.getByRole("button", { name: "Take a photo" }));

    expect(await screen.findByRole("button", { name: "Capture" })).toBeInTheDocument();
    expect(getUserMedia).toHaveBeenCalledWith({ video: { facingMode: "user" }, audio: false });
  });

  it("shows a friendly error and lets the user switch back to upload when access is denied", async () => {
    getUserMedia.mockRejectedValue(new Error("Permission denied"));
    const user = userEvent.setup();

    render(<UploadForm />);
    await user.click(screen.getByRole("button", { name: "Take a photo" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(/couldn't access your camera/i);

    await user.click(screen.getByRole("button", { name: "Upload a photo" }));

    expect(screen.getByLabelText("Select a photo to upload")).toBeInTheDocument();
  });

  it("stops the camera stream when switching back to upload mode", async () => {
    getUserMedia.mockResolvedValue({ getTracks: () => [{ stop: stopTrack }] });
    const user = userEvent.setup();

    render(<UploadForm />);
    await user.click(screen.getByRole("button", { name: "Take a photo" }));
    await screen.findByRole("button", { name: "Capture" });

    await user.click(screen.getByRole("button", { name: "Upload a photo" }));

    expect(stopTrack).toHaveBeenCalled();
  });

  async function captureFrame(): Promise<void> {
    getUserMedia.mockResolvedValue({ getTracks: () => [{ stop: stopTrack }] });

    const context = {
      drawImage: jest.fn(),
      fillRect: jest.fn(),
      beginPath: jest.fn(),
      ellipse: jest.fn(),
      closePath: jest.fn(),
      clip: jest.fn(),
      save: jest.fn(),
      restore: jest.fn(),
      fillStyle: "",
    };
    jest.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(context as never);
    jest
      .spyOn(HTMLCanvasElement.prototype, "toBlob")
      .mockImplementation((callback) => callback(new Blob(["frame"], { type: "image/jpeg" })));

    const user = userEvent.setup();
    render(<UploadForm />);
    await user.click(screen.getByRole("button", { name: "Take a photo" }));
    await screen.findByRole("button", { name: "Capture" });

    const video = document.querySelector("video") as HTMLVideoElement;
    Object.defineProperty(video, "videoWidth", { configurable: true, value: 640 });
    Object.defineProperty(video, "videoHeight", { configurable: true, value: 480 });

    await user.click(screen.getByRole("button", { name: "Capture" }));
  }

  it("previews the captured frame and stops the camera, without uploading yet", async () => {
    await captureFrame();

    expect(screen.getByAltText("Your selected photo")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Submit photo" })).toBeInTheDocument();
    expect(stopTrack).toHaveBeenCalled();
    expect(mockedService.uploadImage).not.toHaveBeenCalled();
  });

  it("uploads the captured frame through the same pipeline as a file pick, once confirmed", async () => {
    mockedService.uploadImage.mockResolvedValue({
      id: "image-cam",
      validation_status: "valid",
      mime_type: "image/jpeg",
      file_size_bytes: 2048,
      created_at: "2026-07-28T00:00:00Z",
    });
    mockedService.getImageStatus.mockResolvedValue({
      id: "image-cam",
      validation_status: "valid",
      rejection_reason: null,
    });

    await captureFrame();
    await submitPending();

    await waitFor(() => expect(mockedService.uploadImage).toHaveBeenCalledTimes(1));
    expect(mockedService.uploadImage.mock.calls[0][0]).toBeInstanceOf(File);
    expect(
      await screen.findByRole("button", { name: "Continue to analysis" }),
    ).toBeInTheDocument();
  });
});

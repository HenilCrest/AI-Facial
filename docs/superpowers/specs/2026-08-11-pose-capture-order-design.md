# Design: Sequential Pose Capture Order + Face-Match Strengthening

**Date:** 2026-08-11
**Status:** Approved by client, implemented
**Touches:** Phase 2 seven-pose capture (backend `capture/service.py`, frontend `CapturePoseGrid.tsx`/`PoseSlotTile.tsx`) — overrides a previously-confirmed Phase 2 requirement

## 1. Background

The client asked for "even stronger" photo validation: poses should be uploadable "one after the other," starting from Front Face, and a later pose whose face doesn't match Front Face should be rejected with an error.

Investigation before implementing found two different situations:

1. **Cross-pose face-identity matching already existed.** `backend/app/modules/capture/pose_validation.py`'s `face_identity_consistent` check already compares every new pose submission against the capture set's other already-`VALID` poses (via facial-geometry ratios, within a "frontal" or "profile" pose family), rejecting a mismatch with "This photo's face doesn't match your {X} pose." It's a best-effort geometric proxy, not a dedicated face-recognition model — deliberately, to avoid a new dependency and its resource cost (`pose_validation.py`'s own module docstring). No code change was needed for this part; see §3.5 below for how order enforcement improves it "for free."
2. **Sequential order enforcement did not exist — and "any order" was an explicitly confirmed Phase 2 requirement** (P2-FR-003 / P2-03), not an oversight: `PHASE2_API_SPEC.md` stated "Poses can be completed in any order — no ordering validation exists anywhere," and the capture UI's own copy told users "Complete each pose in any order." Implementing what the client asked for meant overriding this confirmed requirement, not just adding a feature.

The client was told this directly and confirmed they wanted to override it.

## 2. Key clarifications from the client (recorded for future reference)

- **Order override confirmed:** the client explicitly chose to require Front Face first, then a fixed sequence, overriding P2-FR-003. This is a direct, informed product decision on a previously-confirmed requirement, not an inference.
- **Enforcement layer:** both frontend (UI only allows selecting the next-expected pose, or an earlier already-`VALID` one to redo) and backend (the API independently rejects an out-of-order submission) — consistent with this project's standing rule that validation is never client-side only.
- **Re-capture cascade:** if an earlier pose is replaced or removed after later poses are already `VALID`, those later poses are reset back to an incomplete state (their rows deleted) rather than left `VALID`/`REJECTED` against a photo that no longer exists — since they were validated, including cross-slot face-identity matching, against that now-replaced photo.
- **Cross-angle matching limitation accepted:** the existing face-identity check compares facial-geometry ratios, and profile photos (Left/Right Profile) use a completely different, non-comparable set of measurements than frontal photos (Front Face, Smile, 45°s) — a profile pose literally can't be geometrically compared against Front Face with the current approach. The client chose to accept this limitation rather than introduce a new face-recognition model/dependency: frontal-family poses (Smile, 45°s) get compared against Front Face once order is enforced (see §3.5); profile poses are compared only against each other; Top of Head has no comparable signature at all (unchanged, pre-existing).

## 3. Design

### 3.1 Fixed order

`FRONT_FACE → LEFT_PROFILE → RIGHT_PROFILE → LEFT_45 → RIGHT_45 → SMILE → TOP_OF_HEAD` — the existing `POSE_TYPES` display order (backend `app/db/models/pose_image.py`, frontend `config/poses.ts`), unchanged.

### 3.2 Backend enforcement (`capture/service.py::submit_pose`)

Before accepting a submission, `_next_expected_pose_type` computes the first pose (in `POSE_TYPES` order) that isn't yet `VALID`. If the submitted `pose_type`'s index is later than that, the submission is rejected with `409 POSE_OUT_OF_ORDER` ("Please complete {pose} first"). Submitting the current next-expected pose (first attempt or retry after rejection) is allowed, as is submitting an *earlier*, already-`VALID` pose (redoing it).

### 3.3 Cascade reset (`_reset_later_slots`, used by both `submit_pose` and `remove_pose`)

When an earlier, already-`VALID` pose is replaced or removed, every pose later than it (in `POSE_TYPES` order) is deleted — reusing the existing CAS-guarded `delete_pose_image_if_not_validating` helper per slot, so a later slot that happens to be mid-validation at that moment is safely skipped (superseded, not corrupted) rather than deleted out from under an in-flight pipeline run. A deleted slot reports `PENDING` on the next fetch, identical to an untouched slot — no new status value introduced.

### 3.4 Frontend gating (`CapturePoseGrid.tsx`, `PoseSlotTile.tsx`)

`isPoseSelectable` (reusing the pre-existing `firstIncompletePose` helper, previously only used to pick the initial selection) determines which slots are clickable: the next-expected pose, or an earlier already-`VALID` one. Later slots render `disabled`, with a "Locked" status label and a `title` tooltip ("Complete {pose} first.") explaining why. Intro copy changed from "Complete each pose in any order" to "Capture each pose in order, starting with Front Face."

### 3.5 Face-identity matching — no logic change

`face_identity_consistent` is untouched. Its existing behavior (compare against every already-`VALID` sibling in the same pose family) now effectively becomes "compare against Front Face" for the frontal family (Smile, 45°s), because order enforcement guarantees Front Face is always `VALID` before any of those can be submitted — it's always in the comparison set. Profile poses remain comparable only to each other (§2's accepted limitation); Top of Head remains unassessed (pre-existing, unrelated to this change).

### 3.6 Documentation

`PHASE2_PRD.md` §21.2 (and its acceptance-criteria table row, P2-FR-003), `PHASE2_API_SPEC.md` §6.2 and its Final Consistency Pass, and `PHASE2_REQUIREMENTS_ANALYSIS.md`'s P2-03 row and user-journey diagram are all amended to record this as an explicit, dated client override — original text struck through/annotated, not deleted, so the history of what was confirmed and when is preserved. `PHASE2_TASKS.md` and `PHASE2_ARCHITECTURE.md`'s historical "readiness checklist" mentions of "any order" are left as-is (they describe what was true when Phase 3's implementation task was completed, not a currently-asserted behavior spec) — consistent with this project's "additive cross-referencing over rewrites" convention for completed historical records.

## 4. Out of scope

- A dedicated face-recognition/embedding model for cross-angle (profile-vs-frontal) identity matching (§2, explicitly declined).
- Any change to `TOP_OF_HEAD`'s identity assessment (still unassessed — pre-existing, unrelated).
- Calibrating the identity check's tolerance thresholds (`identity_max_ratio_deviation`) — still an open item (`BLK-06`), unaffected by this change.

## 5. Testing

- Backend (`tests/modules/capture/test_service.py`, `TestPoseOrderEnforcement` + `TestRemovePose` additions): first submission must be Front Face; submitting the next-expected pose succeeds; skipping ahead is rejected with `POSE_OUT_OF_ORDER`; retrying a rejected next-expected pose is allowed; redoing an earlier `VALID` pose resets later `VALID` slots but not earlier siblings; a later slot mid-`VALIDATING` is safely skipped by the cascade, not corrupted (both via replace and via remove).
- An existing test (`test_duplicate_photo_across_slots_is_rejected_and_not_uploaded`) and a P0 security/concurrency test (`test_concurrent_pose_upload_volume.py`, P2-SEC-004) were adapted: the former to submit poses in valid order (its actual subject, cross-slot duplicate detection, is pose-family-agnostic), the latter to keep its real-multi-connection/no-cross-contamination coverage while respecting the new sequential dependency between pose submissions (each pose's thread now waits for the previous one to resolve before submitting, instead of all seven racing to submit at the same instant).
- Frontend (`CapturePoseGrid.test.tsx`): a later pose can't be selected (disabled, correct `title`, "Locked" label) and selection doesn't move; the actual next-expected pose is selectable; an earlier already-valid pose is selectable (redo).

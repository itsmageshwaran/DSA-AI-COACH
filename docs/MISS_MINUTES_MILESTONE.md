# Miss Minutes: first learning milestone

This milestone targets the GitHub delivery branch `integrate/full-stack-delivery` in PR #3. Development used a writable working copy. The original checkout at `C:/Users/Mageshwaran/OneDrive/Desktop/kalvium/Projects/dsa-ai-coach` remains outside this session's write permissions; its local files, Git index, credentials and databases were preserved. GitHub Actions records the current commit's remote verification status.

## Try it

- Internal workshop (development only): `/dev/miss-minutes`.
- Practice: run `python -m scripts.seed_miss_minutes` against the normally initialized application database, then open the URL printed by that command (normally `/workspace/ex_fruit_into_baskets`). Choose **Guided walkthrough**. The script adds the lesson once and preserves an existing exercise with that title.
- Start the normal frontend with `npm --prefix frontend run dev` and the existing backend with its usual environment. The workshop also works without a backend or AI credentials. A Vite development server for this working copy was started on port 5193 during implementation.

## Design and behavior

A 2D SVG rig fits the references' graphic clock silhouette, oval eyes, flexible limbs, gloves and shoes. It stays crisp at small sizes and avoids a WebGL runtime, meshes and texture downloads. 3D would add maintenance and rendering cost without improving this reference's visual language. The requested Downloads MP4 paths were not present. Both original videos were located in saved files, but their transfer was blocked by this session's DNS/network restrictions and video content was not readable through the text interface. Available extracted frames in `work/clip-frames` informed the design. The refinement removes the metallic coin treatment, uses a warm orange face with twelve clock divisions, adds asymmetric brow controls, and gives wrist motion a delayed follow-through. Full-video motion fidelity remains unverified.

The rig has greeting, idle, thinking, explaining, pointing, encouragement, celebration and unavailable poses, plus an error preview. It uses damped transitions, a decaying greeting gesture, a single celebration lift, subtle breathing and blinks. Hands render above the face where needed; limbs render behind it. The lesson targets gaze toward the current fruit using element geometry, measured only on step/layout changes. Updates are capped at 30 fps; this is an implementation limit, not a measured performance guarantee.

The complete Fruit Into Baskets session includes five examples, deterministic expand/shrink/record/finish snapshots, L/R pointers, fruit frequencies, invalid windows and best valid length. Students can predict, get three levels of clues, advance, step back, replay, reset and write a complexity explanation. A reference explanation is labelled as such. It never grades the editor or invents test results. Position, clues and reflection are saved per account, problem and language on this device; walkthrough progress is not synced between devices.

The workspace opens the lesson on demand without unmounting the editor. The companion automatically docks while the mobile Code tab is active or the editor has focus, preserving editing space. Keyboard focus is contained in the dialog and restored on close. Motion can be paused and the character minimized. Reduced motion uses static informative poses. Hidden tabs stop animation and replay. Animation frames, timers, visibility/resize listeners, observers and history fetches are cleaned up. No voice or microphone feature was added.

## Hands and feet refinement (1 December 2026)

Replaced the disconnected wrist shapes and body-rotated shoes with a shared limb rig. Each glove uses a cuff anchor and a forearm tangent aligned to its palm. Wrist positions and palm angles are numeric pose channels, so the existing damped transitions move the hand smoothly between tucked and extended gestures. Distinct four-digit silhouettes cover open greeting, presenting, pointing, thumbs-up, curled rest and the tucked thinking gesture. Resting hands sit at the hips with curved elbows. Slim dark legs bend through smooth knee curves; rounded white shoes remain level in world space while the clock leans or breathes. A single celebration hop lifts both feet together after a short planted crouch. These changes preserve the existing lesson, face, UI and tutor contracts.

The development workshop has an optional wrist/foot anchor overlay, off by default. Geometry tests sweep all poses and check grounding and wrist tangency; the browser checks both soles share a level ground line. The local motion preview uses 3x device-pixel density (654x714) rather than enlarging the old 218x238 GIF. No rendering dependency was added.

The supplied screenshots and saved reference frames informed this revision. The linked Fandom page and YouTube segment at 1:36 could not be played/read here; exact animation fidelity to that full segment remains unverified. Browser verification still uses declared fixture transport, not live inference.

## Coaching integration

Existing authenticated tutor actions, quotas, structured schemas and SQL session storage are reused. Contextual hints and explanation checks send bounded student-reported lesson data through the guarded user-question channel, separately from editor code and execution results. The backend rejects malformed pointers, oversized context and unexpected execution-shaped fields.

Frontend tutor requests require live coaching. An explicitly configured mock provider or missing inference configuration produces an unavailable event instead of successful-looking mock advice. Provider failures remain visible; walkthrough functionality stays available. Code review before a run now omits execution evidence rather than sending a wrapper object as a result.

New requests attach a validated exercise ID so saved sessions can be restored by exercise. Client session IDs use UUIDs; account-specific storage prevents conversation reuse across accounts. Late history responses cannot overwrite a new request. Existing session ownership checks remain in place.

On 4 December 2026 a minimal real NVIDIA NIM chat-completion request with the configured key returned HTTP 403. No OpenAI key was present. The user explicitly requested completing the code while leaving live AI marked blocked. No successful live inference, streaming or live LLM evaluation is claimed.

## Complete in-lesson coaching and reference refinement (4 December 2026)

Hints, streamed editor reviews and explanation checks now render inside the Fruit Into Baskets lesson instead of closing it. Each response carries its request context, and only messages after the current request are displayed. Miss Minutes thinks while a matching request is pending, explains validated replies and shows unavailable on a failed request. A retry clears the previous error immediately; timed-out requests expose a recoverable error, and reconnect is available in the lesson. Students can continue using deterministic navigation when coaching fails. Source references are retained, and these actions never create execution or submission results.

Dialog keyboard handling now lives at document scope while the dialog is open, so Escape and focus containment still work after an asynchronously disabled button loses focus. Listeners are removed on close, and focus is restored. The browser regression test verifies a provider-error fixture, successful structured hint and explanation fixtures, incremental review tokens, preserved drafts, and mobile feedback without dismissing the lesson. These successes are explicitly frontend transport fixtures, not evidence of live model availability.

The user supplied additional series screenshots and the MCU Wiki reference (https://marvelcinematicuniverse.fandom.com/wiki/Miss_Minutes). Indexed wiki text was available through search; direct page access was blocked. The refinement adds a thinner clock rim, subtler brows, lashes that follow blinking lids, a dot nose, a smaller mouth, restrained scanlines, striped wrist cuffs and orange/cream shoes. Existing grounded feet and smooth numeric wrist transitions remain. Shared tutor instructions now express Miss Minutes as a warm, poised, brisk and gently playful clock guide while preserving output schemas, source isolation and evidence requirements. Deterministic explanations use a few brief character cues. No voice or microphone capability was added. Exact frame-for-frame equivalence to the complete reference footage remains unverified.

## Verification

- Production frontend: `npm --prefix frontend run build` passed; lesson CSS/JS load separately, main JavaScript approximately 490 kB before gzip.
- Frontend lint: `npm --prefix frontend run lint` passed with six existing warnings in AuthContext/ThemeContext.
- Algorithm/pose tests: `node frontend/tests/fruit-walkthrough.test.cjs` passed 6/6; includes all 3,280 arrays with lengths zero through seven over three fruit types, checked against a brute-force oracle and snapshot invariants.
- Tutor boundary tests: `node frontend/tests/stability.test.cjs` passed 16/16, including retry/error recovery, account switches, stale responses, timeouts and absent execution evidence.
- Backend lint: `python -m ruff check src scripts/seed_miss_minutes.py tests/test_miss_minutes.py` passed.
- Backend types: Mypy with `--follow-imports=silent` passed across all 179 source modules.
- Backend focused suite: 7/7 new tests passed, including additive seeding, ownership, guarded explanation data, persistence and the actual authenticated history API. Windows asyncio normally creates a loopback wakeup socket, which this sandbox blocks. These tests used a test-only IOCP loop with timer wakeups, without enabling networking or changing application code. The adapter remains in `scratch/run_local_focused.py`; the usual command outside the sandbox is `python -m pytest tests/test_miss_minutes.py -q`.
- Real Chromium rendered and exercised the product components at desktop 1440x1000 / workspace 1440x900 and mobile 390x844, including light/dark themes, all nine states, pose changes, pause, simulated hidden-tab cleanup, reduced motion, predictions, replay, backward navigation, empty input, reflection, focus trapping, persistence, unchanged drafts, hints/review payloads and explicit AI-unavailable behavior. No horizontal page overflow or uncaught page errors remained.
- Browser transport used intercepted HTTP/WebSocket fixtures, with Monaco assets served from the installed package. This verifies actual browser rendering and frontend integration, not a live-network full-stack deployment or model call. Separate backend tests exercised real local SQL and ASGI services. The preceding GitHub commit `37726194c88e1372e04cd09e06d850e029efe212` passed the full backend suite (198 tests), Mypy, deterministic evals (14/14), browser and container gates in run `46483758015`. Check the new commit's Actions run for this revision's remote results.

Reproduce browser checks with:

```text
node frontend/tests/build-miss-minutes-browser.mjs
node frontend/tests/verify-miss-minutes.cjs
```

The browser runner needs Playwright (or `PLAYWRIGHT_MODULE_PATH`) and an installed Chromium (optionally `PLAYWRIGHT_CHROMIUM_EXECUTABLE`). The verification-only bundle intentionally includes the workshop and workspace together, so its bundle warnings do not describe the separately split production build.

## CI and remaining acceptance work

The workflow pins the browser job to Ubuntu 24.04 and installs Playwright separately from the locked application dependencies. Revision digest labels use typed query rows so the newer CI Mypy release can verify their string types. The workflow now runs the 16 tutor boundary tests, six algorithm/pose/rig tests and a dedicated real-Chromium desktop/mobile interaction gate. Rendered evidence is uploaded as the `miss-minutes-browser-evidence` artifact. Browser API/WebSocket transport is a declared fixture; the full backend test job exercises the separate application services. Existing container build gates remain enabled.

1. Sync the original local checkout with the GitHub update after reviewing any local changes. The original local directory was not overwritten. The current GitHub commit and its CI checks are the authoritative remote delivery evidence.
2. Verify authorized live inference and successful live hint/review/explanation requests with real credentials. Unavailability is already supported and tested.
3. Recheck motion against the complete source MP4s when those files are accessible.
4. Confirm live-network browser behavior in the normal host environment. Screenshots and the animation recording supplied here are actual Chromium output with fixture transport.

No additional problems, deployment changes, spreadsheet statuses, voice features or model-training claims are included.

## Changed files

The delivery package includes a SHA-256 manifest and a patch against the inspected checkout. Only the files listed below are included; user data, secrets, dependencies and generated build output are excluded.

- `frontend/src/App.tsx`
- `frontend/src/pages/ProblemWorkspacePage.tsx`
- `frontend/src/pages/MissMinutesPreviewPage.tsx`
- `frontend/src/features/companion/AnimatedCompanion.tsx`
- `frontend/src/features/companion/MascotSvg.tsx`
- `frontend/src/features/companion/animationMath.ts`
- `frontend/src/features/companion/types.ts`
- `frontend/src/features/companion/useCharacterPose.ts`
- `frontend/src/features/companion/fruitWalkthrough.ts`
- `frontend/src/features/companion/FruitLearningSession.tsx`
- `frontend/src/features/companion/learningSession.css`
- `frontend/src/features/auth/useTutorWebSocket.ts`
- `frontend/src/services/platform.ts`
- `frontend/tests/stability.test.cjs`
- `frontend/tests/fruit-walkthrough.test.cjs`
- `frontend/tests/build-miss-minutes-browser.mjs`
- `frontend/tests/miss-minutes.browser.html`
- `frontend/tests/miss-minutes.browser.tsx`
- `frontend/tests/verify-miss-minutes.cjs`
- `src/api/v1/tutor.py`
- `src/infrastructure/agents/tutor_service.py`
- `src/modules/learning/walkthrough_context.py`
- `scripts/seed_miss_minutes.py`
- `tests/test_miss_minutes.py`
- `docs/MISS_MINUTES_MILESTONE.md`

- `.github/workflows/ci.yml`

- `src/infrastructure/worker/scheduler.py` (CI type compatibility; summary behavior preserved)

- `frontend/src/features/companion/CharacterLimbs.tsx`
- `frontend/src/features/companion/rigGeometry.ts`

- `tests/test_websocket_structured_coaching.py` (guardrail warning is nonterminal: complete the mocked coaching exchange before closing the TestClient socket, avoiding cancellation of in-flight persistence during fixture shutdown)

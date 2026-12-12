# Project Progress — Smart Vision Assistant

| Phase | Name | Status |
|---|---|---|
| 1 | Planning and project setup | ✅ Done |
| 2 | Python environment and dependencies | ✅ Done |
| 3 | Flask backend and frontend | ✅ Done (live camera must be checked by you in Chrome/Edge) |
| 4 | Object detection | ✅ Done |
| 5 | Scene description | ✅ Done |
| 6 | OCR and text reading | ✅ Done |
| 7 | Voice assistant | ✅ Done (real microphone must be checked by you in Chrome/Edge) |
| 8 | Agentic orchestration | ✅ Done |
| 9 | RAG | ✅ Done |
| 10 | Safety validation | ✅ Done |
| 11 | Integration and testing | ✅ Done: 50 tests pass |
| 12 | Documentation and demo | ✅ Done |

**Not verified by me:** the live webcam and the microphone. The preview browser I used for
testing blocks camera and microphone access. Both error paths (permission denied) were tested
and show clear messages. Please run the check in "Manual checks for you" at the end.

---

## Phase 1 — Planning and project setup (2026-12-11)

### Environment inspection
- Windows 11 Home 64-bit (build 10.0.26300)
- CPU: Intel Core i9-13900H, 14 cores / 20 threads
- GPU: Intel Iris Xe (integrated); no NVIDIA, no CUDA
- RAM: 31.7 GB total (~11.8 GB free at check time). This is more than the 16 GB stated in
  the brief.
- Python 3.11.8 is the default for `py`. Python 3.14 is also installed and is **not** used,
  because many AI wheels do not support it yet.
- pip 24.0, git 2.52.0
- Project folder `E:\Smart Vision` was **empty**, so nothing was overwritten.
- Free disk on E: about 171 GB

### Completed tasks
- Created the modular folder structure (backend packages, frontend, knowledge_base, models,
  data, uploads, tests).
- Wrote the architecture and design decisions in README.md.
- Wrote `config.py`: central paths, upload limits, confidence thresholds, step limit, and the
  disclaimer. Every value can be overridden with an environment variable.
- Wrote `requirements.txt` (planned packages only, nothing installed), `.gitignore`, and
  `.env.example`.
- Added a standard-library test, `tests/test_phase1_structure.py`.

### Files created
`config.py`, `requirements.txt`, `README.md`, `PROJECT_PROGRESS.md`, `.gitignore`,
`.env.example`, `backend/__init__.py`, `backend/{agents,api,llm,rag,safety,speech,tools,vision}/__init__.py`,
`tests/test_phase1_structure.py`, `.gitkeep` files in empty folders.

### Dependencies installed
None (by design for Phase 1).

### Tests performed
- `py -3.11 -m unittest discover -s tests -v`: **6/6 passed** (Python version, folders, files,
  backend packages import, config values, .gitignore entries).

### Decisions and open questions for later phases
1. **Object detector delivery (Phase 2/4).** There are two options:
   - A: Download a ready-made YOLO **ONNX** file (~10–12 MB). Run it with `onnxruntime`. There
     is no PyTorch. This option is light.
   - B: Install `ultralytics` and CPU `torch` (~250 MB+ download). Export to ONNX ourselves.
     This option is heavier but standard.
   The recommendation is A if a trustworthy source is available; otherwise B. We will ask
   before downloading.
2. **Vision-language model.** It is not in the core plan. The 32 GB RAM could run a small VLM
   (for example a ~2 GB model), but answers would be slow on the CPU (tens of seconds).
   Captions could also hallucinate. It is an optional add-on only after you approve.
3. **Speech recognition privacy.** Browser SpeechRecognition in Chrome or Edge uses a cloud
   service. Offline Vosk (~40 MB model) is a possible later alternative.
4. **RAG.** We start with TF-IDF/keyword retrieval. ChromaDB plus embeddings are only added if
   that is not good enough.

### Pending
- `app.py` (Flask entry point) is planned for Phase 3. It was not created yet, so there is no
  non-working stub.
- Virtual environment and package installation (Phase 2).
- All AI features (Phases 4–10).

### Next phase
Phase 2: Create `.venv` with Python 3.11. Install the light packages from requirements.txt.
Verify the imports. Decide on the detector delivery option.

---

## Phases 2–12 (2026-12-11)

The user approved running all remaining phases without stopping between them.

### Phase 2 — Environment and dependencies
- Created `.venv` with Python 3.11.8 and upgraded pip to 26.3.1.
- Installed: flask 3.1.3, pydantic 2.14.4, numpy 2.2.6, opencv-python-headless 5.1.0.95
  (rapidocr also installed opencv-python 5.1.0.95), onnxruntime 1.32.0 (CPU provider),
  rapidocr-onnxruntime 1.4.4, pytest 9.2.0. The install took 125 s. The venv is about 340 MB.
- All imports were verified.
- **Detector decision:** Option A, with no PyTorch. The model is YOLOX-S ONNX (35.9 MB) from
  the official OpenCV Model Zoo on Hugging Face (Apache-2.0). It downloaded in 7 s.
  - SHA256: `c5c2d13e…998063`
  - Input: 1×3×640×640. Output: 1×8400×85.
- Test photos: `bus.jpg` and `zidane.jpg` from the Ultralytics GitHub repository, stored in
  `tests/assets/`.

### Phase 3 — Flask backend and dashboard
- `app.py` uses an app factory, an 8 MB upload limit with a JSON 413 error, JSON 404/500
  errors, and loads the models at start.
- `backend/api/routes.py` provides `/api/health`, `/api/assist`, `/api/detect` and `/api/ocr`.
  `schemas.py` uses Pydantic to validate `task` and `query`.
- `backend/vision/image_io.py` checks the extension, MIME type and size, decodes the image
  with OpenCV (fake images are rejected), enforces a minimum size, and shrinks images larger
  than 1920 px.
- Dashboard (`index.html`, `style.css`, `app.js`):
  - status lights for backend, camera and voice
  - Start, Stop, Switch and Capture camera buttons, plus Upload Image
  - Describe, Read Text and Check Hazards buttons, and a question box
  - voice start/stop, Stop Speaking, high contrast, audio toggle, Clear Results
  - the last analysed image with boxes drawn, an objects table, OCR text with Read Aloud,
    guidance, the agent trace and the safety checks
  - keyboard shortcuts and `aria-live` results
- Switch Camera is enabled only when more than one camera is found.

### Phase 4 — Object detection (`backend/vision/detector.py`)
- YOLOX decoding (grid and stride), letterbox to 640, and class-aware NMS with OpenCV.
- Results on real images:
  - bus.jpg: bus 0.94, people 0.91 / 0.89 / 0.89 / 0.54 (correct)
  - zidane.jpg: 2 people at 0.92 / 0.91 and a tie at 0.60 (correct)
  - a blank image gives no detections
- Speed: about 50 ms when warm, about 200 ms on the first call.
- A missing model file raises `ModelUnavailableError`. The API reports it and the app keeps
  running.

### Phase 5 — Scene description (`backend/vision/scene.py`)
- Position comes from the box centre in thirds (left / ahead / right). Objects are grouped
  and counted.
- Confidence of 0.60 or more is stated plainly. 0.35 to 0.60 is said as "Possibly …".
  Detections below 0.35 are dropped.
- A box covering 25% or more of the view is said as "appears close in the camera view". It is
  never a distance.
- Hazard cues have three levels (high, medium, low): vehicles, sharp objects, large objects
  ahead, animals, traffic lights and stop signs.
- A single object that is already announced as a hazard is not repeated in the description.
- Fixed during testing: a group mixing confident and uncertain detections used to say
  "Possibly 4 people". It now says "3 people are visible … Possibly 1 more person on the left."

### Phase 6 — OCR (`backend/vision/ocr.py`)
- RapidOCR has its models bundled, so nothing extra is downloaded. Pieces of text on the same
  line are merged.
- Results:
  - rendered sign: "EXlT - Platform 2 / Mind the step" (the I was misread as l, a real OCR
    limit)
  - bus photo: Spanish advert text
  - blank image: nothing
- Speed: about 1–3 s per image.
- Fixed during testing: garbled words at confidence 0.6–0.7 were being read out. The
  threshold was raised to 0.75, and the answer now says how many unclear pieces were skipped.

### Phase 7 — Voice
- Browser SpeechSynthesis for output. Read Aloud and Stop Speaking buttons, and an audio
  on/off toggle that is remembered.
- SpeechRecognition (continuous, restarts automatically).
  - These commands are handled in the browser: "stop speaking", "stop listening",
    "capture image".
  - Everything else goes to the orchestrator, which classifies the intent.
  - The assistant ignores its own voice while it is speaking.
- If the browser has no SpeechRecognition, or the microphone is denied, the app shows a clear
  message and the buttons and keys keep working.

### Phase 8 — Agentic orchestration (`backend/agents/`, `backend/tools/registry.py`)
- Agents: Vision, Scene Understanding, OCR, Accessibility/RAG and Safety Validation. Each one
  wraps a real tool.
- The orchestrator:
  1. classifies the intent (button, keyword, or "how/why…" question patterns),
  2. builds the initial plan,
  3. runs a loop of at most `MAX_AGENT_STEPS = 4` tool calls,
  4. adapts the plan after each step (see the README table),
  5. records a trace of every step,
  6. always runs the Safety Validation Agent at the end.
- Fixed during testing:
  - a duplicate RAG step was queued (it is now skipped when one is already queued)
  - "how do I read a medicine label" was sent to OCR (it now counts as a question)

### Phase 9 — RAG (`knowledge_base/`, `backend/rag/retriever.py`)
- 7 guidance documents, split into 29 passages at "##" sections.
- BM25 ranking with stop-words and light plural stemming.
- Detected labels are expanded into search words (for example knife → "sharp knife").
- A minimum score means unrelated questions return nothing, and the assistant then says it
  has no guidance on that.
- Fixed during testing: vehicle hazards were retrieving the traffic-light passage first.

### Phase 10 — Safety validation (`backend/safety/validator.py`)
- Six rules: evidence, distance, assurance, priority, separation and fallback. Removed
  sentences are reported with the reason.
- Answers with hazards end with "Please confirm with your cane, guide dog or another person."
- A hazard check with no hazards never says "clear". It says objects it cannot recognise may
  still be present.

### Phase 11 — Testing
- `.\.venv\Scripts\python.exe -m pytest` gives **50 passed** (plus 34 subtests) in about 11 s.
  - `test_phase1_structure.py`: structure and config
  - `test_vision.py`: real detector, OCR and scene on real images; image validation; missing
    model
  - `test_agents_rag_safety.py`: retrieval relevance, the validator rules, intents, adaptive
    plans, the 4-step limit
  - `test_api.py`: every endpoint, bad task, fake image, GIF rejected, 9 MB upload gives 413,
    JSON 404
- Browser test in the built-in preview:
  - the dashboard loads and the backend shows connected
  - upload, Describe, Read, Hazards and Ask all work, and the boxes are drawn
  - the agent trace and safety list render
  - high contrast and the narrow mobile layout work
  - simulated voice commands go to the right intent, and Stop Speaking works
  - camera and microphone denial show clear messages
  - the server log has no errors

### Phase 12 — Documentation
- The README now covers quick start, features, architecture, the adaptation table, the safety
  rules, the API, the folder guide, a demo script, limitations and future work.
- `scripts/download_model.py` downloads the model again and verifies its SHA256.
- `requirements.txt` lists the tested versions.

### Files created or modified (phases 2–12)
- `app.py`, `pytest.ini`, `requirements.txt`, `README.md`, `.env.example`, `config.py` (OCR
  threshold 0.75), `scripts/download_model.py`
- `backend/agents/{agents,orchestrator}.py`, `backend/api/{routes,schemas}.py`,
  `backend/tools/registry.py`, `backend/vision/{image_io,detector,scene,ocr}.py`,
  `backend/rag/retriever.py`, `backend/safety/validator.py`,
  `backend/{llm,speech}/__init__.py` (documented as unused)
- `frontend/templates/index.html`, `frontend/static/css/style.css`,
  `frontend/static/js/app.js`, `frontend/static/assets/logo.svg`
- `knowledge_base/01…07_*.md`
- `tests/{__init__,conftest,test_vision,test_agents_rag_safety,test_api}.py`,
  `tests/assets/{bus,zidane}.jpg`
- `models/yolox_s.onnx` (git-ignored)

### Manual checks for you
1. Run `.\.venv\Scripts\python.exe app.py` and open http://127.0.0.1:5000 in Chrome or Edge.
2. Start Camera and allow access. The preview should appear and the Camera light should turn
   green.
3. Press Capture, then Describe Scene. You should hear the result.
4. Start Voice Assistant, allow the microphone, and say "describe the scene".
5. If you have two cameras, Switch Camera should toggle between them.

### Pending / possible next steps
- The manual camera and microphone check above.
- The optional enhancements listed in README section 8.

---

## Telugu voice support (2026-12-11)

### What was added
- **Language choice:** a Voice language selector (English / తెలుగు). It is remembered, and it
  is sent to `/api/assist` as `lang` (validated by Pydantic: `en` or `te`).
- **`backend/i18n/telugu.py`:**
  - Telugu names for all 80 COCO objects, positions (ఎడమ వైపు / ముందు / కుడి వైపు) and
    system messages
  - templates that mirror every English scene, hazard and note sentence
  - a Telugu exact-distance pattern
- **`scene.py`:** produces `sentences_te` aligned with `sentences`, and a `message_te` for
  every hazard.
- **Safety validator:** validates the English sentence and keeps or drops its Telugu twin with
  it. It also checks the Telugu twin for exact distances. It returns `answer_te` and speech
  segments, and OCR text keeps its own language.
- **Orchestrator:**
  - Telugu intent keywords (question / read / hazards / describe) using substring matching,
    because regex `\b` does not work with Telugu vowel signs
  - notes are (English, Telugu) pairs
  - a Telugu question is kept out of the English hazard search
- **RAG:** `knowledge_base/te/` holds Telugu versions of all 29 sections. They are matched by
  file name and English heading. Telugu queries use BM25 over 4- and 6-letter word prefixes,
  with Telugu stop-words and a minimum score of 3.0.
- **Frontend:**
  - picks a voice for each segment's language, preferring Edge's "Natural" Telugu voices
  - shows the Telugu answer, with the English below it
  - Telugu hazards and guidance
  - `te-IN` speech recognition
  - Telugu local commands (ఆపు, వినడం ఆపు, ఫోటో తీయి)
  - Telugu UI phrases
  - a clear warning plus English speech when the browser has no Telugu voice

### Checks
- Windows voices on this PC are English only: David, Zira and Mark (registry checked).
  The preview browser had no voices at all.
- Retrieval check: unrelated Telugu questions (weather) return nothing.
  - "అత్యవసర…" → Emergencies
  - "రోడ్డు ఎలా దాటాలి" → Crossing a road
  - "కత్తి జాగ్రత్త" → Sharp objects (after adding జాగ్రత్త as a stop-word)
- Fixed: "వాటిలో కనీసం ఒకటి" is now "వారిలో కనీసం ఒకరు" for people.
- `tests/test_telugu.py` adds 10 tests: names cover all classes, every knowledge-base section
  has Telugu, aligned scene sentences, Telugu intents, Telugu retrieval, the orchestrator in
  Telugu, OCR language segments, the validator dropping Telugu twins and distances, and the
  API `lang` field. **Total: 60 passed.**
- Browser preview:
  - Telugu answer, hazards and guidance render with a Telugu font
  - simulated Telugu voice question → Telugu Emergencies tip
  - "No Telugu voice found" warning shown

### Not verified (needs you)
- Actual Telugu audio in Microsoft Edge (online Shruti / Mohan voices), and Telugu speech
  recognition with a real microphone.
- Telugu sentence quality: please have a native speaker review `backend/i18n/telugu.py` and
  `knowledge_base/te/`.

---

## UI redesign: landing page and dashboard (2026-12-11)

### What changed
- **New landing page at `/`.** It was built with the scroll-craft skill in "continuous world"
  mode (brief in `scrollcraft/builds/sightline/BRIEF.md`).
  - Six waypoints through one real photo: Blur, Objects, Caution (the peak), Text, Telugu,
    Start.
  - The detection boxes, confidences, OCR text and spoken lines are the project's real output.
  - Signature control, "Close your eyes": hold Space and the page goes dark and speaks the
    real answer for that frame.
  - Images are colour grades of `bus.jpg` made by `scripts/build_landing_assets.py`. Nothing is
    generated, and no paid service is used.
- **Dashboard moved to `/app` and redesigned.**
  - dark signage theme matching the landing page
  - Describe, Read and Check Hazards come first, with results in a sticky column on the right
  - status pills, viewfinder corners on the camera
  - The high-contrast mode is kept, and all IDs and labels are unchanged.

### Checks
- `tests/test_landing.py` (3 tests): routes, and that quoted detections and spoken lines match
  live model output. The test caught a real issue: after darkening the blur frame, the
  assistant's answer on it changed to "I could not confidently identify any objects in this
  view.", and the page was updated to that. **Total: 63 passed.**
- scroll-craft harness on desktop 1440x900, phone 390x844 and reduced motion:
  - all 6 legs reach full opacity
  - every text block clears 4.5:1 contrast at its worst frame
  - the worldflight structure checks pass
- The harness reports "dead scroll" stretches. It measures only video clips, crossfades and text
  timing, not the page's own camera, so this was checked by eye on the contact sheets.
- Dashboard checked in the browser preview at desktop, in high-contrast mode and at phone size,
  with a real Describe result.

### Not verified
- Real speech output of "Close your eyes" (the preview browser has no voices), and touch
  scrolling on a real phone.

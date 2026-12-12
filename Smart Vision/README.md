# AI-Powered Smart Vision Assistant for Visually Impaired People

College hackathon project — domain: **AI and Automation**.

A locally running web app. It uses the camera to detect objects, describe the scene in simple
spoken sentences, read printed text aloud, and give cautious hazard alerts. An agent
orchestrator decides which AI tools to run for each request, adapts its plan to what it finds,
and passes every answer through a safety validator. All AI runs on the local CPU. There are no
paid APIs and no cloud AI.

> **Safety notice:** This is an assistive prototype. It is **not** a replacement for a white
> cane, guide dog, or human assistance. It cannot measure exact distances, cannot detect
> stairs, doors or kerbs, and does not guarantee collision detection.

**Status:** All 12 phases are implemented and tested, plus Telugu voice support. 63 automated tests pass. See
[PROJECT_PROGRESS.md](PROJECT_PROGRESS.md).

---

## 1. Quick start (Windows PowerShell)

Run these one-time setup commands from the project folder:

```powershell
cd "E:\Smart Vision"
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts\download_model.py
```

Run the app:

```powershell
.\.venv\Scripts\python.exe app.py
```

Open **http://127.0.0.1:5000/app** in **Chrome or Edge** (the landing page is at http://127.0.0.1:5000). Allow camera access when asked, and
microphone access if you want voice commands.

Run all automated tests:

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

## 2. Features

| Feature | How it works | Real AI? |
|---|---|---|
| Live camera, start / stop / switch / capture | Browser `getUserMedia`. Switch is enabled only if more than one camera is found. | – |
| Upload image | Fallback when there is no camera, or for a demo | – |
| Object detection | **YOLOX-S** (COCO, 80 classes) via ONNX Runtime on the CPU, about 50–200 ms per image | ✅ |
| Scene description | Built from real detections: left / ahead / right, counts, and a "possibly" hedge for low confidence | rule-based on model output |
| Hazard alerts | Vehicles, sharp objects, large objects ahead, animals, traffic lights / stop signs, always worded cautiously | rule-based on model output |
| Text reading (OCR) | **RapidOCR** (PP-OCR models, ONNX), about 1–3 s per image. Unclear text is skipped and reported. | ✅ |
| Speech output | Browser SpeechSynthesis, plus Read Aloud and Stop Speaking buttons | – |
| Voice commands | Browser SpeechRecognition (Chrome / Edge). Free speech is sent to the orchestrator. | – |
| Local knowledge base (RAG) | 7 Markdown guides with 29 passages, ranked by BM25 | ✅ retrieval |
| Agent orchestration | Intent, then plan, then up to 4 tool steps with plan changes, then a safety check | ✅ |
| **Telugu (తెలుగు)** | Telugu answers, Telugu voice commands, Telugu knowledge-base tips (see section 2a) | template-based, from the same evidence |
| Accessibility | Big buttons, keyboard shortcuts, `aria-live` results, high contrast, works on mobile layouts | – |

Keyboard shortcuts: **D** describe · **R** read text · **H** hazards · **C** capture ·
**S** stop speaking · **V** voice on/off.

## 2a. Telugu voice (తెలుగు)

Choose **Settings → Voice language → తెలుగు (Telugu)**. The choice is remembered.

- **Spoken answers in Telugu.** Every English sentence has a Telugu twin, built by
  `backend/i18n/telugu.py` from the same evidence: the label, count, position and confidence.
  It is not machine translation, so the Telugu sentence says exactly what the English one says.
  The Safety Validation Agent checks the English sentence and keeps or drops its Telugu twin
  with it. It also blocks exact distances written in Telugu (for example "3 మీటర్లు").
- **Text found by OCR is read in its own language.** English words on a sign are read with an
  English voice inside a Telugu answer.
- **Telugu voice commands.** Speech recognition switches to `te-IN`. You can say
  "దృశ్యాన్ని వివరించు" (describe), "నా ముందు ఏముంది" (what is in front of me), "అక్షరాలు చదువు"
  (read), "రోడ్డు దాటడం సురక్షితమా" (is it safe to cross), "ఫోటో తీయి" (capture), "ఆపు" (stop
  speaking) or "వినడం ఆపు" (stop listening). Telugu questions such as
  "అత్యవసర పరిస్థితిలో ఏం చేయాలి" search the Telugu knowledge base.
- **Telugu knowledge base.** `knowledge_base/te/` has a Telugu version of every section, under
  the same headings as the English files. Telugu questions are matched on word prefixes,
  because Telugu adds suffixes to words.

**Telugu voice needs a Telugu voice in the browser.** Windows on this PC has only English
voices (David, Zira, Mark).
- **Microsoft Edge** offers online Telugu voices, "Microsoft Shruti / Mohan Online
  (Natural)". These voices send the spoken text to Microsoft's speech service.
- **Chrome** on Windows may not have a Telugu voice.
- The app checks at runtime. If no Telugu voice is found, it says so under the language
  selector, shows the answer in Telugu, and **speaks it in English** so you never hear
  garbled audio.

Recommended: use **Edge** for Telugu.

## 2b. Landing page and dashboard

- `http://127.0.0.1:5000/` is a scroll-driven landing page that explains the project. It was
  built with the scroll-craft skill; the brief and decisions are in
  `scrollcraft/builds/sightline/BRIEF.md`. As you scroll, the camera moves through one real
  street photo (`tests/assets/bus.jpg`): blurred, then the real detection boxes, the bus hazard,
  the OCR result, the Telugu warning, and a button that opens the assistant.
- **Close your eyes:** on the landing page, hold **Space** (or press the button). The page goes
  dark and speaks the assistant's real answer for the frame you are on.
- `http://127.0.0.1:5000/app` is the assistant itself (dark signage theme, the main buttons
  first, results on the right). It has no scroll effects.
- Every number and sentence on the landing page is real model output. `tests/test_landing.py`
  re-runs the models and fails if the page quotes something they no longer produce.
- Rebuild the landing images after changing `bus.jpg` or the grades:
  `.\.venv\Scripts\python.exe scripts\build_landing_assets.py`

## 3. Architecture

```
 Browser (HTML/CSS/JS)                         Flask backend (Python, CPU only)
 ┌──────────────────────────┐   POST /api/    ┌────────────────────────────────────────────┐
 │ Camera (getUserMedia)    │   assist        │ API: Pydantic + image validation           │
 │ Buttons / keys / voice   │ ──────────────▶ │        │                                   │
 │ SpeechSynthesis (TTS)    │  image + task   │        ▼                                   │
 │ SpeechRecognition (STT)  │  or free text   │ ORCHESTRATOR                               │
 │ Results + agent trace    │ ◀────────────── │  1 classify intent (describe/read/         │
 └──────────────────────────┘   JSON answer   │    hazards/ask)                            │
                                              │  2 initial plan                            │
                                              │  3 loop ≤ 4 tool steps, adapt plan:        │
                                              │    Vision Agent ──── detect_objects (YOLOX)│
                                              │    Scene Agent ───── describe_scene        │
                                              │    OCR Agent ─────── read_text (RapidOCR)  │
                                              │    RAG Agent ─────── retrieve_guidance     │
                                              │  4 Safety Validation Agent (always)        │
                                              └────────────────────────────────────────────┘
```

### How the orchestrator adapts (real examples from the tests)
| Request | Initial plan | What it saw | Plan change |
|---|---|---|---|
| "Describe scene" on a street photo | Vision → Scene | a bus fills the view (hazard) | + RAG agent fetches "Vehicles nearby" guidance |
| "Describe scene" on a blank wall | Vision → Scene | nothing recognised | + RAG agent fetches camera tips |
| "Read text" on a photo with no text | OCR | 0 lines | + Vision → Scene (say what *is* visible) → RAG reading tips = 4 steps |
| "How do I read a medicine label?" | RAG | – | no image needed. The answer is labelled as general guidance. |
| "Describe scene" with no image | – | – | refused: "Please capture an image first" |

### Safety Validation Agent (runs on every answer)
1. **Evidence:** each object named in a sentence must be in the detections. Otherwise the
   sentence is removed.
2. **Distance:** sentences with "3 metres", "2 ft", "5 steps" and similar are removed.
3. **Assurance:** "path is clear", "safe to cross", "guaranteed" and similar are removed.
4. **Priority:** high and medium hazards are spoken first.
5. **Separation:** knowledge-base text is spoken as "General tip, not from the camera".
6. **Fallback:** an honest "I am not sure" message when nothing reliable is left.

When there is a hazard, the answer also says to confirm with a cane, guide dog or another
person. The dashboard shows each check and any removed sentence under **"How the agents
worked on this"**.

### Key design decisions
- **YOLOX-S as ONNX, not PyTorch.** The model is 36 MB, from the official OpenCV Model Zoo
  (Apache-2.0). Installing PyTorch would add about 250 MB. YOLOX-S is slightly more accurate
  than YOLOv8-nano (COCO mAP about 40 vs 37) and runs in about 50 ms on this i9 CPU.
- **No vision-language model.** A local VLM would take several seconds per answer on the CPU
  and can invent objects. Template sentences built from detections cannot invent objects.
  `backend/llm/` is left for a future add-on, which would have to pass the same validator.
- **BM25 instead of ChromaDB with embeddings.** For 29 passages, keyword ranking is accurate,
  needs no download, and starts instantly.
- **"Close" means large in the view.** A box covering 25% or more of the frame is called
  "appears close in the camera view". This is a visual cue, never a distance.
- **Privacy.** Images are processed in memory and not saved (`SVA_SAVE_UPLOADS=false`). The
  server listens on 127.0.0.1 only.

## 4. API

| Method | Path | Input | Output |
|---|---|---|---|
| GET | `/api/health` | – | backend, detector, OCR and knowledge-base status |
| POST | `/api/assist` | multipart: `image` (optional), `task` = describe / read / hazards / ask (optional), `query` text (optional, max 300 characters), `lang` = en / te (optional) | answer (English), answer_te, speech segments `[{text, lang}]` in the chosen language, hazards, objects, text, guidance, agent trace, safety report |
| POST | `/api/detect` | multipart `image` | raw detections |
| POST | `/api/ocr` | multipart `image` | raw OCR lines |

Uploads must be JPG, PNG or WEBP, at most 8 MB, and decodable. Errors return JSON with
`ok: false`.

## 5. Folder structure

```
Smart Vision/
├── app.py                 Flask entry point (loads the models at start)
├── config.py              All settings: paths, limits, thresholds, step limit, disclaimer
├── requirements.txt       Python packages (tested versions noted)
├── pytest.ini             Test settings
├── scripts/download_model.py   Downloads and verifies the YOLOX-S model
├── backend/
│   ├── agents/            orchestrator.py (planning loop), agents.py (5 agents)
│   ├── api/               routes.py (endpoints), schemas.py (Pydantic)
│   ├── tools/             registry.py: detect_objects, describe_scene, read_text, retrieve_guidance
│   ├── vision/            image_io.py (validation), detector.py (YOLOX), scene.py, ocr.py
│   ├── rag/               retriever.py (BM25 over knowledge_base/)
│   ├── safety/            validator.py (Safety Validation Agent rules, bilingual)
│   ├── i18n/              telugu.py (Telugu names for the 80 objects, sentence templates)
│   ├── speech/            empty: speech runs in the browser
│   └── llm/               reserved: no language model used
├── frontend/templates/index.html, static/{css,js,assets}
├── knowledge_base/        7 guidance documents (Markdown) + te/ Telugu versions
├── models/                yolox_s.onnx (git-ignored, from the download script)
├── data/, uploads/        empty by default (git-ignored)
└── tests/                 63 tests + real test photos in tests/assets/
```

## 6. Hackathon demo script (about 5 minutes)

1. **Start:** run `.\.venv\Scripts\python.exe app.py`. Open http://127.0.0.1:5000, scroll the landing page and hold Space at Caution, then press Open the assistant. Point out
   the status lights and the safety notice.
2. **Describe the scene:** press Start Camera and point it at a desk or room. Press
   **Describe Scene (D)**. The assistant speaks objects and positions. Show the boxes on the
   captured image and the confidence table.
3. **Uncertainty:** point at a cluttered or dark area. The assistant says "Possibly …" or "I
   could not confidently identify …".
4. **Hazard:** hold up a phone showing a photo of a street with a car or bus, or upload one.
   Press **Check Hazards (H)**. A caution comes first, then a "General tip, not from the
   camera".
5. **Read text:** hold a printed page or label in front of the camera and press
   **Read Text (R)**. Then press **Read Aloud**. Show the case where unclear text is skipped.
6. **Agentic workflow:** open **"How the agents worked on this"**. Show the intent, the plan,
   each agent step with timing, the plan change, and the 6 safety checks.
7. **Adaptive plan:** press Read Text on something with no text. The orchestrator adds the
   Vision, Scene and RAG agents itself (4 of 4 steps).
8. **Voice:** press **Start Voice Assistant (V)**. Say "describe the scene", "read the text",
   "is it safe here", or "stop speaking".
9. **Telugu:** switch Voice language to తెలుగు (in Edge). Press Describe Scene to hear the
   answer in Telugu. Say "నా ముందు ఏముంది".
10. **Accessibility:** switch on High contrast, use only the keyboard, and show Clear Results.
11. **Close:** state the limitations (section 7) honestly.

No camera on the demo laptop? Use **Upload Image**. On a phone, use the upload button, which
opens the phone camera.

## 7. Known limitations

- The model knows only the 80 COCO object types. It includes no **doors, stairs, kerbs, holes,
  poles, wet floors or glass**.
- It analyses one image at a time: no motion, speed or depth, and no exact distances.
- It cannot read the state (colour) of a traffic light.
- OCR struggles with handwriting, curved labels, glare and small print, and can confuse
  similar letters (for example "EXIT" read as "EXlT").
- Voice recognition in Chrome and Edge uses the browser maker's online speech service. Audio
  leaves the computer. Firefox has no voice recognition; buttons and keys still work.
- Phone camera access over Wi-Fi needs HTTPS. Over plain `http://<laptop-ip>:5000` the live
  camera is blocked; use Upload Image instead.
- Telugu speech depends on a browser Telugu voice. Edge has online voices; Windows has no
  offline Telugu voice installed here. OCR reads English (Latin) text only: the RapidOCR
  models used cannot read Telugu script yet.
- Telugu voice commands use the same online browser speech recognition as English.

## 8. Future enhancements

- Train or fine-tune a detector for doors, stairs, kerbs and poles.
- Run detection on the phone itself (ONNX Runtime Web), plus continuous "auto describe"
  every few seconds.
- Offline speech recognition (Vosk, about 40 MB) so audio never leaves the device.
- A depth-estimation model (for example a small MiDaS) for relative near/far cues, still not
  distances.
- An optional small vision-language model for richer captions, checked by the same Safety
  Validation Agent.
- Telugu OCR (PP-OCR Telugu recognition model), and an offline Telugu voice (for example
  eSpeak-NG or an MMS-TTS model converted to ONNX).
- More languages (Hindi, Tamil, and others) via the same `backend/i18n` template approach.

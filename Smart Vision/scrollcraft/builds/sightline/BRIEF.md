# Sightline: landing page for the Smart Vision Assistant

**Self-authored under explicit creative delegation.** On 2026-12-11 the user answered four
setup questions and left the rest to Claude:

| Question | User's answer (verbatim choice) |
|---|---|
| Scope | "New landing page (Recommended)": a scroll-crafted landing page at `/`. The dashboard moves to `/app`, gets a matching visual refresh, and has no scroll effects. |
| Visuals | "No paid generation (Recommended)": visuals come from code and the project's own assets. No kie.ai. |
| Structure | "One continuous world" |
| Direction | "Your decision" (creative direction delegated) |

All other answers below are **authored decisions**, not user quotes. Where a fact comes
from the project, the source is named.

---

## The eight topics

1. **Vibe (authored):** street-level, honest, high-visibility, calm under pressure.
   References: road signage and the yellow-on-black of low-vision kits; the moment a
   pedestrian signal changes; a radio announcer reading the traffic report.
2. **Journey (authored):** you see the street the way a low-vision user does, blurred.
   It comes into focus and the assistant names what is there. Then the one thing that
   matters, the bus, is all that is left. Then the assistant shows what it will not
   pretend to know. Then the same warning in Telugu. You arrive at the button that opens
   the real assistant.
3. **Energy curve (authored):** quiet at the start. It builds as the boxes draw. Then a
   deliberate silence. The peak is loud. After it the page is quiet and exact, then warm,
   then a firm close.
4. **Feeling and the one moment:** see the feeling curve and the peak below.
5. **What no other site does (authored):** you can close your eyes on any waypoint. The
   page goes dark and speaks the assistant's real answer for that frame, out loud.
6. **Aesthetic range (authored):** signage. Hard-light graphic in its discipline, with
   dense, information-forward labels. Not premium-minimal. Asphalt off-black, bone ink,
   one signal-yellow accent. Red appears only as the hazard state, never as decoration.
7. **World:** one continuous world (user's choice). The scroll travels through one
   street, seen through one camera.
8. **Assets on hand:** `tests/assets/bus.jpg`, the project's real test photo: a Madrid
   street with a bus and four pedestrians, 810x1080. Also the real outputs of the
   project's own detector, OCR and orchestrator on that photo, and the app itself.
   Nothing is generated.

## Evidence used on the page (real outputs, captured 2026-12-11)

YOLOX-S on `bus.jpg`:

| Label | Confidence | Box (x1, y1, x2, y2) |
|---|---|---|
| bus | 0.94 | 17, 224, 805, 736 |
| person | 0.91 | 669, 386, 809, 878 |
| person | 0.89 | 222, 408, 346, 853 |
| person | 0.89 | 47, 398, 241, 893 |
| person | 0.54 | 0, 553, 63, 880 (below 0.60, so the app says "Possibly") |

Describe (English): "Caution: a bus appears close in the camera view, ahead. 3 people are
visible: 1 on the left, 1 on the right and 1 ahead. Possibly 1 more person on the left."
Then the general tip, ending with "Please confirm with your cane, guide dog or another
person."

Read text: "2 pieces of text were too unclear to read and were skipped. The text says:
elecricamEMTe. 10 cero. emisiones."

Safety validator: 6 checks passed, 0 sentences removed.

On the blurred hero frame (`frontend/static/landing/img/blur.webp`) the assistant answers:
"I could not confidently identify any objects in this view." (An earlier, lighter blur
grade gave "Possibly a person ahead"; the page now quotes the answer for the frame it shows.)

Telugu: "జాగ్రత్త: ముందు ఒక బస్సు కెమెరా దృశ్యంలో దగ్గరగా ఉన్నట్లు కనిపిస్తోంది."

`tests/test_landing.py` re-runs the detector and fails if the page quotes a number that
the model no longer produces.

---

## Feeling curve (written before the legs)

| # | Feeling | What on screen causes it |
|---|---|---|
| 1 | Unease, curiosity | A street you cannot quite make out: the real photo, blurred and greyed, inside a camera frame. The question "What's in front of me?" |
| 2 | Wonder | The blur resolves, and boxes draw themselves onto the bus and each person, with the real confidence numbers. |
| 3 | Urgency (peak) | Silence first: everything dims. Then only the bus is lit, outlined in hazard red. One sentence. "Close your eyes" is offered, and the warning is spoken. |
| 4 | Trust | Quiet and exact. The camera moves to the bus's lettering. It shows what it read, including the garbled word, and what it refused to guess. |
| 5 | Belonging | The same warning, now in Telugu script, in warm evening light. |
| 6 | Readiness | The camera pulls back. The frame becomes the app's camera, and the button to open it sits where a shutter would be. |

No two adjacent rows share a feeling.

**The peak:** "the screen went dark, I closed my eyes, and a voice told me there was a bus
right in front of me." It lives in leg 3.

**Tell-someone sentence:** "It's the site where you close your eyes and it tells you
what's in the street."

**Authored silence:** the first 0.4 viewport-heights of leg 3 (track 2.4 to 2.8). The
frame dims and nothing is written. This is the silence before the peak, not dead scroll.

---

## Structure

**Grammar: 2.4 Continuous world (worldflight mode).** The user chose one continuous world,
and this project's journey has real geography: one street, one camera, attention moving
across it.

Why the other seven lost:
- **Filmic one-shot:** it is a chain of acts. The user asked for one place.
- **Chaptered editorial:** it uses hard cuts between chapters, the opposite of the brief.
- **Live surface:** the real app is a working tool and stays a tool at `/app`. A scrolled
  demo of it would duplicate it.
- **Typographic poster:** the photo and the boxes are the argument; type alone cannot show
  detection.
- **Gallery:** there is one place, not a range of objects.
- **Split stage:** this is not a two-sided comparison.
- **Rhythmic cutlist:** too fast for this audience and this subject.

**Signature move: "Close your eyes".** A persistent control: hold Space, or click/tap to
toggle. The world fades to black, the copy steps back, and the browser speaks the
assistant's real output for the current waypoint, in English or Telugu. Large captions
show exactly what is being spoken. Nothing plays until the visitor asks, so there is no
autoplay audio.

**Nav: a clickable waypoint map.** Blur, Objects, Caution, Text, తెలుగు, Start. It updates
from `sc:waypoint` and jumps on click.

**Hero:** an establishing position inside the world. Depth comes from four planes moving at
different rates:
1. a far ambient plane (the street, heavily blurred, filling the canvas)
2. the viewfinder photo (the camera)
3. the headline, which overlaps the viewfinder's edge
4. the nearest plane, the viewfinder brackets, which close in as you scroll

Real alpha cutouts were not possible without a segmentation model, which would be a
download needing approval. Detection callouts keep shared contact anchors: they are
registered to the photo's pixel coordinates.

**Close:** arrival. The camera pulls back and the frame becomes the app's camera. The CTA,
"Open the assistant", is a signal-yellow plate where the shutter would be. It holds on
screen.

### Score (legs)

| Leg | Waypoint | Weight (vh) | Treatment | Why |
|---|---|---|---|---|
| 1 | Blur | 1.2 | Blurred, grey grade; brackets close in | Low vision first: you start with what the user starts with |
| 2 | Objects | 1.2 | Sharp grade; boxes stroke-draw; callouts | Precision arriving reads as wonder |
| 3 | Caution | 2.2 (peak) | Everything but the bus dims; red box; camera pushes in | The largest leg by a visible margin, with silence before it |
| 4 | Text | 1.1 | Desaturated; camera moves to the lettering; OCR boxes | Exactness after the noise |
| 5 | తెలుగు | 1.1 | Warm grade; script morph | Warmth after exactness |
| 6 | Start | 1.2 | Pull back; frame becomes the app's camera; CTA plate | The world lands at a place |

Total: 8.0 vh of flight + 1 vh landing = 9 viewport-heights, 6 legs. This is outside the
13.6 to 13.8 vh band. One camera speed throughout; the peak is simply the longest leg.

### Fingerprint gate

The registry (`scrollcraft/FINGERPRINTS.md`) is empty, so this is the first build and
there is nothing to clear.

---

## Tokens

- canvas `#0E100F` (asphalt), surface `#181B19`
- ink `#F2EFE6`, ink-soft `#A9AFA6`
- accent `#FFD21F` (signal yellow), accent-ink `#121410`
- hazard `#FF5A4E` (state only)
- Display font: Bahnschrift (Windows' DIN-style signage face), system fallbacks.
  Text font: Segoe UI Variable, system-ui. Telugu: Nirmala UI, Noto Sans Telugu.
- System fonts only: no font CDN, so the page works offline and sends nothing out.

# ClinVault introduction

This presentation lives on the cinematic-ui branch. Use the normal `python -m clinic serve` command after following the dataset setup in README. A fresh Overview opens the silent film. Launch Research Studio works throughout. Discover How It Works jumps to the pipeline. A return to Overview within the same page goes directly to the end title. Use replay to watch again.

## Direction and controls

The fictional researcher approaches the lab, examines four sources, reacts to conflicting records, forms the ClinVault shield and follows a cohort through validation, privacy and comparison. The film is a conceptual explanation. It never runs ingestion or simulates clinical evidence.

The first seven scenes run for four seconds each. The final two seconds dissolve into the brand reveal. Use the timeline slider to examine individual frames. The range control supports arrow keys. Seek pauses playback. The film suspends when the stage leaves view or the document becomes hidden. Reduced motion starts at the end title. Without WebGL 2, the same captions and controls appear over a still rendered from the original scene.

## Implementation and credits

- `clinic/static/timeline.js` owns the clock, controls, visibility and cleanup. The renderer is imported only for playback. The film uses no audio, tracking or browser storage.
- `researcher.js` builds the character from local geometry. A procedural gait, elbow solver, hand poses, gaze, blinks, brows and mouth movements share one time parameter. The character is original and uses no external model or motion capture.
- `atelier.js` builds the room, soft lighting, equipment, contact shadows and fictional panel graphics. `scene.js` animates the camera, light, particle paths, shield, panels and comparison sequence. The ribbons use 3D curves. Glow uses translucent surfaces. Particle density adapts to the viewport. The renderer caps pixel ratio and buffer area.
- `logo.svg` is the existing ClinVault artwork with explicit texture dimensions. `poster.jpg` is a camera capture of the generated scene, without clinical overlays. The recording and review screenshots are separate local review artifacts.
- `three.js` is the unmodified browser build from npm package three 0.160.1, build/three.module.min.js, copyright Three.js authors, distributed under MIT. See `clinic/static/THREE-LICENSE.txt`. No runtime CDN or npm installation is needed.
- `journey.js` connects the Overview to source accounting, eight pipeline stages and a separate verification branch. The educational slider uses hypothetical nested sets. It sends no queries and writes no ledger entries.

## Evidence boundary

The scene's result is HTML populated from the existing official response. It requires a released count, matching verified receipt and dataset fingerprint, exact agreement, shift invariance and no stale flag. Verification is scoped to the official question. Status reflects the API snapshot at page load or manual refresh. The Defense Lab retains its existing read-only report and expiration rules. The Studio continues to use the actual privacy ledger.

## Rehearsal

Check a fresh page, keyboard controls, early Studio entry, route return, all pipeline steps and the simulator. Inspect mobile portrait and desktop widths, reduced motion, a disabled WebGL context and a hidden tab. Check the receipt and refusal with the timing condition removed. Never substitute the recording for a current research result.

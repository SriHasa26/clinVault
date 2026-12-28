# ClinVault introduction

This presentation lives on the cinematic-ui branch. Use the normal `python -m clinic serve` command after following the dataset setup in README. A fresh Overview opens the silent film. Launch Research Studio works throughout. Discover How It Works jumps to the pipeline. A return to Overview within the same page goes directly to the end title. Use replay to watch again.

## Direction and controls

The fictional researcher approaches the lab, examines four sources, reacts to conflicting records, forms the ClinVault shield and follows a cohort through validation, privacy and comparison. The film is a conceptual explanation. It never runs ingestion or simulates clinical evidence.

The first seven scenes run for four seconds each. The final two seconds dissolve into the brand reveal. Use the timeline slider to examine individual frames. The range control supports arrow keys. Seeking preserves the previous play or pause choice. The film suspends when the stage leaves view or the document becomes hidden. Reduced motion starts at the end title. Playback works without WebGL. If the video cannot decode, the page shows a static laboratory with an explicit error, disables transport and keeps navigation available.

## Implementation and credits

- `clinic/static/timeline.js` binds the controls, visibility and cleanup. It reads native video time via playback.js. The only frame callback updates overlays. The browser decodes a local silent H.264 film at 24 fps, with 720 frames in each of the desktop and portrait exports. The film uses no audio, tracking or browser storage.
- `researcher.js` builds the character from local geometry. A procedural gait, elbow solver, hand poses, gaze, blinks, brows and mouth movements share one time parameter. The character is original and uses no external model or motion capture.
- `atelier.js` builds the room, soft lighting, equipment, contact shadows and fictional panel graphics. `scene.js` animates the camera, light, particle paths, shield, panels and comparison sequence. The ribbons use 3D curves. Glow uses translucent surfaces. Particle density adapts to the viewport. The renderer caps pixel ratio and buffer area.
- `logo.svg` is the existing ClinVault artwork with explicit texture dimensions. `poster.jpg` is a camera capture of the generated scene, without clinical overlays. The recording and review screenshots are separate local review artifacts.
- `three.js` is the unmodified browser build from npm package three 0.160.1, build/three.module.min.js, copyright Three.js authors, distributed under MIT. See `clinic/static/THREE-LICENSE.txt`. No runtime CDN or npm installation is needed.
- `journey.js` connects the Overview to source accounting, eight pipeline stages and a separate verification branch. The educational slider uses hypothetical nested sets. It sends no queries and writes no ledger entries.

## Evidence boundary

The scene's result is HTML populated from the existing official response. It requires a released count, matching verified receipt and dataset fingerprint, exact agreement, shift invariance and no stale flag. Verification is scoped to the official question. Status reflects the API snapshot at page load or manual refresh. The Defense Lab retains its existing read-only report and expiration rules. The Studio continues to use the actual privacy ledger.

## Playback repair and reproduction

In the former live Three.js player, an unavailable WebGL context triggered a still of the manifested shield while the JavaScript clock continued to drive captions. This reproduced the misleading scene near seven seconds. A hard stop of the clock at exactly seven seconds was not reproduced. Slider input also unconditionally paused the old player.

The scene, character, camera and lighting are now sampled together at each frame time during rendering. The player uses video.currentTime for captions, progress and the brand dissolve. Skip and completion explicitly select the end title. Each route disposes its player and event handlers.

Run `node --test tests/playback.test.mjs` with Node 22.16+ for the controller suite. Optional regeneration requires Playwright for Node, Edge with WebGL 2, FFmpeg with libx264 on PATH (or the FFMPEG environment variable), and the local server on port 8000. Run `node scripts/render-film.cjs` from the project root to replace both films and the opening poster. These tools are unnecessary to play the packaged films.

## Rehearsal

Check a fresh page, keyboard controls, early Studio entry, route return, all pipeline steps and the simulator. Inspect mobile portrait and desktop widths, reduced motion, a disabled WebGL context and a hidden tab. Check the receipt and refusal with the timing condition removed. Never substitute the recording for a current research result.

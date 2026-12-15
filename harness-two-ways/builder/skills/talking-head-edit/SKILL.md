---
name: talking-head-edit
description: "Use when you edit a raw talking-head take into a finished video: transcribe it, cut the slate, false starts, retakes and pauses, then add punch-ins at the cuts, word-by-word captions, keyword chips and a hook title with HyperFrames."
---

# Talking-head edit

Two passes. Work in the output folder the request names. Write each pass as one Python script that runs every step and prints
only a short summary (durations, counts, the decisions): never print the transcript words or whole files, they fill the context. `python3` has `openai`; `npx hyperframes` is the pinned CLI;
GSAP is at `node_modules/gsap/dist/gsap.min.js` next to the notebook. ffmpeg: always `-nostdin -y -loglevel error`.

## Pass 1: the clean cut

1. Transcribe with word times. Pass the names the speaker uses as `prompt` so they are spelled right (the request gives them).

```
ffmpeg -nostdin -y -loglevel error -i <video> -vn -ac 1 -ar 16000 -c:a libmp3lame -b:a 48k audio.mp3
```
```python
from openai import OpenAI
r = OpenAI().audio.transcriptions.create(model="whisper-1", file=open("audio.mp3", "rb"), response_format="verbose_json",
                                         timestamp_granularities=["word", "segment"], prompt="<names the request gives>")
words = [{"w": w.word, "s": w.start, "e": w.end} for w in r.words]   # save as words.json
```

2. Read the segments and decide what stays. Drop: the slate and count-ins ("we are rolling", "in three, two"), apologies and
   restart chatter ("I'm sorry", "okay"), and every take of a line that is said again later: keep the last, complete take.
   Write the kept ranges of the source as `[start, end]`.
3. Inside the kept ranges, words closer than 0.35 s form one speech chunk. Keep each chunk with 0.08 s before and 0.15 s after.
   Cut them in one pass, with a keyframe every second so HyperFrames can seek the file:

```
ffmpeg -nostdin -y -loglevel error -i <video> \
  -vf "select='between(t,a1,b1)+between(t,a2,b2)+...',setpts=N/FRAME_RATE/TB" \
  -af "aselect='between(t,a1,b1)+between(t,a2,b2)+...',asetpts=N/SR/TB" \
  -c:v libx264 -crf 20 -g 30 -pix_fmt yuv420p -c:a aac clean.mp4
```

4. Map every kept word to its time in the cut (`word.s - chunk_start + offset_of_chunk`) and note the seams (the time where each
   chunk after the first starts). Pass 2 is built from these, never from guessed seconds.

## Pass 2: the finished video (HyperFrames)

A project folder: `index.html`, `compositions/cards.html`, `compositions/captions.html`, `assets/clean.mp4`, `assets/gsap.min.js`.
1920x1080, 30 fps, font `Inter` (bundled, no files needed), accent `#FFC400`.

Rules the checker enforces: every timed element has `class="clip"`, `data-start`, `data-duration`; each composition registers one
paused timeline as `window.__timelines["<id>"] = tl`; use `fromTo`, never tween `visibility` or `display` on a `.clip` (its
data-start/duration already show and hide it); a host, its scene root and its timeline key share one id; asset paths are `assets/...`.

`index.html`, the cut with a punch-in at every seam (alternate 1.15 and 1.04; 1.04 is the base and hides letterbox lines):

```html
<!doctype html>
<html><head><meta charset="utf-8"><script src="assets/gsap.min.js"></script>
<style> html, body { margin: 0; background: #000; } #frame { position: absolute; inset: 0; transform-origin: 50% 38%; }
        #cam { width: 100%; height: 100%; object-fit: cover; } </style></head>
<body>
  <div id="root" data-composition-id="main" data-start="0" data-duration="DUR" data-width="1920" data-height="1080">
    <div id="frame"><video id="cam" class="clip" src="assets/clean.mp4" data-start="0" data-duration="DUR" data-has-audio="true"></video></div>
    <div id="cards" data-composition-id="cards" data-composition-src="compositions/cards.html" data-start="0" data-duration="DUR"
         data-track-kind="graphics" data-width="1920" data-height="1080"></div>
    <div id="captions" data-composition-id="captions" data-composition-src="compositions/captions.html" data-start="0" data-duration="DUR"
         data-track-kind="captions" data-width="1920" data-height="1080"></div>
  </div>
  <script>
    const tl = gsap.timeline({ paused: true });
    tl.set("#frame", { scale: 1.04 }, 0);
    tl.set("#frame", { scale: 1.15 }, SEAM1); tl.set("#frame", { scale: 1.04 }, SEAM2); /* ... one per seam */
    window.__timelines["main"] = tl;
  </script>
</body></html>
```

`compositions/captions.html`: groups of up to 4 words; break at a sentence end, a comma or a gap of 0.15 s. A group starts 0.05 s before
its first word and ends 0.1 s after its last word, but never after the next group starts. The word being said turns accent:

```html
<template>
  <style>
    #captions { position: absolute; inset: 0; }
    .grp { position: absolute; left: 0; right: 0; bottom: 90px; text-align: center; overflow: visible; }
    .pill { display: inline-block; padding: 10px 26px 14px; border-radius: 18px; background: rgba(10,12,16,.62);
            font-family: "Inter"; font-weight: 900; font-size: 60px; letter-spacing: -1px; color: #FFFFFF; }
    .w { display: inline-block; margin: 0 0.13em; }
  </style>
  <div id="captions" data-composition-id="captions" data-width="1920" data-height="1080">
    <div id="c0" class="grp clip" data-start="0.10" data-duration="1.30"><span class="pill"><span id="c0w0" class="w">Your</span><span id="c0w1" class="w">AI</span></span></div>
  </div>
  <script>
    const tl = gsap.timeline({ paused: true });
    tl.fromTo("#c0", { opacity: 0, y: 14 }, { opacity: 1, y: 0, duration: 0.14, ease: "power2.out" }, 0.10);
    tl.to("#c0w0", { color: "#FFC400", scale: 1.08, duration: 0.08 }, WORD_START);
    tl.to("#c0w0", { color: "#FFFFFF", scale: 1, duration: 0.1 }, WORD_END);
    tl.to("#c0", { opacity: 0, duration: 0.1 }, GROUP_END - 0.1);
    window.__timelines["captions"] = tl;
  </script>
</template>
```

`compositions/cards.html`: a hook title over the first sentence (two lines, the second in accent), and 3 to 5 keyword chips, each
shown for about 3 s from the moment its phrase is said. Pick what carries the idea: a number, a product name, the problem, the fix.
Each chip has a short kicker above it (COST, THE FIX, OPEN SOURCE). Place them top left (left 120 px, top 170 px), away from the face.

```html
<template>
  <style>
    #cards { position: absolute; inset: 0; font-family: "Inter"; color: #FFFFFF; }
    #hook { position: absolute; left: 120px; top: 150px; }
    #hook .a, #hook .b { font-weight: 900; font-size: 92px; line-height: 1.02; letter-spacing: -3px; text-shadow: 0 6px 30px rgba(0,0,0,.5); }
    #hook .b { color: #FFC400; }
    .chip { position: absolute; left: 120px; top: 170px; padding: 22px 30px 26px; border-radius: 22px;
            background: rgba(12,14,18,.82); border-left: 8px solid #FFC400; box-shadow: 0 14px 40px rgba(0,0,0,.35); }
    .kick { font-weight: 700; font-size: 24px; letter-spacing: 3px; color: #FFC400; }
    .lab { font-weight: 900; font-size: 64px; letter-spacing: -1.5px; margin-top: 6px; transform-origin: left center; }
  </style>
  <div id="cards" data-composition-id="cards" data-width="1920" data-height="1080" data-layout-allow-overlap>
    <div id="hook" class="clip" data-start="0.2" data-duration="HOOK_DUR"><div id="hooka" class="a">LINE 1</div><div id="hookb" class="b">LINE 2</div></div>
    <div id="k0" class="chip clip" data-start="T" data-duration="3.2"><div class="kick">KICKER</div><div id="k0l" class="lab">LABEL</div></div>
  </div>
  <script>
    const tl = gsap.timeline({ paused: true });
    tl.fromTo("#hooka", { opacity: 0, y: 30 }, { opacity: 1, y: 0, duration: 0.5, ease: "expo.out" }, 0.2);
    tl.fromTo("#hookb", { opacity: 0, y: 30 }, { opacity: 1, y: 0, duration: 0.5, ease: "expo.out" }, LINE2_WORD_START);
    tl.to("#hook", { opacity: 0, duration: 0.3, ease: "power2.in" }, HOOK_END - 0.35);
    tl.fromTo("#k0", { opacity: 0, x: -40 }, { opacity: 1, x: 0, duration: 0.45, ease: "expo.out" }, T);
    tl.fromTo("#k0l", { scale: 0.8 }, { scale: 1, duration: 0.4, ease: "back.out(2)" }, T + 0.08);
    tl.to("#k0", { opacity: 0, x: -20, duration: 0.3, ease: "power2.in" }, T + 2.9);
    window.__timelines["cards"] = tl;
  </script>
</template>
```

Generate the three files with a Python script from `words.json` and the seams, so every time comes from the words.

## Check and render

```
cd <project> && HYPERFRAMES_NO_TELEMETRY=1 npx hyperframes check --json      # fix every error
HYPERFRAMES_NO_TELEMETRY=1 npx hyperframes render --quality standard -o <output>.mp4
```

Look at frames before you say it is done: one inside the hook, one at each chip, one just before and one just after a seam.

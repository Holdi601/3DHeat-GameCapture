# 3DHeat GameCapture

**What is it?** A tool that writes down what a racing game tells it about your driving, one file
per lap. It can also rebuild a rough 3D model of a level from a video of you playing.

**Why would I use it?** To see your laps in the [3DHeat viewer](https://github.com/Holdi601/3DHeat):
where you braked, where you were slow, how two laps differ. And to have the level under your
heatmap when nobody has a 3D model of it.

**Example:** turn on Forza's Data Out, run `python -m heat3d_capture telemetry -o laps`, drive two
laps. Two lap files appear in `laps`. Drop them on the viewer's Race analysis tab.

![What goes in, which command, what comes out, where the viewer shows it](docs/assets/img/overview.svg)

- **Documentation, a page per command:** [holdi601.github.io/3DHeat-GameCapture](https://holdi601.github.io/3DHeat-GameCapture/)
- **Documentation in your language:** the same site, language menu at the top.
- **The 3DHeat viewer:** [source](https://github.com/Holdi601/3DHeat), [documentation](https://holdi601.github.io/3DHeat/)

> **Licences.** The code is MIT. What a reconstruction may be used for depends on the depth model
> chosen: the default is Apache-2.0 and unrestricted, the larger variants and the offline VGGT
> model are non-commercial. Details in [`LICENSES.md`](LICENSES.md).

## In 3DHeat

Install it from the Games page of 3DHeat: 3DHeat installs it and runs it for you. The manifest
[`plugin.json`](plugin.json) in this repository, also beside the program in every release, tells 3DHeat
what the tool does, which games it is for and how to call it.

## The standalone lap recorder

No Python needed for recording laps: download the file for your system (Windows, Linux, macOS) from the
[latest release](https://github.com/Holdi601/3DHeat-GameCapture/releases/latest), check it against
`SHA256SUMS`, unpack it and start `heat3d-gamecapture`. Its window starts and stops the recorder for your
game (Forza, the Assetto Corsa games, EA WRC / DiRT / RBR, BeamNG.drive), converts a course from an FH
Companion lap library, and asks before it updates itself. `heat3d-gamecapture --help` lists its commands;
`heat3d-gamecapture telemetry ...` runs the command below unchanged. The scanner and the offline
reconstruction need a source install (below). The 3DHeat app's Extractors panel can install and update it
for you. See [Before you start](https://holdi601.github.io/3DHeat-GameCapture/before-you-start.html).

The window walks through four steps (find the game, choose, work, done) in the 3DHeat look, dark or light. On Windows the program opens only its window, with no console window; in a terminal it prints as usual, and `heat3d-gamecapture-cli.cmd` in the same folder makes the terminal wait for it and pass on its exit code.

While it records, an icon by the clock (Windows) says what it is recording; its menu opens the window, pauses or resumes the recording, or quits. Closing the window during a recording keeps it recording in the background.

## What it is useful for

- **Lap telemetry** - record every channel a racing game publishes (Forza Data Out, the Assetto
  Corsa games' shared memory, the rally games' network feeds, a BeamNG mod, a Trackmania plugin),
  one `heat3d-lap` file per lap, for the viewer's Race analysis tab: lines, speed traces, slip, braking
  zones.
- **Levels nobody exported** - turn what the screen showed into a `.glb` the viewer lays under the
  heatmap. If you have the game's project, use the
  [Unreal Exporter](https://github.com/Holdi601/3DHeat-UnrealExporter) instead; if the game's own
  files can be read, [GameFiles](https://github.com/Holdi601/3DHeat-GameFiles). Both are exact.
- **Your own match, after it** - read the HUD of your own recording (actions, deaths, minimap
  track, kill feed), and place each frame on a level (`locate`, experimental), for games that
  keep no record of where you were.

Nothing is injected into a game and nothing is hooked: frames come from the public screen-capture
API, telemetry from interfaces the games publish for it.

## Quick start for new users

You need: Windows, [Python](https://www.python.org/downloads/) 3.10 or later
("Add python.exe to PATH" ticked in its installer), and a racing game that sends telemetry -
Forza here; every other game is one `--game` away
([Telemetry recorders](https://holdi601.github.io/3DHeat-GameCapture/telemetry.html)). No Git is
needed. Only for the other jobs: `hud` needs ffmpeg, `reconstruct` and `locate` need PyTorch and a
graphics card (see [Install from a checkout](#install-from-a-checkout)).

1. Download the release,
   <https://github.com/Holdi601/3DHeat-GameCapture/archive/refs/tags/v1.0.4.zip>, and unpack it.
   Open PowerShell in the unpacked folder (`3DHeat-GameCapture-1.0.4`) and install what it needs
   (about 350 MB, once):

   ```powershell
   python -m venv .venv
   .venv\Scripts\python -m pip install -r requirements.txt
   ```

2. In Forza: Settings -> HUD and Gameplay -> Data Out = ON, IP `127.0.0.1`, port `5300`. Then
   start the recorder and drive:

   ```powershell
   .venv\Scripts\python -m heat3d_capture telemetry -o laps
   .venv\Scripts\python -m heat3d_capture telemetry --game acc -o laps      # ac, acc, acevo, acrally, ...
   ```

3. It says `listening on port 5300. Laps go to laps. Ctrl+C to stop.`, then a line per lap as you
   cross the line; Ctrl+C stops it. Each lap is one `<stamp>_car<n>_lap<k>_<s>s.lap.json` in
   `laps` (beside it `<stamp>_<game>.raw.parquet` and `.summary.json`, every packet kept whole).
4. Open it in the [3DHeat viewer](https://github.com/Holdi601/3DHeat#quick-start):
   download the viewer (**Code -> Download ZIP**, unpack) and double-click
   `start.bat`; it offers to install [Node.js](https://nodejs.org/) when it is
   missing and opens Chrome or Edge at `http://127.0.0.1:5273`. There, the **Race analysis** tab,
   **Load lap files...** (or **Folder...**, or drop the files on the 3D view) and pick two or more
   laps of the same course. A level `.glb` from the scan window (double-click `scan.bat`) or
   `reconstruct` goes in with **Background / level -> 3D model...**.

When a new release is out, the tool says so when it starts and offers to update the folder from
the release (`.venv\Scripts\python -m heat3d_update` does the same).

## Install from a checkout

New to the command line? Read [Before you start](https://holdi601.github.io/3DHeat-GameCapture/before-you-start.html) first.

Python 3.10 or later (developed on 3.13), Windows for screen capture and the Assetto Corsa
recorders. In PowerShell:

```powershell
git clone https://github.com/Holdi601/3DHeat-GameCapture
cd 3DHeat-GameCapture
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt          # telemetry, hud, the scan window
```

You should see `Successfully installed ...` at the end. `hud` also needs ffmpeg
(`winget install Gyan.FFmpeg`). For `reconstruct` and `locate`, install PyTorch for your GPU from
[pytorch.org](https://pytorch.org/get-started/locally/) **first**, then:

```powershell
.venv\Scripts\python -m pip install -r requirements-offline.txt  # reconstruct (needs PyTorch first; see Offline reconstruction)
.venv\Scripts\python -m pip install -r requirements-locate.txt   # locate (needs PyTorch first)
```

Or double-click `scan.bat`, which checks what is missing and asks before installing anything
(below, [Running it](#running-it)).

## Commands

| Command | Does | Docs |
|---|---|---|
| `telemetry` | records every channel, a lap file per lap | [Telemetry recorders](https://holdi601.github.io/3DHeat-GameCapture/telemetry.html) |
| `route` | records a Forza lap's positions only | [Commands](https://holdi601.github.io/3DHeat-GameCapture/commands.html#route) |
| `laps` | reads an FH Companion lap library, writes one course | [Commands](https://holdi601.github.io/3DHeat-GameCapture/commands.html#laps) |
| `motec` | converts MoTeC logs (`.ld` + `.ldx`) into session files for the Race analysis tab | [MoTeC logs](https://holdi601.github.io/3DHeat-GameCapture/telemetry-motec.html) |
| `acgym` | converts the AssettoCorsaGym dataset (CC BY 4.0) into session files | [MoTeC logs and the AssettoCorsaGym dataset](https://holdi601.github.io/3DHeat-GameCapture/telemetry-motec.html#the-assettocorsagym-dataset) |
| `reconstruct` | solves a recording offline into a `.glb` | [Offline reconstruction](https://holdi601.github.io/3DHeat-GameCapture/reconstruction-offline.html) |
| `hud` | own actions, deaths, minimap track and kill feed from a recording | [Reading the HUD](https://holdi601.github.io/3DHeat-GameCapture/hud-video.html) |
| `locate build/frames/train/refmap/minimap/eval` | where each frame of a recording was taken (experimental: places few real frames so far) | [Locating frames](https://holdi601.github.io/3DHeat-GameCapture/locate.html) |
| `python -m heat3d_capture.ui` | the live scan window | [The scan window](https://holdi601.github.io/3DHeat-GameCapture/reconstruction-scan-ui.html) |
| `python -m heat3d_update [--check]` | checks for and applies an update | [Updates](https://holdi601.github.io/3DHeat-GameCapture/updates.html) |

Every option of every command: [Command reference](https://holdi601.github.io/3DHeat-GameCapture/cli-reference.html),
or `--help` after any verb.

```bash
python -m heat3d_capture telemetry -o laps                                    # Forza, port 5300
python -m heat3d_capture telemetry --game acc -o laps                         # ac, acc, acevo, acrally
python -m heat3d_capture telemetry --game wrc --configure <config.json> -o laps
python -m heat3d_capture telemetry --game beamng --install -o laps
python -m heat3d_capture route -o lap --seconds 600
python -m heat3d_capture laps                                                 # list the courses
python -m heat3d_capture laps "<course>" -o out/course
python -m heat3d_capture motec "<folder with .ld logs>" -o laps
python -m heat3d_capture acgym "<AssettoCorsaGym download>" -o laps
python -m heat3d_capture reconstruct "<recording>.mp4" -o level.glb
python -m heat3d_capture hud "<recording>.mp4" --game bf6 --player <name> -o out/match
python -m heat3d_capture locate build level.glb -o level.db
python -m heat3d_capture locate frames "<recording>.mp4" --db level.db -o out/match
```

![telemetry recording two laps of a synthetic Forza feed](docs/assets/img/telemetry-run.svg)

## Output

GameCapture writes ordinary loose files (no `.3dheat` container): JSON lap files, Parquet tables
and `.glb` 3D models, as below.

| File | From | Holds | In the viewer |
|---|---|---|---|
| `<stamp>_car<n>_lap<k>_<s>s.lap.json` | `telemetry` | one lap: `game`, `car`, `lap`, `meta`, `units`, and every channel as a column (`time`, `distance`, `x`, `y`, `z`, `speed`, per-wheel slip, ...) - [the format](https://holdi601.github.io/3DHeat-GameCapture/lap-format.html) | Race analysis tab |
| `<stamp>_<game>.raw.parquet`, `.summary.json` | `telemetry` | every packet kept whole; the completeness self-check (below) | skipped |
| `<level>.glb` | scan window, `reconstruct` | one mesh in the viewer's frame - [the .glb](https://holdi601.github.io/3DHeat-GameCapture/glb-output.html) | Background / level panel |
| `<out>.parquet` (+ `.events.jsonl`, `.summary.json`, `.map.png`) | `hud` | the player's track and own events, one row each, in minimap or level units | Heatmap tab, Map image |
| `<out>.parquet` (+ `.summary.json`) | `locate frames` | per frame: time, position, view direction, where the fix came from, confidence | Heatmap tab |

The tables follow the viewer's column roles (time, position, entity, event); how the viewer reads
tables and its one-file-a-match container is in
[Getting data in](https://holdi601.github.io/3DHeat/getting-data-in.html) and
[One file a match (.3dheat)](https://holdi601.github.io/3DHeat/container.html).

## The rule this is built under

**Nothing is injected into the game and nothing is hooked.** Frames come from
Windows Graphics Capture, the public API screen recorders use, and telemetry
comes from Forza's own documented UDP feed. No part of this attaches to a game
process, reads its memory, or touches its graphics API.

That is a deliberate constraint and it costs real accuracy. The game knows the
depth of every pixel exactly, and a hooked depth buffer would make reconstruction
near-perfect and trivial. It would also mean injecting into processes protected
by anti-cheat, which risks the account of anyone who runs it. So depth is
*estimated* from the picture instead, and the rest of the design is about
recovering as much of that lost accuracy as possible from sources that are free
to use.

## How accuracy is recovered

Monocular depth is correct only up to an unknown scale — a photo of a room and a
photo of a doll's house are the same picture. The network is left to do what it
is good at (relative shape, edges, thin structure) and scale is taken from
somewhere that actually knows it:

| Game | Camera path | Scale |
|---|---|---|
| Forza Horizon / Motorsport | Exact, from the UDP telemetry feed | Exact — the baseline between frames is known in metres |
| Anything else | Estimated by visual odometry | Fixed once per capture from a known reference, not per frame |

This is why Forza reconstructs better than Battlefield, and why the split is
worth the extra code: telemetry turns the hardest half of the problem into a
lookup.

### Two ways to get the camera path

Estimating the path from the pictures alone can be done two ways, and which one
is right depends on what is being scanned.

**Incrementally** (`pose/odometry.py`) — match features between consecutive
frames, solve for the next pose, repeat. Live, cheap, and it works well in a
place with structure to hold on to: a building interior, a street, a map with
cover on it.

**All at once** (`pose/feedforward.py`) — hand a window of frames to a model
that predicts all their cameras together, so every frame constrains every other
one directly rather than through a chain. Slower, offline, and it is what a
racetrack needs.

The distinction is not a preference. A circuit is the worst case for incremental
tracking: the road is a smooth ribbon with little texture, the horizon barely
moves, and once a few poses drift there is nothing later that pulls them back.
The lap comes out as a curve that wanders instead of closing. Solving a window
jointly removes the chain, which is the actual failure.

A three-minute lap does not fit in one pass, so it is cut into overlapping
windows and stitched: each window returns in its own arbitrary frame *and its own
arbitrary scale*, and the frames two windows share determine the similarity
transform between them. The overlap defaults to a third of the window because a
thin overlap leaves the scale poorly determined, and scale error compounding
window over window is exactly what makes a lap spiral.

### What the frames look like, and a correction

Two things about a gameplay capture make a solve harder than it needs to be, and
both looked fixable before the model sees a pixel. One of them was, and one of
them was a mistake worth recording, because the mistake is the kind that is easy
to make again.

**Most of the picture is not the world.** In a cockpit view the dashboard, the
pillars, the wheel and the HUD are bolted to the camera, and they are exactly
what a feature detector likes: high contrast, corner-rich, perfectly still. On
a test lap, **well over half of every feature found sat on camera-attached
pixels**, so the median apparent motion between frames a second apart was a few pixels.

`FlowMask` finds that region by asking which features persist *without
travelling*, and three things make its answer trustworthy:

- a candidate cell needs blocked neighbours, because a lone cell is noise and a
  dark frame produces a great deal of it;
- the region must reach an edge of the screen. Driving forwards, the focus of
  expansion has no flow, so the **road straight ahead** reads as stuck while
  being the geometry most wanted — and what is bolted to the camera always
  touches an edge, while a vanishing point does not;
- the limit on how much may be masked is applied to the region *after* it is
  grown. It was not, which is how a night lap came to have most of every frame
  discarded while the interface reported far less.

**But masking it out makes the feed-forward solve worse.** The feature count
above is a true statement about an ORB detector and says nothing about a trained
network, which was the thing being fed. Measured on what actually matters — how
far the recovered path turns between consecutive steps, where a car is a few
degrees and a random direction is ninety:

| frames given to the solver | mean turn |
|---|---|
| raw | **smallest** |
| local contrast lifted | a little larger |
| cockpit masked | clearly larger |
| both | close to a random direction |

The preprocessing that looked best by feature statistics was the worst by the
only measure that counts. So the solver gets raw frames. The mask is still
learned and still used by the incremental tracker in `odometry.py`, which does
match features and does benefit — and the interface still reports what it found.

The general lesson is cheap to state and was not cheap to learn: a measurement
justifies a change only if it measures the thing the change is supposed to help.

### Frames are spaced by motion, not by the clock

The remaining failure was subtler. At a fixed 1.2 s interval, median displacement
across one lap ran from **a few pixels where the car crawled to over a hundred where it was
quick** — and the windows that came out wrong were the *fast* ones, where
consecutive frames no longer overlapped enough to be related to each other. A
clock gives the slow sections frames they do not need and starves the fast ones.

So the gap is chosen per step to hold the displacement near 5% of frame width.
On the same footage and the same frame budget that roughly halves the median
displacement and narrows its spread.

That is better and it is still not enough, which is the honest state of this
path. Solving 32-frame windows across a test lap at a fixed 0.4 s gives a
coherent camera path on **about half the sections** and a scribble on the rest — and no
image statistic tried (brightness, detail, feature count, inlier ratio,
displacement) predicts which is which. What distinguishes them is visible in the
footage: the failures are the tight corners, where the view swings hard between
frames.

Those sections are recoverable by sampling them harder. The worst corner goes
from a near-random mean turn to **a few degrees** by moving from 0.4 s between frames to 0.1 s.
So the spacing cannot be planned in advance from the pictures; it has to be
chosen by solving, measuring the result, and re-solving denser where the path is
not one a car could have driven. `scan/offline.py` does the planning; the
adaptive retry is the work in progress.

The model is `facebook/VGGT-1B`, which is **CC-BY-NC-4.0 — non-commercial only,
and a reconstruction made with it inherits that.** `describe_licence()` says so,
and `LICENSES.md` has the detail; `--model vggt-1b-commercial` loads the
separately licensed weights instead, for whoever Meta has granted them to. It
needs PyTorch, which this project deliberately does not pin (install it first,
matched to your GPU), and VGGT's own code and transformers, which the scanner
does not need and `requirements.txt` therefore does not list. They are in
`requirements-offline.txt`, and `reconstruct` checks for them and offers to
install them before it starts:

```bash
.venv\Scripts\python -m pip install -r requirements-offline.txt
.venv\Scripts\python -m pip install --no-deps "vggt @ git+https://github.com/facebookresearch/vggt.git"
```

`--no-deps` because VGGT's metadata pins numpy below 2, which pip would honour by
downgrading the numpy everything else here needs. VGGT's code is under Meta's
own research licence (the `VGGT License`), separately from its weights.

## Runs on anyone's machine

Inference goes through ONNX Runtime, not PyTorch, and picks the best backend
present:

    TensorRT -> CUDA -> DirectML -> CPU
    (NVIDIA)    (NVIDIA) (any DX12)  (anything)

**DirectML is the default**, because it is the one that reaches AMD and Intel
GPUs as well as NVIDIA. NVIDIA is faster with its own providers and is welcome to
them — installing `onnxruntime-gpu` adds the CUDA path, and the app says so when
it notices an NVIDIA card running on DirectML — but NVIDIA is not allowed to be
the only option. CPU is last so a machine with no usable GPU gets a slow scan
rather than no scan.

Measured here, same file, same output, on an RTX 5080:

| Backend | Throughput |
|---|---|
| DirectML | 54 fps |
| CPU | 3.5 fps |

The app's environment is **349 MiB and contains no PyTorch** — against roughly
3.5 GB for torch with CUDA, which would also have been NVIDIA-only. Torch is
needed exactly once, to convert a checkpoint with `tools/export_onnx.py`, and
never at scan time.

## Telling the user what to expect

A scan is a physical act: someone walks a level for several minutes. The
expensive failure is not a crash, it is finishing the walk and discovering the
hardware could only manage a coarse result. So the window measures the actual
throughput of *this* machine on startup and states, before anything can be
started, what the scan will be like — "live scanning at full detail", "walk
slowly and turn gently", or "record first and reconstruct afterwards".

Measured rather than looked up in a table of GPUs. Thermal state, laptop power
profiles and driver versions all move it enough that a table would be wrong on
half the machines it was shown to, and being wrong about this costs a wasted walk.

While scanning, the things that are actionable *while still walking* are the
prominent ones: how close the next frame is to being kept (a walk-speed meter),
how much is being kept per second, and a plain warning when almost nothing is —
which usually means standing still or facing a blank wall.

## Knowing where to look again

The panel this was built for. Reconstruction quality is not uniform, and it fails
*quietly*: a wall you walked past once, at twenty metres, in a single glance comes
out as a surface that looks like geometry rather than as an obvious hole. Finding
those places afterwards in the mesh is hard. Finding them during the scan, while
you are still standing in the level, is easy.

Coverage is scored per half-metre cell on four things, and they are not the same
thing:

| | Why it counts separately |
|---|---|
| How many times seen | Once is a guess — a depth network's error on a single view has nothing to average against |
| **From how many directions** | The one people expect least. Twenty frames walking straight at a wall are twenty views from *one* direction with no parallax between them; two views thirty degrees apart are worth more than fifty from the same spot |
| From how far | Depth error grows roughly with the square of distance |
| How well the camera was placed | Geometry fused with a doubtful pose lands in the wrong place, which is worse than not fusing it |

Multiplied, not averaged. These are conditions that each have to hold: a place
seen two hundred times from one direction at sixty metres is not two-thirds well
observed, it is badly observed, and an average would hide that behind one
excellent term.

The result is a live plan view — green where the geometry can be believed, red
where it cannot, and a distinct dark colour for never seen at all, so an
unexplored corner does not read as a badly scanned one. Weak areas are merged by
connectivity and listed with an instruction: *"Only seen from one angle. Step
sideways and look at it again."* Numbered rings on the map match the list.

What the metric cannot see, the driver can mark: **Ctrl+Alt+F10** notes where the
camera is now — a corner taken badly, a view that something blocked. Marked spots
are amber squares labelled M1, M2… on the window's map and the overlay's, are
listed under the weak spots, and are saved beside the level as
`<name>.marks.json`, in the level's own coordinates and in metres.

Connectivity matters more than it sounds. The first version grouped by a fixed
block grid and reported one neglected side room as eight separate numbered rings
in a row — and nobody reading that can tell eight places from one place counted
eight times.

## What is not the world

Two things in a game frame are not level geometry, and both wreck a
reconstruction if treated as though they were:

- **The HUD.** A crosshair is the most repeatable feature in any frame. ORB loves
  it, it matches perfectly between every pair of frames, and every match it
  contributes is evidence that the camera did not move — which compresses the
  whole reconstruction.
- **Things bolted to the camera.** A weapon, a bonnet, a cockpit frame. Real
  geometry in the wrong coordinate system: it travels with the camera, so fusing
  it smears a gun barrel along the entire path walked.

One signal covers both: they are *static in screen space while the world moves*.
The detector accumulates per-pixel change and compares each pixel against the
frame's own median, so the threshold follows how fast someone is walking instead
of assuming a speed. It learns only from frames where the camera actually moved —
a parked camera makes everything static — and refuses outright when more than
about half the screen reads as static, because that means a menu or a cutscene
rather than a HUD.

The mask is applied at **feature detection**, not only to the fused geometry.
Masking a crosshair out of the output while still letting it vote on the pose
would fix the visible symptom and keep the damaging one.

Measured on a rendered room with a synthetic HUD and weapon: 17% of the frame
correctly ignored, and the recovered walking distance closer to the truth with it
on than off.

## When tracking breaks

A break is reported rather than absorbed — but reporting it is not enough, and
the first version proved it. It simply started again from the next frame as a
fresh origin, which puts everything after the gap in its own coordinate frame,
stacked on the geometry from before it. A ground-truth run made it plain:
tracking was excellent, 35 frames of 36 placed to within a couple of centimetres,
and the path error still peaked at **8.7 metres** — entirely at the one break.

So a break is now followed by **relocalisation** against a database of past
keyframes. Until it succeeds, frames are dropped rather than fused; nothing is
ever placed at a guessed origin.

That database could also give **loop closure** — matching against keyframes
from much earlier to detect a revisit and snap the track back onto where it was —
and the code for it is there (`VisualOdometry(loop_closure=True)`), but it is
**off, and nothing in the scanner or the offline path turns it on.** On a rally
stage every stretch of road looks like every other, feature matching agrees
anyway, and on a test lap dozens of false "revisits" kept a long drive
inside a box a few metres wide (`tests/test_loop_closure_harm.py`). Drift therefore
grows for as long as someone keeps walking; recoveries are counted on screen
rather than hidden, so a track that is not a straight line has an explanation.

## Reading the HUD of a recording

`hud` reads a game's HUD out of the player's own recording after the match: the
player's own actions from the points popup (kills, assists, revives, captures...),
their deaths from the down and deploy screens, the kill feed as timed events, and
the player's own track from the minimap, as a 3DHeat table with the minimap
stitched into a map image to lay under it. Nothing
touches the game; only the player's own position is derived. Battlefield 6 is the
first profile.

```
.venv\Scripts\python -m heat3d_capture hud "<recording>.mp4" --game bf6 --player <name> -o out/match
```

Every option, the method, measured accuracy and limits:
[Reading HUD from video](https://holdi601.github.io/3DHeat-GameCapture/hud-video.html).

## Locating frames in a level

`locate` works out where each frame of the player's own recording was taken - the
camera's position and view direction - by matching the picture against renders of
the level's own geometry, for games that keep no demo or replay of where the player
was. Battlefield 6 is the first. **Experimental:** it places few real frames so far. The minimap track from `hud` is only a fallback,
and every row says which of the two placed it.

```
.venv\Scripts\python -m heat3d_capture locate build level.glb -o level.db
.venv\Scripts\python -m heat3d_capture locate frames "<recording>.mp4" --db level.db -o out/match
```

Every option, the method, measured accuracy and limits:
[Locating frames in a level](https://holdi601.github.io/3DHeat-GameCapture/locate.html).

## State

Feature complete: capture, HUD rejection, keyframe selection, depth, pose with
relocalisation (loop closure exists but is off), telemetry-driven poses, fusion, coverage,
colour projection, an in-game overlay, and a `.glb` the viewer loads with no
special handling.

| Piece | What it does |
|---|---|
| `runtime/preflight.py` | First-run dependency check that asks before installing |
| `runtime/device.py` | Backend ladder, and what to expect from this machine |
| `capture/sources.py` | Live window/monitor capture and video files |
| `depth/onnx_estimator.py` | The portable depth path the app uses |
| `depth/estimator.py` | The PyTorch path, for conversion and scale anchoring |
| `pose/odometry.py` | Where the camera was, with the scale chained frame to frame |
| `fusion/volume.py` | Depth maps into one surface, and a mesh out of it |
| `fusion/coverage.py` | What was seen well, and what to go back to |
| `scan/session.py` | A scan: settings, keyframe policy, progress, stop |
| `scan/reconstruct.py` | Keyframes into geometry and a coverage report |
| `telemetry/forza.py` | Decodes Forza's UDP feed, discovering its own layout |
| `telemetry/fulllap.py` | Every Forza channel, a lap file at a time, relayed on |
| `telemetry/kunos.py` | AC, ACC, AC EVO and AC Rally from shared memory |
| `telemetry/rally.py` | EA SPORTS WRC, DiRT Rally 2.0 / 1 / DiRT 4 and Richard Burns Rally over UDP |
| `telemetry/beamng.py` | BeamNG.drive through the `heat3d` protocol mod |
| `telemetry/lapfile.py` | The `heat3d-lap` document every recorder writes |
| `geometry/glb.py` | Writes the viewer's GLB contract |
| `ui/preview.py` | Depth, coverage map and health, as pictures |
| `capture/screenmask.py` | Finds the HUD and anything bolted to the camera |
| `pose/telemetry_pose.py` | Exact poses from Forza, aligned to capture time |
| `fusion/texture.py` | Colour projected from the frames that saw best |
| `ui/overlay.py` | Click-through feedback drawn over the game |
| `hud/` | The player's own actions (points popup), deaths, minimap track and the kill feed from a recorded video (Battlefield 6 first) |
| `locate/` | Where each frame of a recording was taken, against renders of the level |
| `tests/test_accuracy.py` | Ground truth: a known room, a known path |

### Accuracy, measured

`tests/test_accuracy.py` renders a room of known size from a known camera path
and reconstructs it, so the error is a number rather than an impression. A mesh
from real gameplay can only be eyeballed, and "looks about right" is exactly the
standard that lets a systematic error through.

On a 36-frame walk through a 12 x 8 m room:

| | |
|---|---|
| Frames placed | 36 of 36 |
| Mean path error | under 0.35 m |
| Walked distance | within 10% of truth |
| Surface on a real wall | over 75% within one voxel |

The depth fed to that test is analytic, which is deliberate: it isolates pose,
scale and fusion from the network, so a failure there is unambiguously in the
geometry code. How the network itself does on real gameplay is a separate
question no synthetic scene can answer.

### Known limits

- **No loop closure.** It exists in the tracker but is off and never switched
  on, because on repetitive scenes it closes loops that are not there; drift is
  not pulled back at a revisit. Even switched on it would not be a pose graph:
  geometry already fused stays where it was put.
- **Colour has no exact occlusion test.** A vertex hidden behind nearer
  geometry in a frame is skipped by a coarse depth test against the mesh's own
  vertices, which misses an occluder the mesh does not contain (a passing car,
  a cockpit pillar outside the HUD mask).
- **Field of view is assumed, not measured.** It is the one number the scanner
  has to be told. Too narrow and the level reconstructs deeper than it is.
- **Depth is estimated, not read.** The ceiling of the whole approach, and the
  price of never touching the game process.
- **No texture atlas.** Colour is per-vertex (`COLOR_0`), which Blender and other
  glTF tools read, and which the viewer shows behind the *Captured colour*
  switch in its Background / level panel. Per-vertex rather than an atlas because the viewer's
  default look is a grey map under saturated heat — colour is there to find the
  road on a scanned circuit, where geometry alone does not separate it from the
  verge, and is switched off again to read the heat. An atlas would multiply the
  file size to serve a view that is deliberately not the default.
- **Feed-forward solving is not live.** It needs the whole window before it can
  answer, so it runs over a recording rather than while walking. The incremental
  tracker is what gives feedback during a capture.

### Measured here

A test clip on a desktop GPU, through the shipped ONNX path:

| Preset | Views kept | Depth throughput |
|---|---|---|
| Draft | about 1 in 7 | about 50 /s |
| Balanced | about 1 in 4 | about 50 /s |
| Detailed | about 1 in 2 | about 40 /s |

Depth is comfortably faster than capture, so live scanning is not depth-bound —
which is the result that decides whether the feedback is useful while walking.

A full run through the whole pipeline placed every keyframe,
fused them, and wrote a `.glb` that the viewer's own parser loads and classifies
from its labels.

## Running it

Double-click **`scan.bat`**.

The first run checks what is missing *before* anything needs it, says what each
piece is for in plain terms and what the download comes to, and asks. Nothing is
installed without a yes. The behaviour this replaces is a traceback:
`ModuleNotFoundError: No module named 'cv2'` is correct and useless — it names
one missing piece out of seven, says nothing about how to get it, and reads as
"this program is broken" rather than "this program is not finished installing".

Three rules it follows:

- **Everything is checked first.** Fixing one missing package only to hit the
  next is the worst version of this.
- **Silence is not consent.** A double-clicked shortcut has no terminal to answer
  at, and that is read as no, not as yes.
- **It installs into this tool's own folder**, never system-wide. The machine
  this was built on already had three conflicting copies of onnxruntime in its
  global Python from unrelated projects; adding a fourth would have been the
  wrong kind of helpful.

The viewer's own `start.bat` does the same for Node.js and its packages.

The depth model has to be converted once before anything can be scanned, and the
window offers to do it rather than naming a command. That matters more than it
sounds: the converter needs PyTorch, which the scanner deliberately does not ship
— a gigabyte, and NVIDIA-shaped, for a step that runs once. An instruction to run
`tools/export_onnx.py` would have failed at the next line with a missing import,
and looked like the user's fault.

With more than one converted model in `models/`, the window takes the
commercially usable `depth-small-*` (Apache-2.0) whenever it is there, whatever
else sits beside it, and says which file it took and under which licence. A
non-commercial Base or Large model is used only when it is the only one.

By hand:

```bash
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m heat3d_capture.ui        # offers to build the model
```

Verified here: Python 3.13, onnxruntime-directml 1.24.4, PySide6 6.11,
RTX 5080 — and the same environment with no NVIDIA-specific package in it.

## Forza telemetry

Turn it on in the game: **Settings → HUD and Gameplay → Data Out**, set to `ON`,
IP `127.0.0.1`, port `5300`. Forza Motorsport additionally offers a packet format
— it must be **Dash**, not Sled; Sled carries no position at all.

The decoder works out the packet layout itself rather than assuming it. The
published descriptions of the Horizon variant disagree about the padding between
the two halves of the packet, and the arithmetic does not close, so instead of
picking one the decoder tries the candidates and keeps whichever makes the Sled
block's velocity vector agree with the dash block's scalar speed. Those are the
same quantity stored in different sections, so only a correct layout reconciles
them.

This needs the car to be *moving*: while it is parked every candidate reads zero
and they all agree, which proves nothing. Detection waits rather than locking in
a coin flip, so drive a few metres before expecting output. (The check compares
lengths only: the Sled velocity is in the car's own frame — x right, y up, z
forward — not the world's, and its length is the speed either way.)

Forza's world is Y-up, as the lap files keep it, and the telemetry poses are
taken exactly as sent: a scan placed by them comes out in the game's own
coordinates, on the same ground as the laps recorded over it. That world is
left-handed, so the scan is too (the viewer detects a mirrored world from the
laps). A frame captured during a gap in the feed is placed visually, carrying
on from the last telemetry pose, until the feed answers again.

### Recording just the route

```bash
.venv\Scripts\python -m heat3d_capture route -o lap     # drive, then Ctrl+C
```

No depth model, no GPU, no capture — it listens on the telemetry port and saves
the route while it is being driven: every couple of seconds once something new
has arrived (less often on a very long session, so saving never takes more than
a twentieth of the time), and once more however it stops. Each save is written
beside the file and then moved over it, so what is on disk is always a whole,
readable route — after a crash, at most the last few seconds short. That is the
point of it being separate: a scan holds the route in memory and writes it only
if the whole run succeeds, and a lap that is lost because a later stage failed
has to be driven again, with the game running and the right track loaded.

It writes `lap.npz` and `lap.json`, and the JSON is readable without this
project on purpose. The positions are the game's own world coordinates, which
makes them the handle for finding the same ground in the game's files:

```bash
cd ../3DHeat-GameFiles   # https://github.com/Holdi601/3DHeat-GameFiles
python -m heat3d_gamefiles course ../3DHeat-GameCapture/lap.json -o map.glb
```

That exports the track the lap ran over straight out of the shipped archive —
exact geometry rather than an estimate of it: the ground with its road, verge
and grass textured, and the kerbs, guardrails, tyre walls and signs placed on
it. It finds the installed game and the right track by itself. See
[3DHeat GameFiles](https://github.com/Holdi601/3DHeat-GameFiles).

### Laps somebody already drove

FH Companion keeps a folder per course under
`%LOCALAPPDATA%/FHCompanion/laps`, a file per lap, sampled about every five
metres. That is better than a fresh drive in the way that matters: the laps are
already repeated, and repetition is what turns a route into analysis.

```bash
.venv\Scripts\python -m heat3d_capture laps                       # what is there
.venv\Scripts\python -m heat3d_capture laps "<course>" -o races/course
```

Two files come out. `course.json` is the same route file as above, so the map
extractor takes it unchanged — or skip it and name the course, which reads the
same library directly:

```bash
cd ../3DHeat-GameFiles   # https://github.com/Holdi601/3DHeat-GameFiles
python -m heat3d_gamefiles course "<course>" -o ../3DHeat-GameCapture/races/course.glb
```

`course.csv` is every sample of every lap — position,
speed, throttle, brake, steer, lateral and longitudinal g, gear, standing water,
distance along the lap and time since its start.

The column names are chosen so the viewer maps the whole thing without being
told: `lap` becomes the session, so two laps by one car are never joined into one
track; `car` becomes the thing that moves; `car_class` becomes the group to
colour by; `elapsed` becomes the time axis, which lines every lap up at its own
start rather than scattering them across the fortnight they were driven in.

**The check that matters** is whether the extracted ground is really under the
recorded car. Everything upstream can be wrong and still produce a handsome
mesh — of somewhere else. On the test courses the car sits a
median of a few tenths of a metre above the surface directly beneath it — ride
height — including under and over bridges, and there is no
room in it for an error of even a couple of metres. `tests/test_course_ground.py`
pins it for any exported course:

```bash
HEAT3D_COURSE=.out/courses/<course> .venv\Scripts\python -m pytest tests/test_course_ground.py
```

It is not meant for courses with big jumps: there the car spends a good part of the
lap metres in the air, over ground that is there.

The course's shape *is* in the terrain — the corridor and its camber are there
in the mesh. Kerbs, guardrails, tyre walls and bridges are not: they
are separate models placed on it, which the `course` export adds, and the kerbs
among them sit a median of 3 cm above the terrain. So the height is not a layer
of track missing from the terrain; it is the car's own reference point above its
wheels.

### Every channel, for the Race analysis tab

FH Companion keeps thirteen channels every five metres: enough to see a line
and a speed trace, not enough to say *why* a lap was slow. The game sends a
great deal more sixty times a second - every wheel's slip ratio, slip angle,
temperature, suspension travel and rotation speed, RPM, power, torque, yaw rate.
`telemetry` keeps all of it, a file per lap:

```bash
.venv\Scripts\python -m heat3d_capture telemetry -o laps                             # game -> 5300
.venv\Scripts\python -m heat3d_capture telemetry -o laps --forward 127.0.0.1:5301    # and FH Companion keeps working
```

The game sends Data Out to one address, so with `--forward` this listens on the
game's port and passes every packet on unchanged: set the game to 5300 and FH
Companion to 5301, and both record. A lap closes when the game's lap counter
moves on, with the game's own lap time; a point-to-point race is kept as a run.
Forza Horizon and Forza Motorsport (including the 2023 layout, with tyre wear
and the track id, kept as `lap.trackOrdinal`) are told apart by their packet
length. The car's own velocity is written as `latVel`, `vertVel` and `longVel`,
so the viewer reads the drift angle off it; `meta` says the slip channels are
Forza's normalised kind (`peak`); `track` is null, because the game does not
name it.

The Assetto Corsa games publish their telemetry as Windows shared memory, which
any app may read - nothing is injected into the game:

```bash
.venv\Scripts\python -m heat3d_capture telemetry --game acc -o laps       # ac, acc, acevo, acrally
```

All four share one physics layout for its first 800 bytes, including each
tyre's contact point in world coordinates, which is where the position comes
from. AC and ACC count laps; AC EVO and AC Rally are split where the car passes
the point recording began, and a stage closes when the car stops at its end.
Kunos's slip ratio and slip angle are physical values, so they are divided by a
typical peak (0.12, and 8 degrees) to read like Forza's "1 is the edge of grip";
the raw values are kept alongside, and the file says which scale it used. Where
grip actually ends, the viewer measures per car from the laps themselves. The
car-frame velocity (for the drift angle) and ABS and traction control acting
(ACC, AC EVO, AC Rally) are recorded too.

The rally games send UDP, each switched on in its own settings:

```bash
.venv\Scripts\python -m heat3d_capture telemetry --game wrc --configure "<Documents>/My Games/WRC/telemetry/config.json" -o laps
.venv\Scripts\python -m heat3d_capture telemetry --game dirtrally2 -o laps   # dirtrally, dirt4: extradata="3" in hardware_settings_config.xml
.venv\Scripts\python -m heat3d_capture telemetry --game rbr -o laps          # NGP's udpTelemetry=1, port 6776
```

`--configure` switches EA SPORTS WRC's default `wrc` packet on (the file is
backed up first). A stage closes when the car has covered the stage's length or
the game flags the finish; a restart abandons the partial run. `--surface tarmac`
(or `loose`, `snow`, `ice`, `mixed`) writes the stage's surface into each file;
without it the file names none, and the viewer works it out — from the stage's
or event's name, else from how the car was driven on it, and loose when nothing
tells. None of them sends tyre slip: the lap file
keeps each wheel's contact patch speed, and the viewer derives slip and the
drift angle from it and the car's axes.

BeamNG.drive has no fixed telemetry packet with wheels in it, so a small
protocol mod sends one:

```bash
.venv\Scripts\python -m heat3d_capture telemetry --game beamng --install     # copies mods/beamng/heat3d into the game's mods
.venv\Scripts\python -m heat3d_capture telemetry --game beamng -o laps
```

then Options > Other > Protocols, "others", port 4460. Trackmania's is an
Openplanet plugin (`mods/trackmania/Heat3dRecorder`, `--game trackmania
--install`), loaded in Openplanet's developer mode; it writes a CSV per run into
its storage folder (`OpenplanetNext/PluginStorage/Heat3dRecorder`), which the
viewer reads as it is.

None of the rally, BeamNG or Trackmania recorders has been run against the live
game yet: they are built and tested on packets made from the documented layouts,
and each checks its packets as they arrive and says so when a layout does not
match. [`docs/games.md`](docs/games.md) has the sources and what is not
yet confirmed.

Every lap file is a `heat3d-lap` document: channels as columns under
canonical names, per wheel as `tireTemp.FL` and so on - see
[`docs/lap-format.md`](docs/lap-format.md). Drop the files on the
viewer's Race analysis tab. iRacing needs no recorder: its
own `.ibt` files load directly.

### Completeness

The telemetry recorders follow 3DHeat's
[converter rule](https://github.com/Holdi601/3DHeat/blob/main/docs/converters.md):
what the game sends is decoded or kept, never dropped. A lap file holds the
laps; beside it, every packet or page that arrived - in the menus, between
laps, parked, the bytes no field names - is kept whole in
`<stamp>_<game>.raw.parquet` (zstd; columns `time`, `ms`, `type`, `used`,
`payload`, `text`, as the watcher's `heat.raw.parquet`), written as it arrives
into a `.raw.bin` so a crash loses nothing and turned into Parquet when the
recorder stops (without pyarrow the `.raw.bin` stays, readable by
`lapfile.read_frames`). `<stamp>_<game>.summary.json` holds the self-check:
per `type`, how many items came, how many also went into lap files (`used`),
and `lost`, which is 0. The viewer skips both when a folder is loaded.

**Read** - into the lap files:

- Forza (`telemetry`): every field of the Sled and dash blocks, the 2023
  tail (tyre wear, track id) and now also the game's clock (`timestampMs`),
  race time and best and last lap as channels; the car once, in `car`. The
  bytes no published layout names (13 in a Horizon packet, between the two
  blocks) go into the lap file as `unparsed` - their byte ranges and, per
  sample, their hex - so the lap file alone holds the whole packet.
- Assetto Corsa games: everything the physics page decode reads, now
  including the page counter, the steering as sent, the world velocity, the
  pitch and roll rates, the aids' raw slots, and per wheel the slip and the
  contact point.
- EA WRC, DiRT, RBR: everything the packet decode reads - for WRC also the
  world velocity and acceleration, the car's axes, hub speeds, the game clock
  and rpm limits; for DiRT all 66 floats (those without a settled name as
  `float<i>`); for RBR attitude, progress and distance to the end.
- BeamNG: the mod's whole struct, now including the ground material per
  wheel, the surface speed's sign and the car's axes.
- `route`: the moving car's positions, as before; `laps` (FH Companion):
  every sample field of every lap file (a field a later FH Companion adds
  becomes a CSV column of its own), and in the route JSON `courseInfo`
  (course.json), `lapInfo` (every lap file's own fields: car name, drivetrain,
  power, mode, wet fraction, tune, ...) and `unreadable` (lap files that could
  not be read, named rather than skipped in silence).

**Kept raw** - in `<stamp>_<game>.raw.parquet` (`route -o lap`:
`lap.raw.parquet`), under `type`:

- Forza: every packet by its format - `dash-horizon` (324 bytes), `dash`
  (311), `dash-fm2023` (331), `sled` (232), `<n>-byte` otherwise.
- Assetto Corsa games: each page as mapped (physics 800 bytes, graphics and
  static 256), each time it changes, under the mapping's name
  (`acpmf_physics`, `acevo_pmf_static`, ...). The watcher keeps the whole
  mapping region; this recorder keeps the bytes it maps.
- EA WRC `session_update` (or `wrc <n>-byte`), DiRT `extradata3` /
  `extradata3-64`, RBR `telemetry` (or `rbr <n>-byte`), BeamNG `H3D1` (or
  `<n>-byte`).

**Not available**:

- other cars: none of these games' telemetry describes them;
- the track's name: Forza Horizon never sends one, Motorsport 2023 a number;
- physics ticks between reads of the Assetto Corsa pages (the recorder reads
  up to 200 times a second, the game writes up to 333);
- for RBR, its speed unit and axes, which are not documented;
- Trackmania: the Openplanet plugin writes its CSV in the game's storage
  folder, and what it records is what the plugin chooses.

**Size**, before compression; packets differ little from one to the next and
zstd keeps a fraction: Forza about 85 MB an hour (60 packets a second),
WRC and DiRT about 65-70 MB, RBR about 160 MB, BeamNG about 80 MB (100 a
second), the Assetto Corsa pages about 600 MB at the 200 Hz read (the
800-byte physics page each time the game has written a new one; much of it
zeros, which compress to almost nothing).

## Tests

```bash
.venv\Scripts\python -m pytest tests/ -q     # several hundred checks
```

`tests/test_launch.py` runs the real entry point as a subprocess and asserts the
QApplication invariant directly. It exists because the first build crashed on
launch, every time, and every other test passed: they all construct a
`QApplication` themselves and then call `build_window()`, which is convenient and
skips the one sequence a user performs. A component test that builds its own
environment cannot see a fault in how the environment is built.

The tests that need a converted model skip themselves until `tools/export_onnx.py`
has been run; the torch-based tests skip without CUDA. Everything else — the GLB
contract, the telemetry layout search, the keyframe policy, the backend ladder —
runs anywhere. The GLB contract is additionally
tested from the other side, in the viewer's own tests, which generate
a reference level through this exporter's own writer and parse it with the
viewer's real parser — so the file format stays under test on both sides of the
language boundary, with no game and no capture hardware.

---

## Part of 3DHeat

3DHeat GameCapture is one of the free tools around the 3DHeat telemetry viewer. Each is its
own project, with its own releases and licence:

| Tool | What it does | Docs |
|---|---|---|
| [3DHeat viewer](https://github.com/Holdi601/3DHeat) | shows heatmaps, races and matches in 3D, in the browser | [docs](https://holdi601.github.io/3DHeat/) |
| [GameFiles](https://github.com/Holdi601/3DHeat-GameFiles) | courses and levels out of the files games ship, as 3D models | [docs](https://holdi601.github.io/3DHeat-GameFiles/) |
| [GameCapture](https://github.com/Holdi601/3DHeat-GameCapture) | lap telemetry from racing games; levels rebuilt from gameplay video | [docs](https://holdi601.github.io/3DHeat-GameCapture/) |
| [Unreal Exporter](https://github.com/Holdi601/3DHeat-UnrealExporter) | an Unreal Editor plugin that exports a level as a 3D model | [docs](https://holdi601.github.io/3DHeat-UnrealExporter/) |
| [CS2](https://github.com/Holdi601/3DHeat-CS2) | Counter-Strike 2 demos into match files; maps into 3D models | [docs](https://holdi601.github.io/3DHeat-CS2/) |
| [Watcher](https://github.com/Holdi601/3DHeat-Watcher) | records your play in the background from what games publish | [docs](https://holdi601.github.io/3DHeat-Watcher/) |
| [Ext-WarThunder](https://github.com/Holdi601/3DHeat-Ext-WarThunder) | War Thunder replays into match files | [docs](https://holdi601.github.io/3DHeat-Ext-WarThunder/) |
| [Ext-WoT](https://github.com/Holdi601/3DHeat-Ext-WoT) | World of Tanks replays into match files | [docs](https://holdi601.github.io/3DHeat-Ext-WoT/) |
| [Ext-WoWs](https://github.com/Holdi601/3DHeat-Ext-WoWs) | World of Warships replays into match files | [docs](https://holdi601.github.io/3DHeat-Ext-WoWs/) |
| [Ext-Squad](https://github.com/Holdi601/3DHeat-Ext-Squad) | Squad server demos into match files | [docs](https://holdi601.github.io/3DHeat-Ext-Squad/) |
| [Ext-DCS](https://github.com/Holdi601/3DHeat-Ext-DCS) | DCS World maps into 3D models | [docs](https://holdi601.github.io/3DHeat-Ext-DCS/) |
| [Ext-IL2](https://github.com/Holdi601/3DHeat-Ext-IL2) | IL-2 Sturmovik maps into 3D models | [docs](https://holdi601.github.io/3DHeat-Ext-IL2/) |
| [Ext-Dota](https://github.com/Holdi601/3DHeat-Ext-Dota) | the Dota 2 map from your own install as a 3D level | [docs](https://holdi601.github.io/3DHeat-Ext-Dota/) |
| [Ext-DotaReplay](https://github.com/Holdi601/3DHeat-Ext-DotaReplay) | Dota 2 replays | [docs](https://holdi601.github.io/3DHeat-Ext-DotaReplay/) |
| [Ext-Riot](https://github.com/Holdi601/3DHeat-Ext-Riot) | League of Legends and VALORANT replays (what they carry unencrypted) | [docs](https://holdi601.github.io/3DHeat-Ext-Riot/) |
| [Ext-Forza](https://github.com/Holdi601/3DHeat-Ext-Forza) | Forza courses, races and cars from your own install | [docs](https://holdi601.github.io/3DHeat-Ext-Forza/) |
| [Ext-Battlefield](https://github.com/Holdi601/3DHeat-Ext-Battlefield) | Battlefield levels (Frostbite) as 3D levels | [docs](https://holdi601.github.io/3DHeat-Ext-Battlefield/) |
| [Ext-BeamNG](https://github.com/Holdi601/3DHeat-Ext-BeamNG) | BeamNG.drive courses | [docs](https://holdi601.github.io/3DHeat-Ext-BeamNG/) |
| [Ext-ACRally](https://github.com/Holdi601/3DHeat-Ext-ACRally) | Assetto Corsa Rally stages as courses | [docs](https://holdi601.github.io/3DHeat-Ext-ACRally/) |
| [Ext-Reforger](https://github.com/Holdi601/3DHeat-Ext-Reforger) | Arma Reforger worlds (Enfusion) as 3D levels | [docs](https://holdi601.github.io/3DHeat-Ext-Reforger/) |
| [Ext-R6](https://github.com/Holdi601/3DHeat-Ext-R6) | Rainbow Six Siege match replays | [docs](https://holdi601.github.io/3DHeat-Ext-R6/) |

## Updates

3DHeat GameCapture checks this repository's releases when it starts (at most every few
hours, never holding it up for more than a few seconds), says when a newer
version is out, and offers to update: a clone with `git pull` when it has no
local changes, a downloaded copy by replacing its files from the release archive,
after checking the archive is the version it claims. Your own files - recordings,
settings, exports - are never touched. To update on request: `python -m heat3d_update`.
`HEAT3D_NO_UPDATE=1` switches the check off.

## What the files are called

A lap or session of a game that tells its track is named by what it is: `<Map>/<Map>_<Mode>_<Type>[_<Event>-<Year>][_<TeamA>-vs-<TeamB>]_[<date>-]<id>`, for example
`Monza/Monza_Race_ferrari-488-gt3_2026-11-20-20-15-03-acc-session.json`. Sorted by name, the matches that belong together
stand together, so a group is picked and loaded in one go. `_` stands only between the fields; what a file does not say is
`unknown-mode` or `unknown-type`, never a guess; event and teams are there only when the file names them.

## Licence

MIT - see [`LICENSE`](LICENSE), and [`LICENSES.md`](LICENSES.md) for the
third-party packages and models it uses.

The tools read what the game shows on screen and the telemetry it publishes, on your own
computer. Nothing from a game is shipped or redistributed - no game assets, no game code, no
DLLs - and what the tools produce stays on your machine. 3DHeat GameCapture is not affiliated with or endorsed by any game publisher. Game names and
related trademarks belong to their owners. Rights holders: open an issue at
[github.com/Holdi601/3DHeat-GameCapture/issues](https://github.com/Holdi601/3DHeat-GameCapture/issues) -
we respond quickly and remove anything on request.

Documentation: the [GameCapture site](https://holdi601.github.io/3DHeat-GameCapture/) (from `docs/`),
and the viewer's at [holdi601.github.io/3DHeat](https://holdi601.github.io/3DHeat/).

# Changelog

## 1.8.1

- **DiRT rallycross: every lap is a lap.** Only a part of the first lap was kept, the laps after it were missing. (Everything
  the game sent is in the `.raw.parquet` beside the laps.)
- **A lap recorded from its middle on is a part.** In Forza, Assetto Corsa and ACC it was called whole, with the time of
  the whole lap, when the recorder was started while driving.
- **ACC, every car: each lap has the name of who drove it.** In a team race all laps of a car had the last driver's name,
  and a car that had left the race lost its names.

## 1.8.0

- **Every recorded lap says whether it is whole.** A lap with a missing stretch, or one not driven from line to
  line, is marked as a part.
- **Laps show up in the Library by themselves.** A folder you chose yourself stays as it is, and laps recorded
  before stay where they are.
- **Every conversion tells you whether it is complete.** It looks for missing units, impossible positions and
  missing kills, and says what is not right.
- **Coming from 1.7.0 or older:** updating inside the old program does not work on Windows. Close it, click the file
  that ends in `windows-x64.zip` under **Assets** on this page, unpack it into a new folder and start it from there.
  Your settings stay. You do this only once: after that, updates install themselves. If you use the 3DHeat app, it
  updates its tools for you.

### Details

- Every conversion checks itself: are the units there, inside the map, moving at a plausible speed,
  for the whole length, with their kills? The answer, `good` or `incomplete` with the reason, is in the
  table's footer (`heat3d_check`), in the match document (`selfCheck.check`) and on one `HEAT3D_CHECK` line per file
  (https://github.com/Holdi601/3DHeat/blob/main/docs/converters.md#the-verdict).
- Every recorded lap says whether it is whole (`selfCheck.check` in the lap, or in each lap of a session): positions
  there, the way driven fits the speed, no stretch missing in the middle, the length fits the game's lap time. A lap
  not driven or recorded from line to line is said to be a part, not blamed.
- A check for new maps reads a game's item lists and hashes its big archives again only when the game or the tool changed,
  and no longer holds the PC up while it runs.
- Laps go to the 3DHeat library's own folder for the game by default, so they show up in the Library by themselves.
  Laps recorded before stay where they are.

## 1.7.0

- `motec`: MoTeC i2 logs (`.ld`, with the laps from the `.ldx` beside them) as `heat3d-session` files for the
  Race analysis tab: every channel with its unit, laps to the millisecond, `valid` and `tyresOut` per lap, what never
  changed under `constants` and `conditions`, the position from `Car Coord` or GPS. A log without a position is
  refused with that reason. Also a task in the standalone window ("Convert MoTeC logs (.ld)").
- `acgym`: the AssettoCorsaGym dataset (CC BY 4.0, credited in every file written): human and MPC laps from its
  MoTeC logs, agents' episodes from its `.pkl` and `.csv` files cut into laps, the driver from the recording's
  folder, an `index.json` of every lap.
- `safepickle`: reads a Python pickle's numbers, lists, dicts and numpy arrays without running anything in it;
  every other instruction stops the read.

## 1.6.1

- A scan placed by Forza's telemetry says in the file that it lies in Forza's own, left-handed world
  (`asset.extras.game`), so the viewer turns it the right way round together with the laps.

## 1.6.0

- A lap or session of a game that tells its track is named by what it is: `<Map>/<Map>_<Mode>_<Type>[_<Event>-<Year>][_<TeamA>-vs-<TeamB>]_[<date>-]<id>`, for example
  `Monza/Monza_Race_ferrari-488-gt3_2026-11-20-20-15-03-acc-session.json`. Sorted by name, the matches that belong together
  stand together, so a group is picked and loaded in one go. `_` stands only between the fields; what a file does not say is
  `unknown-mode` or `unknown-type`, never a guess; event and teams are there only when the file names them.

## 1.5.0

- ACC: every car of a session from the game's broadcasting interface (`telemetry --game acc --broadcast`):
  each car's laps with its driver's name, race number, team and car model (the shared memory's `carModel`
  name, as the ACC tool's car file keys it), position, heading, speed, gear and place, 10 times a second.
  It works while a replay plays in the game too, so a saved replay played back in ACC gives every car of it.
  The recorder only registers and asks for the entry list and the track; it sends no commands.
  `--setup-broadcasting` switches the interface on in ACC's `broadcasting.json` (backed up first).
- The interface gives X and Y only: with the track's course card from the ACC tool in the levels folder, the
  way they lie on the course is found from the data and the heights come from the racing line.

## 1.4.0

- `plugin.json`: the manifest 3DHeat's Games page reads to know what this tool does, which games it is
  for and how to call it. The release archive carries it and the tool's icon (`icon-64.png`) beside the
  program.
- The shared app (3DHeat extractor kit) with new-content detection: `status --json` reports content
  entries and the install's new items beside the maps, and `check-new [--json] [--auto-extract]` is the
  unattended check that skips the game while it runs or updates and extracts only what is new (never
  replaces files).
- Outputs made before the extract record (`.heat3d-extract.json`) existed are no longer all called
  outdated: when every output is newer than the game files it was made from it counts as current
  (`"untracked": true` in `status --json`), otherwise outdated.

## 1.3.0

- An icon by the clock while it records (Windows): its tooltip and the first line of its menu say what is
  being recorded and for how long; Open brings the window back, Pause stops the recording (what was
  recorded is saved) and Resume starts the same one again, Quit stops it and ends the program. Closing
  the window during a recording keeps recording in the background instead of asking.

## 1.2.0

- The Assetto Corsa games (`--game ac`, `acc`, `acevo`) write one `heat3d-session` file per session: every lap
  and the runs between them, rewritten after each lap; `--per-lap` keeps one `heat3d-lap` file per lap.
- AC and ACC: the graphics page's position along the lap, sector, lap time so far, race position and pit flags
  are written per sample (`lapFraction`, `sector`, `lapTimeMs`, `racePosition`, `inPit`, `inPitLane`), ACC's
  valid-lap flag too (`lapValid`); the static page's track layout, track length, sector count, the car's skin,
  top rpm, fuel capacity and tyre radii go into the file.
- ACC and AC EVO: the other cars' positions from the graphics page's table of every car, 10 times a second,
  in the session file's `others`; written only when the table's entry for the player matches the player's own
  position.
- AC EVO: its own graphics page is read, after the published SharedFileOut.h layout (2026-04-28): laps close where
  the game's position along the lap passes the line, with the game's lap time; the track's layout and length
  and the car's model id are written.
- A lap the game counted but that was joined part-way round is written as a run, not a complete lap.
- Its own icon: the 3DHeat cube with a text badge for its game (letters in 3DHeat's colours), as the
  program, window, taskbar and docs icon.
- A new window: the 3DHeat look in dark and light (follows the system, switchable), the logo and
  icon, sharp at any display scaling. Four steps: find the game (each requirement with its fix),
  choose (maps ticked when there is something to do, filters, search; jobs with their fields
  inline), work (progress, time left, cancel), done (open in 3DHeat, open the output folder, and
  for a failure what went wrong and what to do, copy details, report a problem).
- No console window on Windows: the program is a window program. From a terminal it still prints
  as before; `heat3d-gamecapture-cli.cmd` beside it waits for it in a terminal and passes its exit code.
- The update offer in the same look: Update now / Later / Skip this version, and "Update
  automatically" from the dialog.
- CI draws every page and dialog of the window (on Linux under a virtual display) and checks the
  Windows build is a window program.
- Recording runs until you press Stop, with a pulsing record mark, the time it has run and the
  last lap line; the game is picked from a list (no typing of short names).

## 1.1.0

- A standalone lap recorder for Windows, Linux and macOS (no Python needed), built by CI with a `SHA256SUMS`
  file. Without arguments it opens a window that starts and stops the recorder for a game (Forza, the Assetto
  Corsa games, EA WRC / DiRT / RBR, BeamNG.drive), converts a course from an FH Companion lap library, and
  checks for updates. `heat3d-gamecapture <command>` runs the tool's commands unchanged; `--check --json` for
  scripts. The scanner and the offline reconstruction stay with a source install.
- A `pyproject.toml` with the recorders' own needs (numpy, pyarrow) and the `heat3d-capture` command;
  `heat3d_capture.__version__` is set. Tests that need a library only the scanner or the reconstruction uses
  skip where it is not installed.
- Updates ask first (update now / later / skip this version) unless automatic updates were chosen
  (`--auto-update`, the window's checkbox, or `HEAT3D_AUTO_UPDATE=1`); `heat3d_update.startup` asks through the
  same code.

## 1.0.4

- The depth estimator answers an empty batch with nothing before it needs PyTorch, so the test
  suite passes on an install without it.

## 1.0.3

- `locate`: where each frame of the player's own recording was taken, against renders of the level
  (experimental).
- Completeness self-check and raw sidecars: every recorder keeps every packet whole.
- Scan `.glb` files say their unit (`extras.unit_metres: 0.01`), so `locate` reads a scan at its
  true size instead of 100 times too big.
- Documentation: Before you start, generated command reference, maintaining checklist.
- README: a quick start for new users.

## 1.0.2

- `hud`: the player's own actions, deaths, minimap track and kill feed from a recording.
- The documentation site.

## 1.0.1

- Updates: each tool remembers its own release check.

## 1.0.0

- GameCapture on its own: lap telemetry recorders, level reconstruction, licence, updates.

## Docs

Where each feature is documented (pages under [docs/](docs/), published at
[holdi601.github.io/3DHeat-GameCapture](https://holdi601.github.io/3DHeat-GameCapture/)):

| Feature | Page |
|---|---|
| First steps: Python, a terminal, the first command | [before-you-start.md](docs/before-you-start.md) |
| Every command and option, every output column (generated) | [cli-reference.md](docs/cli-reference.md) |
| Commands, step by step | [commands.md](docs/commands.md) |
| `telemetry`: lap files from every game | [telemetry.md](docs/telemetry.md) and the `telemetry-*.md` pages |
| The `heat3d-lap` file | [lap-format.md](docs/lap-format.md) |
| Lap and stage splitting | [lap-splitting.md](docs/lap-splitting.md) |
| Slip and derived channels | [slip-and-drift.md](docs/slip-and-drift.md) |
| Completeness self-check, raw sidecars | [telemetry.md](docs/telemetry.md) |
| `route`, `laps` | [commands.md](docs/commands.md), [games.md](docs/games.md) |
| The scan window | [reconstruction-scan-ui.md](docs/reconstruction-scan-ui.md) |
| Level reconstruction | [reconstruction.md](docs/reconstruction.md) and the `reconstruction-*.md` pages |
| `reconstruct` (offline) | [reconstruction-offline.md](docs/reconstruction-offline.md) |
| The `.glb` output, its unit | [glb-output.md](docs/glb-output.md) |
| `hud` | [hud-video.md](docs/hud-video.md) |
| `locate` | [locate.md](docs/locate.md) |
| Updates | [updates.md](docs/updates.md) |
| Releasing, keeping the docs current | [maintaining.md](docs/maintaining.md) |

# Sudoku (ナンプレ) Android App — Requirements & Architecture

Status: requirements draft (2026-12-29). Branch: `feature/sudoku`.
Purpose: a hand-off document so any model/developer can pick up the architecture and the work breakdown without re-deriving the context.

## 1. Project Overview

An offline Sudoku (Nanpre) game for Android, written in Python with Kivy and packaged as an APK/AAB by Buildozer. No network access; everything runs locally on the device. The existing repo already provides the Kivy + Buildozer CI build environment at the project root (reusable as-is).

## 2. Tech Stack & Environment

- **Framework:** Kivy (Python)
- **Build tool:** Buildozer via python-for-android (targets APK debug; AAB possible later)
- **External communication:** none — fully offline
- **Screen:** portrait-locked, responsive square 9x9 grid
- **Pinned versions (must match `buildozer.spec` exactly — CI cache key is `hashFiles('buildozer.spec')`):**
  - Python target/host: `3.11.6`
  - Kivy: `>=2023.7.16,<2024.1.1`
  - Cython: `0.29.36`
  - pip `==24.0`, setuptools `<70`
- **Android toolchain (already set up in CI/root):** JDK 17, target API 34, min API 24, NDK 25b, build-tools `34.0.0`, `android.archs = arm64-v8a`, `android.skip_update = True`
- **Fonts:** LINE Seed JP TTF fonts live in `sudoku_app/fonts/` (Rg is the primary face). They must stay inside `source.dir` (`sudoku_app/`) — Buildozer only walks `source.dir` when packaging, so a repo-root `fonts/` would never make it into the APK (all Japanese text would render as tofu).

## 3. Directory Layout (proposed)

```text
sudoku_app/
├── main.py                 # entry point & App definition
├── ui/
│   ├── game_screen.py      # play screen & input handling
│   ├── widgets.py          # 9x9 board, pencil-mark (memo) display, number pad
│   └── sudoku.kv           # layout (KV) definition
├── core/
│   ├── generator.py        # board generation, unique-solution check, difficulty rating
│   ├── solver.py           # backtracking / logic solver (validation & hints)
│   └── game_state.py       # state management, undo/redo, timer, save/restore
├── storage/
│   └── save_manager.py     # JSON persistence under App.user_data_dir
└── fonts/                  # LINE Seed JP TTF (must be inside source.dir to be packaged)
```

Note: the current repo root has a placeholder `main.py` (a "こんにちは Android!" label test). The Sudoku app either replaces it or moves it behind a flag; the layout above is the target.

## 4. Module Responsibilities

### `main.py`
- Defines the Kivy `App`, loads `ui/sudoku.kv`.
- Keeps the existing `APP_WINDOW_SIZE` env hook so local preview scripts (`scripts/ui_preview.sh`, presets `cover` 300x1332 / `fold` 448x1158 / `dex` 950x732) still work.

### `ui/game_screen.py`
- Main play screen: difficulty selection, new game, cell selection, digit entry via number pad (and/or direct tap), conflict feedback, win detection.
- Bridges UI events to `core/game_state.py`.

### `ui/widgets.py`
- 9x9 grid widget that scales to fit the viewport while staying square.
- Pencil-mark (candidate memo) rendering per cell.
- Number pad (1–9, erase, optional hint/undo buttons).

### `ui/sudoku.kv`
- All layout/styling declared in KV; keep Python logic out of the layout.

### `core/generator.py`
- Generate a full valid solution, then punch out cells.
- Guarantee a **unique solution** (verify with `solver.py`).
- Classify difficulty by hole count/solver depth (level names TBD).

### `core/solver.py`
- Backtracking solver (plus logical techniques if needed) used for:
  - uniqueness checking during generation,
  - validation / optional hints.

### `core/game_state.py`
- Canonical game state: givens, current entries, pencil marks, timer, move history.
- Undo/redo stack; win/lose (conflict) detection.
- Hooks for `storage/save_manager.py`.

### `storage/save_manager.py`
- JSON snapshots written to `App.user_data_dir` (device-local, no external storage).
- Save current game; restore on app start. Number of save slots is TBD.

## 5. Functional Requirements

1. Generate a puzzle with a guaranteed unique solution; selectable difficulty.
2. Enter digits into cells; reject immediate row/column/box conflicts.
3. Pencil marks (per-digit candidate notes) per cell.
4. Undo/redo of moves.
5. Game timer.
6. Auto-save/restore of the in-progress game (JSON, local).
7. No network calls anywhere (offline-only).
8. **Tentative digits (数値仮決め):** a toggle mode in which entered digits are
   stored on a separate "tentative" layer and rendered **light grey**. They do
   not participate in conflict detection or the win check. A **一括確定** button
   promotes every tentative digit to a confirmed (blue) entry in one action
   (each promotion is undoable); a **一括削除** button removes every tentative
   digit in one action. Tentative digits are persisted in the auto-save.

## 6. UI/UX Requirements

- Portrait only (`orientation = portrait` already in spec).
- Board stays square and responsive across screen sizes (cover / fold / tablet ratios); use Kivy sizing relative to the root, not fixed pixels.
- Japanese UI text rendered with bundled LINE Seed JP fonts.
- Clear visual distinction between givens (black), confirmed user entries
  (blue), tentative 仮決め digits (light grey), pencil marks, and conflicts.
- The 仮決め toolbar (仮決め toggle / 一括確定 / 一括削除) sits between the board
  and the number pad, **enclosed in an amber-bordered panel** so it reads as a
  distinct group. The toolbar is widget-only (border = a back Button + an inset
  dark fill Button + the button row, geometry set by `_layout_tent_panel`) — no
  Canvas, per the rendering rules. The 仮決め toggle turns amber while
  仮決めモード is active.

## 7. Build & CI Notes (lessons already learned)

- CI: `.github/workflows/android-build.yml` with 3 cache layers (apt, pypi, full `.buildozer/`). Android cache key is `hashFiles('buildozer.spec')` only — **any change to `requirements` or toolchain versions in the spec busts the ~13-min cached build**; keep them stable.
- Never change build-tools/platform versions without updating `buildozer.spec` (`android.skip_update = True` means spec and CI must match exactly).
- Do not add custom cache-validation logic; three `actions/cache` steps are sufficient (see CLAUDE.md "Known Mistakes").
- Local UI check without APK build: `./scripts/ui_preview.sh` (proot-distro + Mesa/SDL2), presets via `APP_WINDOW_SIZE`.

## 8. Work Breakdown (milestones)

- **M1 — Core engine:** `core/solver.py` + `core/generator.py` with uniqueness check and difficulty tiers; unit-testable pure Python (no Kivy).
- **M2 — Playable UI:** board grid, number pad, cell selection, conflict/won detection, timer in `ui/` + `core/game_state.py`.
- **M3 — Features:** pencil marks, undo/redo, JSON save/restore via `storage/save_manager.py`.
- **M4 — Packaging:** restructure `main.py`, update `buildozer.spec` title/package (keep requirements/toolchain unchanged), verify CI build and local preview.
- **M5 — Polish:** responsive grid sizing tests on `cover`/`fold`/`dex` presets, font styling, difficulty naming.

## 9. Open Questions (to confirm before coding)

- Difficulty level names/count (e.g. Easy / Normal / Hard / Expert)?
- Hints allowed? How many per game?
- AAB target or debug APK only for now?
- Save format & number of slots (auto-save only, or named games)?
- App title/package name for the final `buildozer.spec` (`myapp` / `org.test` is still a placeholder).

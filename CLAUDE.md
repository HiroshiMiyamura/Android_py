# Android_py Test Project

Kivy-based Android app (Python) built with Buildozer + python-for-android.

## Project Structure

```
.
├── main.py                 # Application entry point (Kivy App)
├── buildozer.spec          # Buildozer build configuration (requirements, target API, NDK, etc.)
├── .gitignore              # Git ignore rules (.venv/, .buildozer/, bin/, __pycache__, *.pyc, .local/)
├── fonts/
│   ├── LINESeedJP_TTF_Bd.ttf       # LINE Seed JP Bold font
│   ├── LINESeedJP_TTF_Eb.ttf       # LINE Seed JP ExtraBold font
│   ├── LINESeedJP_TTF_Rg.ttf       # LINE Seed JP Regular font (primary)
│   └── LINESeedJP_TTF_Th.ttf       # LINE Seed JP Thin font
├── bin/                    # Build output directory (.apk files)
├── scripts/                # Utility scripts
├── .github/
│   └── workflows/
│       └── android-build.yml  # GitHub Actions workflow (Android APK build)
└── CLAUDE.md               # This file
```

## Application

- **Entry point**: `main.py`
- **Framework**: Kivy
- **Functionality**: Simple Kivy app displaying Japanese text ("こんにちは Android！") with LINE Seed JP font
- **Package name**: `myapp` (org.test.myapp)
- **Version**: 0.1

## Version Constraints

### Python
- **Host Python (CI)**: `3.11` (exact: `3.11.6`)
- **Target Python (Android)**: `3.11.6` (via buildozer requirements)
- **pip**: `==24.0` (pinned globally via PIP_CONSTRAINT)
- **setuptools**: `<70` (pinned globally via PIP_CONSTRAINT)

### Kivy Ecosystem
- **Kivy**: `>=2023.7.16, <2024.1.1` (python-for-android requirement)
- **python-for-android (p4a)**: `>=2023.7.16, <2024.1.1` (installed from GitHub master)
- **buildozer**: latest from GitHub (`git+https://github.com/kivy/buildozer.git`)
- **Cython**: `==0.29.36`

### Android Toolchain
- **JDK**: `17` (`openjdk-17-jdk`)
- **Android API level**: `34` (target), `24` (minimum)
- **Android NDK**: `25b`
- **Android NDK API**: `24`
- **Android Build Tools**: `34.0.0`
- **Android SDK command-line-tools**: `11076708_latest`

### System Dependencies (apt)
- `git`, `zip`, `unzip`, `python3-pip`
- `autoconf`, `automake`, `libtool`, `pkg-config`, `cmake`
- `libffi-dev`, `libssl-dev`
- `libsdl2-dev`, `libsdl2-image-dev`, `libsdl2-mixer-dev`, `libsdl2-ttf-dev`
- `libgl1-mesa-dev`

### CI/CD
- **Runner**: `ubuntu-22.04`
- **Python (CI)**: `3.11` (via `actions/setup-python@v5`)
- **GitHub Actions**: `checkout@v4`, `cache@v4`, `setup-python@v5`, `upload-artifact@v4`
- **Build timeout**: 120 minutes

## CI/CD Workflow (`.github/workflows/android-build.yml`)

### Steps (order matters for caching)

1. **Checkout code**
2. **Set up Python 3.11**
3. **Cache system dependencies (apt)** — caches `.so` files (restore-keys for partial match)
4. **Install system dependencies** — downloads apt packages
5. **Cache Python buildozer / p4a packages** — caches pip dist-packages (restore-keys for partial match)
6. **Install build dependencies (pip)** — p4a, buildozer, Cython
7. **Cache Android SDK / NDK / build artifacts** — **key = `hashFiles('buildozer.spec')` only** (workflow file excluded to persist across commits)
8. **Setup Android SDK Build-Tools** — downloads cmdline-tools (skipped if already in cache)
9. **Pin pip version globally** — via PIP_CONSTRAINT
10. **Build APK** — `buildozer android debug` (120 min timeout)
11. **Upload APK artifact**

### Caching Strategy (3 layers)

| Cache Key | Path | Purpose |
|-----------|------|---------|
| `apt-<workflow>` | `/tmp/apt-cache` | Saved .so library files |
| `pypi-<workflow>` | `/usr/local/lib/python3.11/dist-packages`, `~/.local` | pip-installed packages |
| `android-<spec>` | **Full `.buildozer/`** | **SDK + NDK + cross-compiled Python, Kivy, SDL2** |

**Key design decisions**:
- Android cache key uses `hashFiles('buildozer.spec')` **only** (not the workflow file). This allows the cache to persist across commits that only change the workflow file.
- The `.buildozer` directory is cached entirely (not just SDK/NDK paths), so cross-compiled Python for all ABIs, Kivy, and SDL2 are all preserved.

### Build Times

| Build | Buildozer Time | Notes |
|-------|---------------|-------|
| 1st (full) | ~13 min | First full compilation (no cache) |
| Subsequent | ~12–13 min | Cache hit (setup ~45s, buildozer ~12min) |
| Original (no cache) | ~20 min | No optimization |

## Known Mistakes ( Lessons Learned)

These mistakes were made during optimization attempts and were reverted. Documented here so future changes avoid them.

### 1. Changed build-tools version (fatal)
- **Mistake**: Changed `build-tools;34.0.0` to `38.0.0rc2` and `platforms;android-34` to `android-35`
- **Cause**: Misinterpreted buildozer logs without checking `buildozer.spec`
- **Lesson**: `buildozer.spec` has `android.skip_update = True`, so the workflow MUST match spec exactly. Never change build-tools or platform versions without updating spec too.

### 2. hashFiles argument not quoted (workflow parse error)
- **Mistake**: `hashFiles(.github/build.env.lock)` → YAML parse error, no jobs ran
- **Fix**: `hashFiles('.github/build.env.lock')` (must be a string)
- **Lesson**: `hashFiles()` always requires quoted string arguments.

### 3. Duplicate step IDs (workflow parse error)
- **Mistake**: Two steps declared `id: compat-check` in the same scope
- **Fix**: Removed duplicate
- **Lesson**: Every step `id` must be unique within a job.

### 4. SDK setup ran BEFORE compatibility check (runtime error)
- **Mistake**: Compatibility check deleted `PLATFORM_DIR` (including build-tools), but SDK setup already ran, so buildozer couldn't find build-tools
- **Fix**: Always run SDK setup (it skips if already present)
- **Lesson**: Steps that modify paths must run after any steps that depend on those paths.

### 5. Lock hash not saved on cache hit (silent failure)
- **Mistake**: `if: steps.compat-check.outputs.skip == 'false'` → lock hash only saved on cache miss
- **Fix**: Always save lock hash
- **Lesson**: All state-dependent artifacts should be updated on every run.

### 6. Cache key included workflow file (cache always invalidated)
- **Mistake**: `hashFiles('buildozer.spec', 'android-build.yml')` → every commit changed the workflow file hash, invalidating the cache
- **Fix**: `hashFiles('buildozer.spec')` only
- **Lesson**: Cache keys should only include things that actually represent the build environment, not files that change frequently (like workflow files).

### 7. Over-engineered cache strategy (unreliable)
- **Mistake**: Added lock file generation, compatibility checks, pre-build validation, step reordering
- **Result**: Constant breakages, hard to maintain
- **Lesson**: **Simple is better**. Three `actions/cache` steps with correct paths and keys are sufficient. Do NOT add custom validation logic.

### 8. Restored from 0df2bb3 wiped font changes (data loss)
- **Mistake**: `git checkout 0df2bb3 -- .` restored ALL files to old state, losing `main.py` font changes and `buildozer.spec` `.ttf` extension
- **Fix**: `git checkout 0df2bb3 -- <specific-files>` or restore specific files
- **Lesson**: Never checkout a single commit to restore the entire working tree. Always use file-specific paths.

### 9. "Canvas is banned" was a misdiagnosis (verified 2026-12-30)
- **Mistake**: Blank/white board was attributed to "Canvas (Line/Rectangle) does not render on Mesa/Turnip", leading to a blanket widget-only rendering rule.
- **Reality (measured offscreen via `glReadPixels` on the real Fold 7 stack — `zink Vulkan 1.4 / Adreno 830 / MESA_TURNIP`)**:
  - Canvas **Rectangle** renders perfectly (pure color).
  - Canvas **Line** renders; `width=1` is anti-aliased across 2 rows at ~50% intensity (peak 128, looks faint), `width>=2` is crisp (255).
  - There is **no canvas `Text` instruction in Kivy at all** — digits/marks must use `Label` (texture-based). This is an API fact, not a platform bug.
  - The real causes of the blank board were: Canvas coords not widget-relative (drew off-screen), and a **data-flow bug** (screen updated its own props but never pushed fresh state to the board; in-place mutation + same-object re-assign does NOT dispatch a Kivy `ListProperty`).
- **Key gotcha**: Kivy canvas instructions use **absolute window coordinates** and do **NOT** auto-follow the widget's `pos`/`size`. Any Canvas drawing must recompute its geometry on every resize (a `Button`, by contrast, draws its own background automatically).
- **Decision**: Keep the current widget-only board/panel (declarative nested-GridLayout spacing + auto-resizing Buttons is *more* maintainable than manual absolute-coordinate Canvas geometry). Canvas remains *available* for shapes widgets can't express — but do not cite "Canvas doesn't render" as a reason; it does.

## Requirements (buildozer.spec)

```
requirements = python3==3.11.6,hostpython3==3.11.6,kivy
```

- `python3==3.11.6` — Python runtime for Android (cross-compiled for arm64-v8a + armeabi-v7a)
- `hostpython3==3.11.6` — Host Python used during the build process
- `kivy` — Kivy framework (latest compatible version)

### Android Configuration

- **Architectures**: `arm64-v8a`, `armeabi-v7a`
- **Orientation**: portrait
- **Fullscreen**: no
- **Allow backup**: yes

## Build Artifacts

- Output: `bin/*.apk`
- Build directory: `.buildozer/` (gitignored)
- SDK path: `/home/runner/.buildozer/android/platform/android-sdk` (hardcoded in spec)
- NDK path: `/home/runner/.buildozer/android/platform/android-ndk` (hardcoded in spec)

## ローカル UI 確認

- **対象環境**: Galaxy Z Fold 7 / proot-distro (Linux ユーザーランド / Mesa / Turnip)
- **目的**: APK ビルド（Buildozer / NDK / SDK / JDK）を行わずに Kivy の UI 確認を最速で行う
- **使用ファイル**:
  - `scripts/ui_preview.sh` — 画面プリセット切替・フォールバック付き起動スクリプト
  - `docs/local_ui_setup.md` — セットアップ手順・切り分けコマンド
- **セットアップコマンド**（proot-distro 内）:
  ```bash
  sudo apt-get install -y libsdl2-dev libsdl2-image-dev libsdl2-mixer-dev libsdl2-ttf-dev libgl1-mesa-dev
  python3 -m venv .venv && . .venv/bin/activate
  pip install "pip==24.0" "setuptools<70" && pip install "kivy>=2023.7.16,<2024.1.1"
  ```
- **起動コマンド**: `./scripts/ui_preview.sh` （引数: `cover` / `fold` / `dex` / `custom` / `--mesa-sw`）
- **画面プリセット**: `cover` (300×1332) / `fold` (448×1158) / `dex` (950×732) / `custom`
- **画面制御**: `APP_WINDOW_SIZE` 環境変数で解像度を指定（例: `APP_WINDOW_SIZE=448x1158`）

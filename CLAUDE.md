# Android_py Test Project

Kivy-based Android app (Python) built with Buildozer + python-for-android.

## Project Structure

```
.
├── main.py                 # Application entry point (Kivy App)
├── buildozer.spec          # Buildozer build configuration (requirements, target API, NDK, etc.)
├── .gitignore              # Git ignore rules (.venv/, .buildozer/, bin/, __pycache__, *.pyc, .local/)
├── fonts/
│   └── LINESeedJP_TTF_Rg.ttf  # LINE Seed JP Regular font (Japanese text support)
├── bin/                    # Build output directory (.apk files)
├── scripts/                # Utility scripts
├── .github/
│   ├── workflows/
│   │   └── android-build.yml  # GitHub Actions workflow (Android APK build)
│   └── build.env.lock      # Build environment lock file (generated during CI)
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
3. **Cache system dependencies (apt)** — caches `.so` files
4. **Install system dependencies** — downloads apt packages
5. **Install build dependencies (pip)** — p4a, buildozer, Cython
6. **Generate build environment lock file** — saves resolved p4a/buildozer/NDK/API versions
7. **Cache Android SDK / NDK / build artifacts** — **key includes lock file hash** (hidden cache failure prevention)
8. **Setup Android SDK Build-Tools** — downloads cmdline-tools (skipped if already cached)
9. **Pre-build compatibility check** — verifies lock hash matches; invalidates stale cache
10. **Save current lock hash to build artifacts** — persists for next build comparison
11. **Pin pip version globally** — via PIP_CONSTRAINT
12. **Build APK** — `buildozer android debug` (120 min timeout)
13. **Upload APK artifact**

### Caching Strategy (3 layers)

| Cache Key | Path | Purpose |
|-----------|------|---------|
| `apt-<workflow>` | `/tmp/apt-cache` | Saved .so library files |
| `pypi-<workflow>` | `/usr/local/lib/python3.11/dist-packages`, `~/.local` | pip-installed packages |
| `android-<spec+lock>` | SDK + NDK + `.buildozer/android/platform` | **Android SDK, NDK, cross-compiled Python, Kivy, SDL2** |

**Hidden cache failure prevention**: The Android cache key embeds `hashFiles(.github/build.env.lock)`, which contains the resolved p4a version, buildozer version, NDK version, API level, and architectures. If p4a is updated on GitHub, the lock file changes → the cache key changes → the old incompatible cache is not restored.

### Build Times

| Run | Buildozer Time | Notes |
|-----|---------------|-------|
| 1st (cancelled) | ~13 min | First full compilation |
| 3rd (cancelled) | ~13.7 min | First successful full compilation |
| 4th | ~22 min | Cache restored but p4a update caused rebuild (hidden failure demonstrated) |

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

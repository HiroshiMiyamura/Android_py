# ローカル UI 確認（proot-distro / Mesa / Turnip）

Galaxy Z Fold 7 上の `proot-distro`（Linux ユーザーランド）環境から、
**APK ビルドを行わずに Kivy の UI 確認だけ**を最速で回す手順です。

## 1. 最小 apt パッケージ導入

```bash
# proot-distro 内（例: Ubuntu Noble）
sudo apt-get update -qq
sudo apt-get install -y --no-install-recommends \
  libsdl2-dev libsdl2-image-dev libsdl2-mixer-dev libsdl2-ttf-dev \
  libgl1-mesa-dev
```

不要なパッケージ（buildozer / p4a / Cython / JDK / SDK / NDK）は含めません。

## 2. Python 仮想環境構築（2ステップ）

```bash
# リポジトリルートで
python3 -m venv .venv
. .venv/bin/activate

# ステップ 1: pip / setuptools の更新を先に実行
pip install "pip==24.0" "setuptools<70"

# ステップ 2: Kivy をインストール（CI と同じバージョンスコープ）
pip install "kivy>=2023.7.16,<2024.1.1"

# フォント読み込みに必要な libfreetype は libsdl2-ttf-dev でインストール済み
```

### Turnip / Mesa 環境での注意点
- Turnip は OpenGL ES 3.x をサポートするため、Kivy の `gl` バックエンドで描画できます。
- wheel ビルドが走る場合は `pip install --no-cache-dir` を追加してください。
- Mesa のソフトウェアレンダリングフォールバックが必要な場合は `--mesa-sw` フラグを使用します。

## 3. 起動スクリプト

```bash
# 画面プリセット指定（デフォルト: fold）
./scripts/ui_preview.sh

# カスタム解像度・DPI で実行
APP_WINDOW_SIZE=448x1158 ./scripts/ui_preview.sh custom

# ソフトウェアレンダリングフォールバック
./scripts/ui_preview.sh --mesa-sw
```

### 画面プリセット一覧

| プリセット | 解像度 | 縦幅 | 説明 |
|------------|--------|------|------|
| `cover` | 300×1332 | 1332px | 外側画面（折りたたみ時） |
| `fold`  | 448×1158 | 1158px | 内側画面（開いた状態） |
| `dex`   | 950×732 | 732px | 第二画面（展開時） |
| `custom`| 自由      | 自由   | `APP_WINDOW_SIZE` で指定 |

## 4. 動作確認と切り分け

### 最小テスト（font 読み込みのみ）
```bash
python3 -c "from kivy.core.text import LabelBase; from kivy.core.image import Image; print('OK: font + image loaded')"
```

### Turnip 描画の確認
```bash
glxinfo | grep "OpenGL renderer"
# Turnip が見えていれば GPU 描画成功
# 「llvmpipe」や「swiftshader」が見えるとソフトウェア描画にフォールバック
```

### Mesa ログの確認
```bash
MESA_LOADER_DRIVER_OVERRIDE=zink MESALOG_LEVEL=3 python3 main.py 2>&1 | grep -i turnip
```

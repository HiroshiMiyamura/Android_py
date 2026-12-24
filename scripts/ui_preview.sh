#!/bin/sh
# ui_preview.sh — Kivy UI 確認用ローカル起動スクリプト（proot-distro / Mesa / Turnip 環境向け）
# 使用法:  ./scripts/ui_preview.sh [cover|fold|dex|custom] [--mesa-sw] [--help]
# デフォルト画面プリセット: fold（Galaxy Z Fold 7 折りたたみ状態）

set -eu

# ── リポジトリルートの解決 ──
REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"
VENV_ACTIVATE="${REPO_DIR}/.venv/bin/activate"
MAIN_PY="${REPO_DIR}/main.py"

if [ ! -f "$VENV_ACTIVATE" ]; then
  echo "ERROR: .venv/bin/activate が見つかりません。" >&2
  echo "  cd \"${REPO_DIR}\" && python3 -m venv .venv && source .venv/bin/activate && pip install 'kivy>=2023.7.16,<2024.1.1'" >&2
  exit 1
fi

# ── 引数解析 ──
PRESET="fold"       # デフォルト画面プリセット
MESASOFT="0"        # ソフトウェアフォールバックフラグ
HELP="0"

for arg in "$@"; do
  case "$arg" in
    cover|fold|dex|custom)
      PRESET="$arg"
      ;;
    --mesa-sw)
      MESASOFT="1"
      ;;
    --help|-h)
      HELP="1"
      ;;
  esac
done

if [ "$HELP" = "1" ]; then
  cat <<EOF
使用法:  ./scripts/ui_preview.sh [cover|fold|dex|custom] [--mesa-sw] [--help]

画面プリセット:
  cover  Galaxy Z Fold 7 外側画面  (300×1332, デフォルト)
  fold   Galaxy Z Fold 7 内側     (448×1158)
  dex    Galaxy Z Fold 7 第二画面   (950×732)
  custom 手動指定 (APP_WINDOW_SIZE を設定)

フラグ:
  --mesa-sw  ソフトウェアレンダリングフォールバック有効化
  --help     このヘルプを表示

環境変数（既定値 / 優先度: 環境変数 > スクリプト既定 > スクリプト引数）:
  APP_WINDOW_SIZE    ウインドウサイズ  (ex: 448x1158)
  KIVY_DPI           画面DPI          (ex: 420)
  KIVY_METRICS_DENSITY 密度           (ex: 3.5)
  KIVY_GL_BACKEND    GLバックエンド   (ex: gl)
EOF
  exit 0
fi

# ── 画面プリセット適用（縦幅 900px 前後に収める） ──
case "$PRESET" in
  cover) WIDTH=300; HEIGHT=1332 ;;
  fold)  WIDTH=448; HEIGHT=1158 ;;
  dex)   WIDTH=950; HEIGHT=732 ;;
  custom) WIDTH="${APP_WINDOW_SIZE%%x*}"; HEIGHT="${APP_WINDOW_SIZE##*x}";;
esac

# APP_WINDOW_SIZE で指定があればそちらを優先
if [ -n "${APP_WINDOW_SIZE:-}" ]; then
  WIDTH="${APP_WINDOW_SIZE%%x*}"
  HEIGHT="${APP_WINDOW_SIZE##*x}"
  RES="${APP_WINDOW_SIZE}"
else
  RES="${WIDTH}x${HEIGHT}"
fi

# ── 環境変数設定（既存 > スクリプト > 既定） ──
export KIVY_WINDOW="${KIVY_WINDOW:-$RES}"
export KIVY_DPI="${KIVY_DPI:-420}"
export KIVY_METRICS_DENSITY="${KIVY_METRICS_DENSITY:-3.5}"

# Mesa / Turnip 環境向け
if [ "$MESASOFT" = "1" ]; then
  export KIVY_GL_BACKEND="${KIVY_GL_BACKEND:-egl_rpi}"  # ソフトウェアフォールバック用
  export GL_DRIVERS="swrast"
  export MESA_GL_VERSION="GL 3.0"
  echo "[ui_preview] mesa-sw フォールバック有効: GL_DRIVERS=$GL_DRIVERS"
else
  export KIVY_GL_BACKEND="${KIVY_GL_BACKEND:-gl}"
  echo "[ui_preview] Mesa / Turnip 描画 (GL_BACKEND=$KIVY_GL_BACKEND)"
fi

# ── 仮想環境の有効化と実行 ──
. "$VENV_ACTIVATE"
exec python3 "$MAIN_PY" "$@"

#!/bin/sh
# ui_preview.sh — Kivy UI 確認用ローカル起動スクリプト（proot-distro / Mesa / Turnip 環境向け）
# 使用法:  ./scripts/ui_preview.sh [app|sudoku] [cover|fold|dex|custom] [--mesa-sw] [--help]
# デフォルト: sudoku モード（fold / fold）

set -e

# ── リポジトリルートの解決 ──
REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"
VENV_ACTIVATE="${REPO_DIR}/.venv/bin/activate"

# ── 起動モード (app = 既存テスト, sudoku = ナンプレ) ──
APP_MODE="sudoku"        # デフォルトはスウドク
PRESET="fold"            # デフォルト画面プリセット
MESASOFT="0"             # ソフトウェアフォールバックフラグ
HELP="0"
APP_ARG=""               # main.py へのパス
SUDOKU_ARG=""            # sudoku_app 内の main.py パス

for arg in "$@"; do
  case "$arg" in
    app)
      APP_MODE="app"
      ;;
    sudoku)
      APP_MODE="sudoku"
      ;;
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
使用法:  ./scripts/ui_preview.sh [app|sudoku] [cover|fold|dex|custom] [--mesa-sw] [--help]

モード:
  app     既存テストアプリ (こんにちは Android!)
  sudoku  ナンプレゲーム (デフォルト)

画面プリセット:
  cover  Galaxy Z Fold 7 外側画面  (300×1332)
  fold   Galaxy Z Fold 7 内側     (448×1158, デフォルト)
  dex    Galaxy Z Fold 7 第二画面   (950×732)
  custom 手動指定 (APP_WINDOW_SIZE を設定)

フラグ:
  --mesa-sw  ソフトウェアレンダリングフォールバック有効化
  --help     このヘルプを表示

環境変数:
  APP_WINDOW_SIZE    ウインドウサイズ (ex: 448x1158)
EOF
  exit 0
fi

# ── 仮想環境チェック ──
if [ ! -f "$VENV_ACTIVATE" ]; then
  echo "ERROR: .venv/bin/activate が見つかりません。" >&2
  echo "  cd \"${REPO_DIR}\" && python3 -m venv .venv && source .venv/bin/activate && pip install kivy" >&2
  exit 1
fi

# ── 画面プリセット適用 ──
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
else
  APP_WINDOW_SIZE="${WIDTH}x${HEIGHT}"
fi

# ── Mesa / Turnip 環境向け ──
if [ "$MESASOFT" = "1" ]; then
  export KIVY_GL_BACKEND="${KIVY_GL_BACKEND:-egl_rpi}"
  export GL_DRIVERS="swrast"
  export MESA_GL_VERSION="GL 3.0"
  echo "[ui_preview] mesa-sw フォールバック有効: GL_DRIVERS=$GL_DRIVERS"
else
  unset KIVY_GL_BACKEND
  echo "[ui_preview] Mesa / Turnip 描画 (GL_BACKEND=auto-detect)"
fi

# ── モード別実行 ──
case "$APP_MODE" in
  sudoku)
    MAIN_PY="${REPO_DIR}/sudoku_app/main.py"
    if [ ! -f "$MAIN_PY" ]; then
      echo "ERROR: sudoku_app/main.py が見つかりません。" >&2
      exit 1
    fi
    WORK_DIR="${REPO_DIR}/sudoku_app"
    echo "[ui_preview] モード: スウドク (${WIDTH}x${HEIGHT})"
    ;;
  app)
    MAIN_PY="${REPO_DIR}/main.py"
    if [ ! -f "$MAIN_PY" ]; then
      echo "ERROR: main.py が見つかりません。" >&2
      exit 1
    fi
    WORK_DIR="${REPO_DIR}"
    echo "[ui_preview] モード: テストアプリ (${WIDTH}x${HEIGHT})"
    ;;
  *)
    echo "ERROR: 不明なモード '$APP_MODE'" >&2
    exit 1
    ;;
esac

# ── 環境変数設定 ──
export APP_WINDOW_SIZE

# GL関連は既存のみ尊重（スクリプトから設定しない）
unset KIVY_DPI
unset KIVY_METRICS_DENSITY

# ── 仮想環境の有効化と実行 ──
# sudoku モードは repo ルートから起動 (フォントは sudoku_app/fonts/ に移動済み)
if [ "$APP_MODE" = "sudoku" ]; then
  cd "$REPO_DIR"
  export PYTHONPATH="${REPO_DIR}/sudoku_app:${PYTHONPATH}"
fi

. "$VENV_ACTIVATE"

exec python3 "$MAIN_PY" "$@"

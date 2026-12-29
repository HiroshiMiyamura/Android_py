"""JSON-based save / load for Sudoku games.

Saves to ``App.user_data_dir`` (device-local, no external storage).
Supports multiple slots and auto-save (last active game).
"""

from __future__ import annotations

import json
import os
from typing import Any, Dict, List, Optional

try:
    from ..core.game_state import GameState
except ImportError:
    from core.game_state import GameState

# File name for the auto-save slot.
AUTO_SAVE_FILE = "autosave.json"
# Directory pattern for named slots.
SLOT_PREFIX = "slot_"
SLOT_EXT = ".json"


class SaveManager:
    """Manages JSON persistence of :class:`GameState` objects."""

    def __init__(self, data_dir: str):
        """
        Parameters
        ----------
        data_dir : directory path (typically ``App.user_data_dir``).
        """
        self._data_dir = data_dir
        os.makedirs(data_dir, exist_ok=True)

    # ------------------------------------------------------------------
    # Path helpers
    # ------------------------------------------------------------------

    def _auto_save_path(self) -> str:
        return os.path.join(self._data_dir, AUTO_SAVE_FILE)

    def _slot_path(self, slot: int) -> str:
        return os.path.join(self._data_dir, f"{SLOT_PREFIX}{slot}{SLOT_EXT}")

    # ------------------------------------------------------------------
    # Save / Load
    # ------------------------------------------------------------------

    def save(self, state: GameState, slot: Optional[int] = None) -> bool:
        """Save a game state.  *slot=None* writes the auto-save file."""
        try:
            path = self._auto_save_path() if slot is None else self._slot_path(slot)
            data = state.to_dict()
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            return True
        except Exception:
            return False

    def load(self, slot: Optional[int] = None) -> Optional[GameState]:
        """Load a game state, or *None* if no save exists."""
        try:
            path = self._auto_save_path() if slot is None else self._slot_path(slot)
            if not os.path.exists(path):
                return None
            with open(path, "r", encoding="utf-8") as f:
                data: Dict[str, Any] = json.load(f)
            return GameState.from_dict(data)
        except Exception:
            return None

    def has_save(self, slot: Optional[int] = None) -> bool:
        """Check if a save exists at the given slot."""
        path = self._auto_save_path() if slot is None else self._slot_path(slot)
        return os.path.exists(path)

    def delete_save(self, slot: Optional[int] = None) -> bool:
        """Delete a saved game."""
        try:
            path = self._auto_save_path() if slot is None else self._slot_path(slot)
            if os.path.exists(path):
                os.remove(path)
            return True
        except Exception:
            return False

    def list_slots(self) -> List[int]:
        """Return sorted list of numbered slots that have saves."""
        slots: List[int] = []
        try:
            for fname in os.listdir(self._data_dir):
                if fname.startswith(SLOT_PREFIX) and fname.endswith(SLOT_EXT):
                    try:
                        slot_num = int(fname[len(SLOT_PREFIX):-len(SLOT_EXT)])
                        slots.append(slot_num)
                    except ValueError:
                        pass
        except Exception:
            pass
        return sorted(slots)

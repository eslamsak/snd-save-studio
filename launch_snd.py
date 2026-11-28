"""Entry point for optional PyInstaller Windows binaries."""
from __future__ import annotations

import sys


def main() -> int:
    from multiprocessing import freeze_support
    freeze_support()
    try:
        from save_editor.app import CompleteSaveEditor
        CompleteSaveEditor().mainloop()
    except Exception as exc:
        # Avoid a silent failure in a --windowed executable.
        try:
            import tkinter as tk
            from tkinter import messagebox
            dialog = tk.Tk()
            dialog.withdraw()
            messagebox.showerror(
                'SND Save Studio - startup error',
                f'Unable to start the editor: {type(exc).__name__}: {exc}\n\n'
                'No save file was modified by the launcher.\n'
                'Please report the error text; do not upload private saves.'
            )
            dialog.destroy()
        except Exception:
            sys.stderr.write(f'SND Save Studio startup failed: {exc}\n')
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

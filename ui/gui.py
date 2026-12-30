# ui/gui.py
# Modern GUI for Jarvis (async-safe)

import tkinter as tk
from tkinter import ttk
import threading
import asyncio

from app.core.speech import take_command
from app.core.router import handle_message

# =========================================================
# ASYNC BRIDGE
# =========================================================

def run_async(coro, callback=None):
    """Run async function in a separate event loop.

    The callback is called with the result, but it must be
    invoked on the main thread for Tkinter safety.
    """
    def runner():
        result = asyncio.run(coro)
        if callback:
            callback(result)

    threading.Thread(target=runner, daemon=True).start()

# =========================================================
# GUI APP
# =========================================================

class JarvisGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Jarvis AI Assistant")
        self.root.geometry("900x600")
        self.root.configure(bg="#0f172a")

        style = ttk.Style()
        style.theme_use("clam")

        style.configure(
            "TButton",
            font=("Segoe UI", 11),
            padding=10,
            background="#2563eb",
            foreground="white",
        )

        style.configure(
            "TEntry",
            font=("Segoe UI", 12),
            padding=8,
        )

        # Header
        header = tk.Label(
            root,
            text="JARVIS",
            font=("Segoe UI", 28, "bold"),
            fg="#38bdf8",
            bg="#0f172a",
        )
        header.pack(pady=20)

        # Chat output
        self.output = tk.Text(
            root,
            height=20,
            bg="#020617",
            fg="#e5e7eb",
            insertbackground="white",
            font=("Consolas", 11),
            relief=tk.FLAT,
            wrap=tk.WORD,
        )
        self.output.pack(padx=40, pady=10, fill=tk.BOTH, expand=True)

        # Input area
        input_frame = tk.Frame(root, bg="#0f172a")
        input_frame.pack(pady=15)

        self.entry = ttk.Entry(input_frame, width=50)
        self.entry.pack(side=tk.LEFT, padx=10)
        self.entry.bind("<Return>", self.send_command)

        send_btn = ttk.Button(input_frame, text="Send", command=self.send_command)
        send_btn.pack(side=tk.LEFT)
        voice_btn = ttk.Button(
            input_frame,
            text="\U0001f3a4",
            width=3,
            command=self.voice_command
        )
        voice_btn.pack(side=tk.LEFT, padx=5)

        self.write("Jarvis: Ready for commands.")

    # ---------------------------------------------------------
    # UI HELPERS
    # ---------------------------------------------------------

    def write(self, text: str):
        """Write text to output. Always safe to call from any thread."""
        self.output.insert(tk.END, text + "\n")
        self.output.see(tk.END)

    def _thread_safe_write(self, text: str):
        """Schedule a write on the main Tkinter thread (safe from bg threads)."""
        self.root.after(0, self.write, text)

    # ---------------------------------------------------------
    # RESULT FORMATTING
    # ---------------------------------------------------------

    @staticmethod
    def _format_result(result) -> str:
        """Extract a user-friendly string from handle_message's dict result."""
        if isinstance(result, dict):
            return result.get("response") or result.get("message") or str(result)
        return str(result)

    # ---------------------------------------------------------
    # EVENT HANDLERS
    # ---------------------------------------------------------

    def send_command(self, event=None):
        user_text = self.entry.get().strip()
        if not user_text:
            return

        self.entry.delete(0, tk.END)
        self.write(f"You: {user_text}")

        run_async(
            handle_message(user_text),
            callback=lambda res: self._thread_safe_write(
                f"Jarvis: {self._format_result(res)}"
            ),
        )

    def voice_command(self):
        """Handle voice input via microphone."""

        def run_voice():
            self._thread_safe_write("Jarvis: Listening...")
            text = asyncio.run(take_command())

            if not text:
                self._thread_safe_write("Jarvis: I didn't catch that.")
                return

            self._thread_safe_write(f"You (voice): {text}")

            result = asyncio.run(handle_message(text))
            self._thread_safe_write(f"Jarvis: {self._format_result(result)}")

        threading.Thread(target=run_voice, daemon=True).start()


# =========================================================
# PUBLIC ENTRY
# =========================================================

def start_gui():
    root = tk.Tk()
    app = JarvisGUI(root)
    root.mainloop()

if __name__ == "__main__":
    start_gui()

#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
NLP Cloud – Pro Desktop App (CustomTkinter)
Features:
• Modern UI (dark/light themes) with CustomTkinter
• Tabs: Analyze / Settings / About
• Tasks: Entity Extraction, Sentiment Analysis, Language Detection
• Optional "Searched Entity" for Entity Extraction
• Pretty JSON output with simple syntax highlighting
• Copy to clipboard, Save as JSON/TXT
• Non-blocking API calls with progress indicator
"""

import os
import json
import threading
import re
import tkinter as tk
from tkinter import filedialog, messagebox

import customtkinter as ctk

# --------- CONFIG ---------
# Prefer environment variable, fallback to the user-provided key
DEFAULT_API_KEY = os.getenv("NLP_CLOUD_API_KEY", "ab67bfa784afcada106ad4478234783181dfab95")

# NLP Cloud models for tasks
MODELS = {
    "Entity Extraction": "en_core_web_trf",
    "Sentiment Analysis": "distilbert-base-uncased-emotion",
    "Language Detection": "python-langdetect",
}

# Try to import nlpcloud – show friendly error if missing
try:
    import nlpcloud  # type: ignore
except Exception:
    nlpcloud = None


# --------- JSON HIGHLIGHTING HELPERS ---------
KEY_RE = re.compile(r'"([^"\\]|\\.)*"\s*(?=:)')
STR_RE = re.compile(r'(?<=:\s)"([^"\\]|\\.)*"')
NUM_RE = re.compile(r'(?<=:\s)-?\d+(\.\d+)?([eE][+-]?\d+)?')
BOOL_RE = re.compile(r'(?<=:\s)(true|false)', re.IGNORECASE)
NULL_RE = re.compile(r'(?<=:\s)null', re.IGNORECASE)
PUNCT_RE = re.compile(r'[{}\[\]:,]')

def apply_json_highlight(text_widget: tk.Text):
    # Clear existing tags
    for tag in ("json.key", "json.string", "json.number", "json.bool", "json.null", "json.punct"):
        text_widget.tag_remove(tag, "1.0", "end")

    # Iterate by line to keep indices stable
    end_index = text_widget.index("end-1c")
    if not end_index:
        return
    last_line = int(end_index.split(".")[0])

    for ln in range(1, last_line + 1):
        line = text_widget.get(f"{ln}.0", f"{ln}.end")
        # Punctuation
        for m in PUNCT_RE.finditer(line):
            s = f"{ln}.{m.start()}"; e = f"{ln}.{m.end()}"
            text_widget.tag_add("json.punct", s, e)
        # Keys
        for m in KEY_RE.finditer(line):
            s = f"{ln}.{m.start()}"; e = f"{ln}.{m.end()}"
            text_widget.tag_add("json.key", s, e)
        # Strings
        for m in STR_RE.finditer(line):
            s = f"{ln}.{m.start()}"; e = f"{ln}.{m.end()}"
            text_widget.tag_add("json.string", s, e)
        # Numbers
        for m in NUM_RE.finditer(line):
            s = f"{ln}.{m.start()}"; e = f"{ln}.{m.end()}"
            text_widget.tag_add("json.number", s, e)
        # Booleans
        for m in BOOL_RE.finditer(line):
            s = f"{ln}.{m.start()}"; e = f"{ln}.{m.end()}"
            text_widget.tag_add("json.bool", s, e)
        # Null
        for m in NULL_RE.finditer(line):
            s = f"{ln}.{m.start()}"; e = f"{ln}.{m.end()}"
            text_widget.tag_add("json.null", s, e)


# --------- APP ---------
class App(ctk.CTk):
    def __init__(self):
        super().__init__()

        # Window basics
        self.title("NLP Cloud – Pro GUI")
        self.geometry("980x720")
        self.minsize(860, 640)

        # Appearance
        ctk.set_appearance_mode("dark")       # "light", "dark", or "system"
        ctk.set_default_color_theme("blue")   # "blue", "green", "dark-blue"

        # State
        self.processing = False

        # Layout: Sidebar + Main
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self._build_sidebar()
        self._build_main()

        # If nlpcloud missing, warn once
        if nlpcloud is None:
            messagebox.showwarning(
                "Dependency missing",
                "The 'nlpcloud' package is not installed.\n\n"
                "In your terminal, run:\n\npip install nlpcloud"
            )

    # ---------- Sidebar ----------
    def _build_sidebar(self):
        self.sidebar = ctk.CTkFrame(self, width=260, corner_radius=0)
        self.sidebar.grid(row=0, column=0, sticky="nsw")
        self.sidebar.grid_propagate(False)

        title = ctk.CTkLabel(self.sidebar, text="NLP Cloud Pro", font=ctk.CTkFont(size=22, weight="bold"))
        title.pack(padx=16, pady=(20, 8), anchor="w")

        subtitle = ctk.CTkLabel(
            self.sidebar,
            text="Entity Extraction\nSentiment Analysis\nLanguage Detection",
            justify="left",
            font=ctk.CTkFont(size=13),
        )
        subtitle.pack(padx=16, pady=(0, 16), anchor="w")

        # Appearance controls
        ctk.CTkLabel(self.sidebar, text="Theme", anchor="w").pack(padx=16, pady=(8, 4), fill="x")
        self.appearance_opt = ctk.CTkOptionMenu(
            self.sidebar,
            values=["dark", "light", "system"],
            command=self._on_appearance_change
        )
        self.appearance_opt.set("dark")
        self.appearance_opt.pack(padx=16, fill="x")

        ctk.CTkLabel(self.sidebar, text="Color theme", anchor="w").pack(padx=16, pady=(12, 4), fill="x")
        self.color_theme_opt = ctk.CTkOptionMenu(
            self.sidebar,
            values=["blue", "green", "dark-blue"],
            command=self._on_color_theme_change
        )
        self.color_theme_opt.set("blue")
        self.color_theme_opt.pack(padx=16, fill="x")

        # Footer
        self.status_var = tk.StringVar(value="Ready")
        self.status_lbl = ctk.CTkLabel(self.sidebar, textvariable=self.status_var, anchor="w", wraplength=220)
        self.status_lbl.pack(side="bottom", padx=16, pady=16, fill="x")

    # ---------- Main ----------
    def _build_main(self):
        self.main = ctk.CTkFrame(self, corner_radius=0)
        self.main.grid(row=0, column=1, sticky="nsew")
        self.main.grid_columnconfigure(0, weight=1)
        self.main.grid_rowconfigure(0, weight=1)

        # Tabs
        self.tabs = ctk.CTkTabview(self.main)
        self.tabs.grid(row=0, column=0, sticky="nsew", padx=16, pady=16)

        self.tab_analyze = self.tabs.add("Analyze")
        self.tab_settings = self.tabs.add("Settings")
        self.tab_about = self.tabs.add("About")

        self._build_analyze_tab()
        self._build_settings_tab()
        self._build_about_tab()

    # ---------- Analyze Tab ----------
    def _build_analyze_tab(self):
        # Layout
        self.tab_analyze.grid_columnconfigure(0, weight=1)
        self.tab_analyze.grid_rowconfigure(3, weight=1)  # output text expands

        # Row 0: Task + Entity
        row0 = ctk.CTkFrame(self.tab_analyze)
        row0.grid(row=0, column=0, sticky="ew", padx=8, pady=(8, 4))
        row0.grid_columnconfigure((0, 1, 2, 3), weight=1)

        ctk.CTkLabel(row0, text="Task").grid(row=0, column=0, sticky="w", padx=(0, 8))
        self.task_var = tk.StringVar(value="Entity Extraction")
        self.task_combo = ctk.CTkOptionMenu(row0, values=list(MODELS.keys()), command=self._on_task_change)
        self.task_combo.set(self.task_var.get())
        self.task_combo.grid(row=0, column=1, sticky="ew")

        self.entity_label = ctk.CTkLabel(row0, text="Searched Entity (optional)")
        self.entity_label.grid(row=0, column=2, sticky="w", padx=(16, 8))
        self.entity_entry = ctk.CTkEntry(row0, placeholder_text="e.g., programming languages, company, location…")
        self.entity_entry.grid(row=0, column=3, sticky="ew")

        # Row 1: API Key
        row1 = ctk.CTkFrame(self.tab_analyze)
        row1.grid(row=1, column=0, sticky="ew", padx=8, pady=4)
        row1.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(row1, text="API Key").grid(row=0, column=0, sticky="w", padx=(0, 8))
        self.api_entry = ctk.CTkEntry(row1, show="•")
        self.api_entry.insert(0, DEFAULT_API_KEY)
        self.api_entry.grid(row=0, column=1, sticky="ew")
        self.api_show_var = tk.BooleanVar(value=False)
        self.api_show_chk = ctk.CTkCheckBox(row1, text="Show", command=self._toggle_api_visibility, variable=self.api_show_var)
        self.api_show_chk.grid(row=0, column=2, sticky="e", padx=8)

        # Row 2: Input
        row2 = ctk.CTkFrame(self.tab_analyze)
        row2.grid(row=2, column=0, sticky="nsew", padx=8, pady=4)
        row2.grid_columnconfigure(0, weight=1)
        row2.grid_rowconfigure(0, weight=1)

        ctk.CTkLabel(row2, text="Input Text").grid(row=0, column=0, sticky="w")
        self.input_text = ctk.CTkTextbox(row2, height=160)
        self.input_text.grid(row=1, column=0, sticky="nsew", pady=(6, 0))

        # Row 3: Actions + Progress + Output
        row3 = ctk.CTkFrame(self.tab_analyze)
        row3.grid(row=3, column=0, sticky="nsew", padx=8, pady=(8, 8))
        row3.grid_columnconfigure(0, weight=1)
        row3.grid_rowconfigure(2, weight=1)

        # Buttons row
        buttons = ctk.CTkFrame(row3)
        buttons.grid(row=0, column=0, sticky="ew")
        self.run_btn = ctk.CTkButton(buttons, text="Run Analysis", command=self.on_run_clicked, height=40)
        self.run_btn.pack(side="left", padx=(0, 8))
        self.copy_btn = ctk.CTkButton(buttons, text="Copy Output", command=self.copy_output, height=40)
        self.copy_btn.pack(side="left", padx=8)
        self.save_btn = ctk.CTkButton(buttons, text="Save Result…", command=self.save_result, height=40)
        self.save_btn.pack(side="left", padx=8)

        # Progress
        self.progress = ctk.CTkProgressBar(row3)
        self.progress.set(0)
        self.progress.grid(row=1, column=0, sticky="ew", pady=(10, 6))

        # Output
        ctk.CTkLabel(row3, text="API Response").grid(row=2, column=0, sticky="w")
        self.output_text = ctk.CTkTextbox(row3)
        self.output_text.grid(row=3, column=0, sticky="nsew", pady=(6, 0))

        # Configure JSON color tags (work the same as tkinter.Text)
        self.output_text.tag_config("json.key", foreground="#93c5fd")     # blue-ish
        self.output_text.tag_config("json.string", foreground="#86efac")  # green-ish
        self.output_text.tag_config("json.number", foreground="#fca5a5")  # red-ish
        self.output_text.tag_config("json.bool", foreground="#fcd34d")    # yellow-ish
        self.output_text.tag_config("json.null", foreground="#f9a8d4")    # pink-ish
        self.output_text.tag_config("json.punct", foreground="#cbd5e1")   # slate-ish

    # ---------- Settings Tab ----------
    def _build_settings_tab(self):
        self.tab_settings.grid_columnconfigure(0, weight=1)

        info = (
            "• Models\n"
            "  - Entity Extraction: en_core_web_trf\n"
            "  - Sentiment Analysis: distilbert-base-uncased-emotion\n"
            "  - Language Detection: python-langdetect\n\n"
            "• Tip: Prefer using the NLP_CLOUD_API_KEY environment variable\n"
            "  rather than hardcoding your key.\n\n"
            "• Internet is required for API calls."
        )
        ctk.CTkLabel(self.tab_settings, text="Settings & Tips", font=ctk.CTkFont(size=18, weight="bold")).pack(pady=(16, 8))
        ctk.CTkLabel(self.tab_settings, text=info, justify="left").pack(padx=16, pady=8, anchor="w")

    # ---------- About Tab ----------
    def _build_about_tab(self):
        self.tab_about.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(self.tab_about, text="About", font=ctk.CTkFont(size=18, weight="bold")).pack(pady=(16, 8))
        ctk.CTkLabel(
            self.tab_about,
            text=(
                "NLP Cloud – Pro GUI\n"
                "A polished desktop app for quick NLP Cloud tasks.\n\n"
                "• Modern CustomTkinter design\n"
                "• Pretty JSON output\n"
                "• Non-blocking API calls\n\n"
                "Built for your First_project."
            ),
            justify="left"
        ).pack(padx=16, pady=8, anchor="w")

    # ---------- Handlers ----------
    def _on_appearance_change(self, mode: str):
        ctk.set_appearance_mode(mode)

    def _on_color_theme_change(self, theme: str):
        ctk.set_default_color_theme(theme)

    def _on_task_change(self, chosen: str):
        # Show/hide searched-entity input for entity extraction
        if chosen == "Entity Extraction":
            self.entity_label.grid()
            self.entity_entry.grid()
        else:
            self.entity_label.grid_remove()
            self.entity_entry.grid_remove()

    def _toggle_api_visibility(self):
        self.api_entry.configure(show="" if self.api_show_var.get() else "•")

    def set_status(self, text: str):
        self.status_var.set(text)
        self.status_lbl.update_idletasks()

    def start_progress(self):
        if not self.processing:
            self.processing = True
            # Indeterminate simulation
            self.progress.configure(mode="indeterminate")
            self.progress.start()

    def stop_progress(self):
        if self.processing:
            self.progress.stop()
            self.progress.configure(mode="determinate")
            self.progress.set(0)
            self.processing = False

    def on_run_clicked(self):
        if nlpcloud is None:
            messagebox.showerror("Missing dependency", "Please install 'nlpcloud' first:\n\npip install nlpcloud")
            return

        api_key = self.api_entry.get().strip()
        if not api_key:
            messagebox.showwarning("API key required", "Please enter your NLP Cloud API key.")
            return

        task = self.task_combo.get()
        text = self.input_text.get("1.0", "end").strip()
        if not text:
            messagebox.showwarning("Input required", "Please enter some text to analyze.")
            return

        searched_entity = self.entity_entry.get().strip() if task == "Entity Extraction" else None

        # Prepare UI
        self.run_btn.configure(state="disabled")
        self.output_text.delete("1.0", "end")
        self.output_text.insert("end", "Processing...\n")
        self.set_status("Contacting NLP Cloud…")
        self.start_progress()

        # Background thread
        threading.Thread(
            target=self._call_api,
            args=(api_key, task, text, searched_entity),
            daemon=True
        ).start()

    def _call_api(self, api_key: str, task: str, text: str, searched_entity: str | None):
        try:
            client = nlpcloud.Client(MODELS[task], api_key, gpu=False, lang="en")

            if task == "Entity Extraction":
                resp = client.entities(text, searched_entity=(searched_entity or None))
            elif task == "Sentiment Analysis":
                resp = client.sentiment(text)
            elif task == "Language Detection":
                resp = client.langdetection(text)
            else:
                resp = {"error": f"Unsupported task: {task}"}

            pretty = json.dumps(resp, ensure_ascii=False, indent=2)
            self._display_output(pretty)
            apply_json_highlight(self.output_text)
            self.set_status("Done")
        except Exception as e:
            self._display_output(json.dumps({"error": str(e)}, ensure_ascii=False, indent=2))
            self.set_status("Error – see response")
        finally:
            self.stop_progress()
            self.run_btn.configure(state="normal")

    def _display_output(self, text: str):
        self.output_text.configure(state="normal")
        self.output_text.delete("1.0", "end")
        self.output_text.insert("end", text)
        self.output_text.configure(state="normal")

    def copy_output(self):
        data = self.output_text.get("1.0", "end").strip()
        if data:
            self.clipboard_clear()
            self.clipboard_append(data)
            self.set_status("Output copied to clipboard")
        else:
            self.set_status("Nothing to copy")

    def save_result(self):
        data = self.output_text.get("1.0", "end").strip()
        if not data:
            messagebox.showinfo("Nothing to save", "There is no output to save yet.")
            return

        path = filedialog.asksaveasfilename(
            defaultextension=".json",
            filetypes=[("JSON file", "*.json"), ("Text file", "*.txt"), ("All files", "*.*")]
        )
        if not path:
            return

        # Try saving JSON if valid
        try:
            parsed = json.loads(data)
            with open(path, "w", encoding="utf-8") as f:
                json.dump(parsed, f, ensure_ascii=False, indent=2)
        except Exception:
            with open(path, "w", encoding="utf-8") as f:
                f.write(data)
        self.set_status(f"Saved: {os.path.basename(path)}")


if __name__ == "__main__":
    app = App()
    app.mainloop()

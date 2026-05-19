#!/usr/bin/env python3
"""
AirTable Form Submission Tool
A desktop GUI app to build dynamic forms and push records to Airtable via API.

Requirements: Python 3.8+  (only stdlib — no pip install needed)
Usage:        python airtable_form.py
"""

import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
import json
import urllib.request
import urllib.error
import os

# ─── Palette ────────────────────────────────────────────────────────────────
BG        = "#0d0d0d"
SURFACE   = "#161616"
CARD      = "#1e1e1e"
BORDER    = "#2a2a2a"
ACCENT    = "#00e5a0"
ACCENT2   = "#00b8ff"
TEXT      = "#f0f0f0"
SUBTEXT   = "#888888"
ERROR     = "#ff4d6d"
SUCCESS   = "#00e5a0"
MONO      = ("Courier New", 10)
HEADING   = ("Georgia", 22, "bold")
LABEL_F   = ("Helvetica", 10)
SMALL_F   = ("Helvetica", 9)

CONFIG_FILE = os.path.join(os.path.expanduser("~"), ".airtable_form_config.json")

# ─── Helpers ────────────────────────────────────────────────────────────────

def load_config():
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE) as f:
                return json.load(f)
        except Exception:
            pass
    return {"api_token": "", "base_id": "", "table_name": "", "fields": []}


def save_config(cfg):
    with open(CONFIG_FILE, "w") as f:
        json.dump(cfg, f, indent=2)


def airtable_submit(api_token, base_id, table_name, fields_data):
    """POST a single record to Airtable and return (ok, message)."""
    url = f"https://api.airtable.com/v0/{base_id}/{urllib.parse.quote(table_name)}"
    payload = json.dumps({"fields": fields_data}).encode()
    req = urllib.request.Request(
        url,
        data=payload,
        headers={
            "Authorization": f"Bearer {api_token}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            body = json.loads(resp.read().decode())
            return True, body.get("id", "OK")
    except urllib.error.HTTPError as e:
        body = e.read().decode()
        try:
            msg = json.loads(body).get("error", {}).get("message", body)
        except Exception:
            msg = body
        return False, f"HTTP {e.code}: {msg}"
    except Exception as ex:
        return False, str(ex)


import urllib.parse  # needed for quote above


# ─── Widgets ────────────────────────────────────────────────────────────────

def styled_entry(parent, **kw):
    e = tk.Entry(
        parent,
        bg=CARD, fg=TEXT, insertbackground=ACCENT,
        relief="flat", highlightthickness=1,
        highlightbackground=BORDER, highlightcolor=ACCENT,
        font=LABEL_F, **kw
    )
    return e


def styled_button(parent, text, command, accent=False, small=False):
    bg = ACCENT if accent else BORDER
    fg = BG if accent else TEXT
    f  = ("Helvetica", 9) if small else ("Helvetica", 10, "bold")
    b = tk.Button(
        parent, text=text, command=command,
        bg=bg, fg=fg, activebackground=ACCENT2, activeforeground=BG,
        relief="flat", cursor="hand2", font=f,
        padx=14, pady=6 if not small else 4,
    )
    return b


def section_label(parent, text):
    return tk.Label(parent, text=text, bg=BG, fg=SUBTEXT,
                    font=("Helvetica", 8, "bold"), anchor="w")


# ─── Main Application ────────────────────────────────────────────────────────

class AirtableApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Airtable Form Tool")
        self.configure(bg=BG)
        self.resizable(True, True)
        self.minsize(680, 520)

        self.cfg = load_config()
        self.field_rows = []   # list of dicts: {name_var, type_var, widget, frame}

        self._build_ui()
        self._load_fields_from_config()

    # ── Layout ──────────────────────────────────────────────────────────────

    def _build_ui(self):
        # ── Header
        hdr = tk.Frame(self, bg=BG)
        hdr.pack(fill="x", padx=24, pady=(20, 0))

        tk.Label(hdr, text="● AIRTABLE", bg=BG, fg=ACCENT,
                 font=("Courier New", 11, "bold")).pack(side="left")
        tk.Label(hdr, text="  FORM TOOL", bg=BG, fg=TEXT,
                 font=("Courier New", 11)).pack(side="left")

        styled_button(hdr, "⚙  Settings", self._open_settings, small=True).pack(side="right")

        tk.Frame(self, bg=BORDER, height=1).pack(fill="x", padx=24, pady=10)

        # ── Two columns
        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True, padx=24, pady=0)
        body.columnconfigure(0, weight=1)
        body.columnconfigure(1, weight=2)

        # Left: connection info (read-only summary)
        left = tk.Frame(body, bg=SURFACE, bd=0, relief="flat",
                        highlightthickness=1, highlightbackground=BORDER)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 8), pady=0)

        tk.Label(left, text="CONNECTION", bg=SURFACE, fg=SUBTEXT,
                 font=("Helvetica", 8, "bold"), anchor="w").pack(fill="x", padx=14, pady=(14, 4))

        self.conn_text = tk.Text(left, bg=SURFACE, fg=TEXT, font=MONO,
                                 relief="flat", height=6, state="disabled",
                                 wrap="word", highlightthickness=0)
        self.conn_text.pack(fill="x", padx=14, pady=(0, 12))

        tk.Frame(left, bg=BORDER, height=1).pack(fill="x", padx=14)

        tk.Label(left, text="FIELDS", bg=SURFACE, fg=SUBTEXT,
                 font=("Helvetica", 8, "bold"), anchor="w").pack(fill="x", padx=14, pady=(12, 4))

        # Scrollable field list
        self.fields_canvas = tk.Canvas(left, bg=SURFACE, highlightthickness=0, bd=0)
        self.fields_canvas.pack(fill="both", expand=True, padx=14)

        self.fields_frame = tk.Frame(self.fields_canvas, bg=SURFACE)
        self.fields_canvas.create_window((0, 0), window=self.fields_frame, anchor="nw")
        self.fields_frame.bind("<Configure>",
            lambda e: self.fields_canvas.configure(scrollregion=self.fields_canvas.bbox("all")))

        add_bar = tk.Frame(left, bg=SURFACE)
        add_bar.pack(fill="x", padx=14, pady=(8, 14))
        styled_button(add_bar, "+ Add Field", self._add_field_row, small=True).pack(side="left")
        styled_button(add_bar, "Save Layout", self._save_layout, small=True).pack(side="right")

        # Right: dynamic form
        right = tk.Frame(body, bg=SURFACE, bd=0, relief="flat",
                         highlightthickness=1, highlightbackground=BORDER)
        right.grid(row=0, column=1, sticky="nsew", padx=(8, 0), pady=0)

        tk.Label(right, text="FORM", bg=SURFACE, fg=SUBTEXT,
                 font=("Helvetica", 8, "bold"), anchor="w").pack(fill="x", padx=18, pady=(14, 4))

        # Scrollable form area
        canvas = tk.Canvas(right, bg=SURFACE, highlightthickness=0, bd=0)
        sb = ttk.Scrollbar(right, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        canvas.pack(fill="both", expand=True, padx=18)

        self.form_frame = tk.Frame(canvas, bg=SURFACE)
        canvas.create_window((0, 0), window=self.form_frame, anchor="nw")
        self.form_frame.bind("<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all")))

        # Status + Submit
        bottom = tk.Frame(right, bg=SURFACE)
        bottom.pack(fill="x", padx=18, pady=14)

        self.status_var = tk.StringVar(value="")
        self.status_lbl = tk.Label(bottom, textvariable=self.status_var,
                                   bg=SURFACE, fg=SUBTEXT, font=SMALL_F, anchor="w")
        self.status_lbl.pack(side="left", fill="x", expand=True)

        styled_button(bottom, "Submit  →", self._submit, accent=True).pack(side="right")

        self._refresh_conn_display()

    # ── Field definition panel (left side) ──────────────────────────────────

    def _add_field_row(self, name="", ftype="Text"):
        row_frame = tk.Frame(self.fields_frame, bg=SURFACE)
        row_frame.pack(fill="x", pady=2)

        name_var = tk.StringVar(value=name)
        type_var = tk.StringVar(value=ftype)

        ne = tk.Entry(row_frame, textvariable=name_var, bg=CARD, fg=TEXT,
                      font=SMALL_F, width=14, relief="flat",
                      insertbackground=ACCENT,
                      highlightthickness=1, highlightbackground=BORDER)
        ne.pack(side="left", padx=(0, 4))

        types = ["Text", "Number", "Email", "URL", "Phone", "Date",
                 "Checkbox", "Long Text", "Single Select"]
        om = ttk.OptionMenu(row_frame, type_var, ftype, *types,
                            command=lambda _: self._rebuild_form())
        om.configure(width=11)
        om.pack(side="left", padx=(0, 4))

        del_btn = tk.Button(row_frame, text="✕", bg=SURFACE, fg=ERROR,
                            relief="flat", cursor="hand2", font=SMALL_F,
                            command=lambda: self._remove_field(row_data))
        del_btn.pack(side="left")

        row_data = {"name_var": name_var, "type_var": type_var, "frame": row_frame}
        self.field_rows.append(row_data)
        name_var.trace_add("write", lambda *_: self._rebuild_form())
        self._rebuild_form()

    def _remove_field(self, row_data):
        row_data["frame"].destroy()
        self.field_rows.remove(row_data)
        self._rebuild_form()

    # ── Dynamic form builder (right side) ────────────────────────────────────

    def _rebuild_form(self):
        for w in self.form_frame.winfo_children():
            w.destroy()

        self.form_widgets = {}

        for rd in self.field_rows:
            fname = rd["name_var"].get().strip()
            ftype = rd["type_var"].get()
            if not fname:
                continue

            lbl = tk.Label(self.form_frame, text=fname, bg=SURFACE, fg=TEXT,
                           font=("Helvetica", 10), anchor="w")
            lbl.pack(fill="x", pady=(10, 2))

            sublbl = tk.Label(self.form_frame, text=ftype, bg=SURFACE, fg=SUBTEXT,
                              font=SMALL_F, anchor="w")
            sublbl.pack(fill="x")

            if ftype == "Long Text":
                w = tk.Text(self.form_frame, bg=CARD, fg=TEXT, font=LABEL_F,
                            height=4, relief="flat", insertbackground=ACCENT,
                            highlightthickness=1, highlightbackground=BORDER)
                w.pack(fill="x", pady=(2, 0))
                self.form_widgets[fname] = ("text", w)

            elif ftype == "Checkbox":
                var = tk.BooleanVar()
                cb = tk.Checkbutton(self.form_frame, variable=var, bg=SURFACE,
                                    fg=TEXT, selectcolor=CARD, activebackground=SURFACE,
                                    cursor="hand2")
                cb.pack(anchor="w", pady=(2, 0))
                self.form_widgets[fname] = ("bool", var)

            elif ftype == "Single Select":
                var = tk.StringVar()
                e = styled_entry(self.form_frame, textvariable=var)
                e.pack(fill="x", pady=(2, 0))
                hint = tk.Label(self.form_frame, text="Type the exact option value",
                                bg=SURFACE, fg=SUBTEXT, font=("Helvetica", 8))
                hint.pack(anchor="w")
                self.form_widgets[fname] = ("entry", var)

            else:
                var = tk.StringVar()
                e = styled_entry(self.form_frame, textvariable=var)
                e.pack(fill="x", pady=(2, 0))
                self.form_widgets[fname] = ("entry", var)

    # ── Submit ───────────────────────────────────────────────────────────────

    def _submit(self):
        token = self.cfg.get("api_token", "").strip()
        base  = self.cfg.get("base_id", "").strip()
        table = self.cfg.get("table_name", "").strip()

        if not token or not base or not table:
            messagebox.showerror("Missing config",
                "Please set your API Token, Base ID, and Table Name in Settings.")
            return

        fields_data = {}
        for fname, (wtype, widget) in self.form_widgets.items():
            if wtype == "text":
                val = widget.get("1.0", "end-1c").strip()
            elif wtype == "bool":
                val = widget.get()
            else:
                val = widget.get().strip()
            if val != "" and val is not False:
                # Coerce numbers
                rd = next((r for r in self.field_rows
                           if r["name_var"].get().strip() == fname), None)
                if rd and rd["type_var"].get() == "Number":
                    try:
                        val = float(val) if "." in str(val) else int(val)
                    except ValueError:
                        pass
                fields_data[fname] = val

        if not fields_data:
            messagebox.showwarning("Empty form", "Please fill in at least one field.")
            return

        self.status_var.set("Submitting…")
        self.update_idletasks()

        ok, msg = airtable_submit(token, base, table, fields_data)
        if ok:
            self.status_var.set(f"✓ Record created: {msg}")
            self.status_lbl.configure(fg=SUCCESS)
            self._clear_form()
        else:
            self.status_var.set(f"✗ Error: {msg}")
            self.status_lbl.configure(fg=ERROR)

    def _clear_form(self):
        for fname, (wtype, widget) in self.form_widgets.items():
            if wtype == "text":
                widget.delete("1.0", "end")
            elif wtype == "bool":
                widget.set(False)
            else:
                widget.set("")

    # ── Settings dialog ──────────────────────────────────────────────────────

    def _open_settings(self):
        dlg = tk.Toplevel(self)
        dlg.title("Settings")
        dlg.configure(bg=BG)
        dlg.resizable(False, False)
        dlg.grab_set()

        tk.Label(dlg, text="SETTINGS", bg=BG, fg=ACCENT,
                 font=("Courier New", 12, "bold")).pack(padx=24, pady=(20, 4), anchor="w")
        tk.Frame(dlg, bg=BORDER, height=1).pack(fill="x", padx=24, pady=(0, 16))

        fields_cfg = [
            ("API Token (PAT)", "api_token", False),
            ("Base ID", "base_id", True),
            ("Table Name", "table_name", True),
        ]

        vars_ = {}
        for label, key, show in fields_cfg:
            tk.Label(dlg, text=label, bg=BG, fg=SUBTEXT,
                     font=SMALL_F, anchor="w").pack(fill="x", padx=24)
            v = tk.StringVar(value=self.cfg.get(key, ""))
            e = styled_entry(dlg, textvariable=v, width=44,
                             show="•" if not show else "")
            e.pack(fill="x", padx=24, pady=(2, 10))
            vars_[key] = v

        hint = (
            "Token:  starts with 'pat…'\n"
            "Base ID: starts with 'app…' — find it in your Airtable API docs URL\n"
            "Table:  exact table name (case-sensitive)"
        )
        tk.Label(dlg, text=hint, bg=BG, fg=SUBTEXT,
                 font=("Courier New", 8), justify="left").pack(padx=24, pady=(0, 16), anchor="w")

        def save():
            for key, v in vars_.items():
                self.cfg[key] = v.get().strip()
            save_config(self.cfg)
            self._refresh_conn_display()
            dlg.destroy()

        styled_button(dlg, "Save", save, accent=True).pack(side="right", padx=24, pady=(0, 20))

    # ── Layout persistence ────────────────────────────────────────────────────

    def _save_layout(self):
        self.cfg["fields"] = [
            {"name": r["name_var"].get(), "type": r["type_var"].get()}
            for r in self.field_rows
        ]
        save_config(self.cfg)
        self.status_var.set("Layout saved.")
        self.status_lbl.configure(fg=SUBTEXT)

    def _load_fields_from_config(self):
        for fd in self.cfg.get("fields", []):
            self._add_field_row(fd.get("name", ""), fd.get("type", "Text"))

    # ── Connection display ────────────────────────────────────────────────────

    def _refresh_conn_display(self):
        token = self.cfg.get("api_token", "") or "—"
        base  = self.cfg.get("base_id",  "") or "—"
        table = self.cfg.get("table_name","") or "—"

        masked = token[:6] + "…" + token[-4:] if len(token) > 12 else token

        lines = f"Token : {masked}\nBase  : {base}\nTable : {table}"

        self.conn_text.configure(state="normal")
        self.conn_text.delete("1.0", "end")
        self.conn_text.insert("end", lines)
        self.conn_text.configure(state="disabled")


# ─── Entry point ─────────────────────────────────────────────────────────────

if __name__ == "__main__":
    app = AirtableApp()

    # ttk style (for OptionMenu)
    style = ttk.Style(app)
    style.theme_use("clam")
    style.configure("TMenubutton",
                    background=CARD, foreground=TEXT,
                    relief="flat", borderwidth=0)
    style.configure("TScrollbar",
                    background=BORDER, troughcolor=SURFACE,
                    arrowcolor=SUBTEXT, borderwidth=0)

    app.mainloop()

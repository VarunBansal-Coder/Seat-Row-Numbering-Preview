"""
Seat Row Numbering Preview
A standalone Tkinter application for configuring and previewing aircraft cabin
seating layouts with customisable row-skip rules.
"""

import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import csv
import io


# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------

class SeatLayout:
    """Holds all configuration and derives the seat map."""

    DEFAULT_SKIP_RULES = {
        13: "Superstition (row 13)",
        33: "Emergency exit row 33",
    }

    def __init__(self):
        self.total_display_rows: int = 30   # how many labelled rows appear
        self.blocks: list[int] = [3, 3]     # seats per block, e.g. [3,3] → A-F
        self.skip_rules: dict[int, str] = dict(self.DEFAULT_SKIP_RULES)
        self.active_skips: set[int] = set(self.skip_rules.keys())

    # seat letters flat list, e.g. [3,3] → ['A','B','C','D','E','F']
    def seat_letters(self) -> list[str]:
        letters = []
        ch = ord('A')
        for count in self.blocks:
            for _ in range(count):
                letters.append(chr(ch))
                ch += 1
        return letters

    # physical row numbers (skipping rows whose display numbers are active_skips)
    def display_rows(self) -> list[int]:
        rows = []
        n = 1
        count = 0
        while count < self.total_display_rows:
            if n not in self.active_skips:
                rows.append(n)
                count += 1
            n += 1
        return rows

    def generate_manifest(self) -> list[dict]:
        letters = self.seat_letters()
        rows = self.display_rows()
        records = []
        for row in rows:
            for letter in letters:
                records.append({
                    "Row": row,
                    "Seat": letter,
                    "Code": f"{row}{letter}",
                    "Skipped": "No",
                })
        # also add skipped rows for reference
        for row_num, reason in sorted(self.skip_rules.items()):
            if row_num in self.active_skips:
                records.append({
                    "Row": row_num,
                    "Seat": "—",
                    "Code": f"Row {row_num} SKIPPED",
                    "Skipped": reason,
                })
        records.sort(key=lambda r: (r["Row"], r["Seat"]))
        return records


# ---------------------------------------------------------------------------
# Main application window
# ---------------------------------------------------------------------------

class App(tk.Tk):
    SEAT_W = 42
    SEAT_H = 28
    SEAT_GAP = 4
    BLOCK_GAP = 14
    ROW_LABEL_W = 40
    CANVAS_PAD_X = 12
    CANVAS_PAD_Y = 8
    ROW_H = SEAT_H + SEAT_GAP

    # colour palette
    CLR_BG        = "#f0f2f5"
    CLR_PANEL     = "#ffffff"
    CLR_BORDER    = "#d1d5db"
    CLR_ACCENT    = "#3b82f6"
    CLR_SEAT_NORM = "#e2e8f0"
    CLR_SEAT_HOV  = "#bfdbfe"
    CLR_SEAT_SKIP = "#fca5a5"
    CLR_SEAT_TXT  = "#1e293b"
    CLR_HEADER    = "#1e40af"
    CLR_ROW_EVEN  = "#f8fafc"
    CLR_ROW_ODD   = "#eef2ff"

    def __init__(self):
        super().__init__()
        self.title("Seat Row Numbering Preview")
        self.configure(bg=self.CLR_BG)
        self.resizable(True, True)
        self.minsize(820, 560)

        self.layout = SeatLayout()

        # --- StringVars / IntVars for controls ---
        self.var_total_rows  = tk.IntVar(value=self.layout.total_display_rows)
        self.var_blocks      = tk.StringVar(value="3-3")
        self._skip_vars: dict[int, tk.BooleanVar] = {}   # row → BooleanVar
        self._custom_skip_row    = tk.IntVar(value=0)
        self._custom_skip_reason = tk.StringVar(value="Custom skip")

        self._build_ui()
        self._refresh_skip_panel()
        self._apply_layout()

    # -----------------------------------------------------------------------
    # UI construction
    # -----------------------------------------------------------------------

    def _build_ui(self):
        # top title bar
        title_bar = tk.Frame(self, bg=self.CLR_HEADER, height=48)
        title_bar.pack(fill=tk.X)
        title_bar.pack_propagate(False)
        tk.Label(
            title_bar, text="✈  Seat Row Numbering Preview",
            bg=self.CLR_HEADER, fg="#ffffff",
            font=("Segoe UI", 14, "bold"), anchor="w", padx=16
        ).pack(side=tk.LEFT, fill=tk.Y)

        # main area: left panel + canvas
        body = tk.Frame(self, bg=self.CLR_BG)
        body.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        self._build_left_panel(body)
        self._build_canvas_area(body)

    # --- Left control panel ---

    def _build_left_panel(self, parent):
        panel = tk.Frame(parent, bg=self.CLR_PANEL, bd=1, relief="flat",
                         highlightbackground=self.CLR_BORDER, highlightthickness=1,
                         width=230)
        panel.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 10))
        panel.pack_propagate(False)

        def section(text):
            f = tk.Frame(panel, bg=self.CLR_BG)
            f.pack(fill=tk.X, padx=8, pady=(10, 2))
            tk.Label(f, text=text.upper(), bg=self.CLR_BG,
                     fg="#64748b", font=("Segoe UI", 8, "bold")).pack(anchor="w")
            sep = tk.Frame(panel, bg=self.CLR_BORDER, height=1)
            sep.pack(fill=tk.X, padx=8)
            inner = tk.Frame(panel, bg=self.CLR_PANEL)
            inner.pack(fill=tk.X, padx=10, pady=4)
            return inner

        # --- Layout section ---
        lay = section("Layout")

        self._lbl_row(lay, "Total Rows")
        sb = ttk.Spinbox(lay, from_=1, to=100, width=8,
                         textvariable=self.var_total_rows)
        sb.pack(anchor="w", pady=(0, 6))

        self._lbl_row(lay, "Seat Blocks (e.g. 3-3, 2-4-2)")
        ttk.Entry(lay, textvariable=self.var_blocks, width=12).pack(anchor="w", pady=(0, 6))

        ttk.Button(lay, text="▶  Apply Layout",
                   command=self._apply_layout).pack(fill=tk.X, pady=(4, 2))

        # --- Skip Rules section ---
        skip_hdr = section("Skip Rules")
        self._skip_inner = skip_hdr   # we'll repopulate this frame

        # add custom skip
        add_f = section("Add Custom Skip")
        self._lbl_row(add_f, "Row Number")
        ttk.Spinbox(add_f, from_=1, to=999, width=8,
                    textvariable=self._custom_skip_row).pack(anchor="w", pady=(0, 4))
        self._lbl_row(add_f, "Reason")
        ttk.Entry(add_f, textvariable=self._custom_skip_reason, width=20).pack(anchor="w", pady=(0, 4))
        ttk.Button(add_f, text="+ Add Skip Rule",
                   command=self._add_custom_skip).pack(fill=tk.X, pady=(2, 2))

        # --- Export ---
        exp = section("Export")
        ttk.Button(exp, text="⬇  Export Manifest (CSV)",
                   command=self._export_csv).pack(fill=tk.X, pady=(2, 2))
        ttk.Button(exp, text="⬇  Export Manifest (TXT)",
                   command=self._export_txt).pack(fill=tk.X, pady=(0, 4))

    def _lbl_row(self, parent, text):
        tk.Label(parent, text=text, bg=self.CLR_PANEL,
                 fg="#374151", font=("Segoe UI", 9)).pack(anchor="w")

    # --- Canvas area ---

    def _build_canvas_area(self, parent):
        right = tk.Frame(parent, bg=self.CLR_BG)
        right.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # info bar
        self._info_var = tk.StringVar()
        info_bar = tk.Frame(right, bg=self.CLR_BG)
        info_bar.pack(fill=tk.X, pady=(0, 4))
        tk.Label(info_bar, textvariable=self._info_var,
                 bg=self.CLR_BG, fg="#475569",
                 font=("Segoe UI", 9)).pack(side=tk.LEFT)

        # legend
        leg = tk.Frame(right, bg=self.CLR_BG)
        leg.pack(fill=tk.X, pady=(0, 6))
        self._legend_item(leg, self.CLR_SEAT_NORM, "Regular seat")
        self._legend_item(leg, self.CLR_SEAT_SKIP, "Skipped row")

        # scrollable canvas
        canvas_frame = tk.Frame(right, bg=self.CLR_BORDER, bd=1, relief="flat")
        canvas_frame.pack(fill=tk.BOTH, expand=True)

        self.canvas = tk.Canvas(canvas_frame, bg="#ffffff",
                                highlightthickness=0, cursor="hand2")
        vbar = ttk.Scrollbar(canvas_frame, orient=tk.VERTICAL,
                             command=self.canvas.yview)
        hbar = ttk.Scrollbar(canvas_frame, orient=tk.HORIZONTAL,
                             command=self.canvas.xview)
        self.canvas.configure(yscrollcommand=vbar.set,
                              xscrollcommand=hbar.set)

        hbar.pack(side=tk.BOTTOM, fill=tk.X)
        vbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self.canvas.bind("<MouseWheel>",
                         lambda e: self.canvas.yview_scroll(-1*(e.delta//120), "units"))
        self.canvas.bind("<Button-4>",
                         lambda e: self.canvas.yview_scroll(-1, "units"))
        self.canvas.bind("<Button-5>",
                         lambda e: self.canvas.yview_scroll(1, "units"))

    def _legend_item(self, parent, colour, label):
        f = tk.Frame(parent, bg=self.CLR_BG)
        f.pack(side=tk.LEFT, padx=(0, 14))
        tk.Canvas(f, bg=colour, width=14, height=14,
                  highlightthickness=1,
                  highlightbackground=self.CLR_BORDER).pack(side=tk.LEFT, padx=(0, 4))
        tk.Label(f, text=label, bg=self.CLR_BG,
                 fg="#374151", font=("Segoe UI", 9)).pack(side=tk.LEFT)

    # -----------------------------------------------------------------------
    # Skip rules panel (dynamic)
    # -----------------------------------------------------------------------

    def _refresh_skip_panel(self):
        for widget in self._skip_inner.winfo_children():
            widget.destroy()
        self._skip_vars.clear()

        if not self.layout.skip_rules:
            tk.Label(self._skip_inner, text="No skip rules defined.",
                     bg=self.CLR_PANEL, fg="#94a3b8",
                     font=("Segoe UI", 9, "italic")).pack(anchor="w")
            return

        for row_num, reason in sorted(self.layout.skip_rules.items()):
            var = tk.BooleanVar(value=row_num in self.layout.active_skips)
            self._skip_vars[row_num] = var

            row_frame = tk.Frame(self._skip_inner, bg=self.CLR_PANEL)
            row_frame.pack(fill=tk.X, pady=1)

            cb = ttk.Checkbutton(
                row_frame, variable=var,
                command=lambda rn=row_num, v=var: self._toggle_skip(rn, v)
            )
            cb.pack(side=tk.LEFT)

            tk.Label(row_frame,
                     text=f"Row {row_num}",
                     bg=self.CLR_PANEL, fg="#1e293b",
                     font=("Segoe UI", 9, "bold"), width=7, anchor="w"
                     ).pack(side=tk.LEFT)

            tk.Label(row_frame,
                     text=reason,
                     bg=self.CLR_PANEL, fg="#64748b",
                     font=("Segoe UI", 8), anchor="w"
                     ).pack(side=tk.LEFT, fill=tk.X, expand=True)

            del_btn = tk.Label(row_frame, text="✕", bg=self.CLR_PANEL,
                               fg="#ef4444", cursor="hand2",
                               font=("Segoe UI", 9, "bold"))
            del_btn.pack(side=tk.RIGHT, padx=4)
            del_btn.bind("<Button-1>",
                         lambda e, rn=row_num: self._remove_skip(rn))

    def _toggle_skip(self, row_num: int, var: tk.BooleanVar):
        if var.get():
            self.layout.active_skips.add(row_num)
        else:
            self.layout.active_skips.discard(row_num)
        self._draw_diagram()

    def _add_custom_skip(self):
        rn = self._custom_skip_row.get()
        if rn < 1:
            messagebox.showwarning("Invalid Row", "Row number must be ≥ 1.")
            return
        reason = self._custom_skip_reason.get().strip() or "Custom skip"
        self.layout.skip_rules[rn] = reason
        self.layout.active_skips.add(rn)
        self._refresh_skip_panel()
        self._draw_diagram()

    def _remove_skip(self, row_num: int):
        self.layout.skip_rules.pop(row_num, None)
        self.layout.active_skips.discard(row_num)
        self._refresh_skip_panel()
        self._draw_diagram()

    # -----------------------------------------------------------------------
    # Apply Layout
    # -----------------------------------------------------------------------

    def _apply_layout(self):
        # parse total rows
        try:
            total = int(self.var_total_rows.get())
            if total < 1:
                raise ValueError
        except (ValueError, tk.TclError):
            messagebox.showerror("Invalid Input", "Total rows must be a positive integer.")
            return

        # parse blocks string like "3-3" or "2-4-2"
        raw = self.var_blocks.get().strip()
        try:
            parts = [int(p) for p in raw.split("-")]
            if not parts or any(p < 1 for p in parts):
                raise ValueError
        except ValueError:
            messagebox.showerror("Invalid Input",
                                 'Seat blocks must be dash-separated positive integers, e.g. "3-3" or "2-4-2".')
            return

        self.layout.total_display_rows = total
        self.layout.blocks = parts
        self._draw_diagram()

    # -----------------------------------------------------------------------
    # Drawing
    # -----------------------------------------------------------------------

    def _draw_diagram(self):
        self.canvas.delete("all")

        letters = self.layout.seat_letters()
        display_rows = self.layout.display_rows()

        n_cols = len(letters)
        n_rows = len(display_rows)

        # compute column x-positions (accounting for block gaps)
        col_x = []
        x = self.CANVAS_PAD_X + self.ROW_LABEL_W + self.SEAT_GAP
        block_ends = set()
        cumulative = 0
        for blk in self.layout.blocks:
            for j in range(blk):
                col_x.append(x)
                x += self.SEAT_W + self.SEAT_GAP
            cumulative += blk
            block_ends.add(cumulative - 1)
            x += self.BLOCK_GAP  # aisle between blocks

        total_w = x + self.CANVAS_PAD_X
        total_h = self.CANVAS_PAD_Y * 2 + 28 + n_rows * self.ROW_H

        # --- header row (seat letters) ---
        y_hdr = self.CANVAS_PAD_Y
        self.canvas.create_text(
            self.CANVAS_PAD_X + self.ROW_LABEL_W // 2, y_hdr + 14,
            text="Row", fill=self.CLR_HEADER,
            font=("Segoe UI", 8, "bold")
        )
        for ci, letter in enumerate(letters):
            cx = col_x[ci] + self.SEAT_W // 2
            self.canvas.create_text(
                cx, y_hdr + 14, text=letter,
                fill=self.CLR_HEADER,
                font=("Segoe UI", 8, "bold")
            )

        # --- seat rows ---
        skipped_set = self.layout.active_skips
        # We need to know which physical row numbers were skipped WITHIN our range
        # Build a list of all physical rows in sequence including skipped
        all_rows_in_range = []
        n = 1
        drawn = 0
        skipped_seen = set()
        while drawn < len(display_rows):
            if n in skipped_set:
                skipped_seen.add(n)
            else:
                drawn += 1
            if drawn <= len(display_rows):
                all_rows_in_range.append((n, n in skipped_set))
            n += 1

        # which physical rows are skipped inside our display window?
        # We only show skipped rows that fall between 1 and the last display row
        last_display = display_rows[-1] if display_rows else 0
        rows_to_draw = []  # (row_number, is_skipped)
        for rn in range(1, last_display + 1):
            if rn in skipped_set:
                rows_to_draw.append((rn, True))
            elif rn in display_rows:
                rows_to_draw.append((rn, False))

        total_h = self.CANVAS_PAD_Y * 2 + 28 + len(rows_to_draw) * self.ROW_H
        self.canvas.configure(scrollregion=(0, 0, total_w, total_h))

        for ri, (rn, is_skipped) in enumerate(rows_to_draw):
            y = self.CANVAS_PAD_Y + 28 + ri * self.ROW_H
            row_bg = self.CLR_ROW_EVEN if ri % 2 == 0 else self.CLR_ROW_ODD

            # row label
            lbl_x = self.CANVAS_PAD_X
            self.canvas.create_rectangle(
                lbl_x, y, lbl_x + self.ROW_LABEL_W - 2, y + self.SEAT_H,
                fill=self.CLR_HEADER if is_skipped else row_bg,
                outline=self.CLR_BORDER, width=1
            )
            self.canvas.create_text(
                lbl_x + self.ROW_LABEL_W // 2, y + self.SEAT_H // 2,
                text=str(rn),
                fill="#ffffff" if is_skipped else self.CLR_SEAT_TXT,
                font=("Segoe UI", 8, "bold" if is_skipped else "normal")
            )

            if is_skipped:
                # draw a "SKIP" banner across all seat columns
                skip_reason = self.layout.skip_rules.get(rn, "Skipped")
                x0 = col_x[0]
                x1 = col_x[-1] + self.SEAT_W
                self.canvas.create_rectangle(
                    x0, y, x1, y + self.SEAT_H,
                    fill=self.CLR_SEAT_SKIP, outline=self.CLR_BORDER, width=1
                )
                self.canvas.create_text(
                    (x0 + x1) // 2, y + self.SEAT_H // 2,
                    text=f"ROW {rn} SKIPPED — {skip_reason}",
                    fill="#7f1d1d",
                    font=("Segoe UI", 8, "italic")
                )
            else:
                for ci, letter in enumerate(letters):
                    sx = col_x[ci]
                    seat_code = f"{rn}{letter}"
                    rect = self.canvas.create_rectangle(
                        sx, y, sx + self.SEAT_W, y + self.SEAT_H,
                        fill=self.CLR_SEAT_NORM,
                        outline=self.CLR_BORDER, width=1,
                        tags=("seat", seat_code)
                    )
                    txt = self.canvas.create_text(
                        sx + self.SEAT_W // 2, y + self.SEAT_H // 2,
                        text=seat_code,
                        fill=self.CLR_SEAT_TXT,
                        font=("Segoe UI", 7),
                        tags=("seat_txt", seat_code)
                    )
                    # hover highlight
                    self.canvas.tag_bind(
                        seat_code, "<Enter>",
                        lambda e, r=rect: self.canvas.itemconfig(r, fill=self.CLR_SEAT_HOV)
                    )
                    self.canvas.tag_bind(
                        seat_code, "<Leave>",
                        lambda e, r=rect: self.canvas.itemconfig(r, fill=self.CLR_SEAT_NORM)
                    )

        # update info bar
        n_seats = len(display_rows) * len(letters)
        n_skipped = sum(1 for rn, sk in rows_to_draw if sk)
        self._info_var.set(
            f"{len(display_rows)} rows  ·  {len(letters)} seats/row  "
            f"·  {n_seats} total seats  ·  {n_skipped} skipped row(s) shown"
        )

    # -----------------------------------------------------------------------
    # Export
    # -----------------------------------------------------------------------

    def _export_csv(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
            title="Export Seating Manifest"
        )
        if not path:
            return
        records = self.layout.generate_manifest()
        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=["Row", "Seat", "Code", "Skipped"])
            writer.writeheader()
            writer.writerows(records)
        messagebox.showinfo("Export Complete",
                            f"Manifest exported to:\n{path}")

    def _export_txt(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".txt",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")],
            title="Export Seating Manifest"
        )
        if not path:
            return
        records = self.layout.generate_manifest()
        letters = self.layout.seat_letters()
        display_rows = self.layout.display_rows()

        buf = io.StringIO()
        buf.write("=" * 60 + "\n")
        buf.write("  SEAT ROW NUMBERING MANIFEST\n")
        buf.write("=" * 60 + "\n")
        buf.write(f"  Rows     : {self.layout.total_display_rows}\n")
        buf.write(f"  Blocks   : {'-'.join(str(b) for b in self.layout.blocks)}\n")
        buf.write(f"  Seats/Row: {len(letters)} ({' '.join(letters)})\n")
        buf.write(f"  Skips    : {', '.join(f'Row {r}' for r in sorted(self.layout.active_skips)) or 'None'}\n")
        buf.write("=" * 60 + "\n\n")

        for r in display_rows:
            seats = "  ".join(f"{r}{l}" for l in letters)
            buf.write(f"  Row {r:>3}:  {seats}\n")

        if self.layout.active_skips:
            buf.write("\nSKIPPED ROWS:\n")
            for rn in sorted(self.layout.active_skips):
                reason = self.layout.skip_rules.get(rn, "")
                buf.write(f"  Row {rn:>3}: {reason}\n")

        with open(path, "w", encoding="utf-8") as f:
            f.write(buf.getvalue())
        messagebox.showinfo("Export Complete",
                            f"Manifest exported to:\n{path}")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    app = App()
    app.mainloop()

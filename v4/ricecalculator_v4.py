import html
import re
import sys
import tkinter as tk
from tkinter import font as tkfont

from calculator_engine_v4 import CalculatorEngineV4


class RiceCalculatorV4:
    def __init__(self, master):
        self.master = master
        master.title("Rice Calculator V4 (HS-1210TS Non-K / JS-40B K)")
        master.geometry("720x780")
        master.minsize(640, 720)

        self.engine = CalculatorEngineV4()
        self.active_flashes = {}
        self._history_text = ""
        self._fitting_history = False
        self._reset_history_log()
        self._setting_log_after_id = None
        self._copy_feedback_after_ids = {}
        self._selector_labels = []

        self.setup_ui()
        self.update_settings()
        self.update_display()

    def setup_ui(self):
        self.mode_frame = tk.Frame(self.master)
        self.mode_frame.grid(row=0, column=0, columnspan=5, pady=5, sticky="ew")
        tk.Label(self.mode_frame, text="Calculator Type:").pack(side=tk.LEFT, padx=5)
        self.calc_type_var = tk.StringVar(value="NON_K")
        tk.Radiobutton(
            self.mode_frame, text="Non-K (HS-1210TS)", variable=self.calc_type_var,
            value="NON_K", command=self.update_engine_mode,
        ).pack(side=tk.LEFT)
        tk.Radiobutton(
            self.mode_frame, text="K-Type (JS-40B)", variable=self.calc_type_var,
            value="K", command=self.update_engine_mode,
        ).pack(side=tk.LEFT)

        tk.Label(self.mode_frame, text="Digits:").pack(side=tk.LEFT, padx=(15, 5))
        # Non-K defaults to the 12-digit HS-1210TS; K defaults to the
        # 14-digit JS-40B.  Either width remains selectable in either
        # mode, and each mode remembers its own selection.
        self.precision_by_mode = {"NON_K": 12, "K": 14}
        self.precision_var = tk.IntVar(value=12)
        tk.Radiobutton(
            self.mode_frame, text="12", variable=self.precision_var,
            value=12, command=self.update_precision,
        ).pack(side=tk.LEFT)
        tk.Radiobutton(
            self.mode_frame, text="14", variable=self.precision_var,
            value=14, command=self.update_precision,
        ).pack(side=tk.LEFT)

        # Read-only history/status strip.  A Label (rather than an Entry)
        # prevents accidental editing, selection, and cursor movement.
        self.history_frame = tk.Frame(
            self.master, bg="white", highlightthickness=1,
            highlightbackground="#d6d6d6",
        )
        self.history_frame.grid(
            row=1, column=0, columnspan=5, padx=10, pady=(2, 0), sticky="ew"
        )
        # Fixed height: shrinking the history font must not move the
        # display or keys below it.
        self.history_frame.config(height=30)
        self.history_frame.grid_propagate(False)
        self.history_label = tk.Label(
            self.history_frame, text="", anchor="e", bg="white", fg="#444444",
            font=("Segoe UI", 12), padx=8, pady=4,
        )
        self.history_label.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.history_label.bind("<Configure>", lambda _event: self._fit_history_text())

        button_style = {
            "font": ("Segoe UI", 9),
            "bg": "#f5f5f5",
            "activebackground": "#e8e8e8",
            "relief": "solid",
            "bd": 1,
            "padx": 6,
            "pady": 1,
            "state": tk.DISABLED,
        }
        self.clear_log_button = tk.Button(
            self.history_frame, text="지우기", command=self.clear_history_log,
            **button_style,
        )
        self.clear_log_button.pack(side=tk.RIGHT, padx=(0, 4), pady=3)
        self.copy_log_button = tk.Button(
            self.history_frame, text="복사", command=self.copy_history_log,
            **button_style,
        )
        self.copy_log_button.pack(side=tk.RIGHT, padx=(4, 4), pady=3)

        self.display_frame = tk.Frame(self.master, bg="black", bd=5, relief="sunken")
        self.display_frame.grid(row=2, column=0, columnspan=5, padx=10, pady=10, sticky="nsew")

        self.indicator_label = tk.Label(
            self.display_frame, text="", font=("Arial", 14, "bold"), bg="black", fg="#00FF00"
        )
        self.indicator_label.pack(anchor="w", padx=8, pady=(4, 0))

        self.display = tk.Text(
            self.display_frame, height=1, width=20, font=("DS-Digital", 72),
            bg="black", fg="#00FF00", relief="flat", bd=0,
        )
        self.display.pack(expand=True, fill="both")
        self.display.tag_configure("right", justify="right")

        self.switch_frame = tk.Frame(self.master)
        self.switch_frame.grid(row=3, column=0, columnspan=5, pady=5, sticky="ew")
        self.setup_rounding_switch()
        self.setup_decimal_switch()

        self.setup_buttons()

        # Keep the mode, history, and switch rows at their natural height
        # when the window is resized; extra height belongs to the display
        # and keys.
        self.master.grid_rowconfigure(0, weight=0)
        self.master.grid_rowconfigure(1, weight=0)
        self.master.grid_rowconfigure(2, weight=1)
        self.master.grid_rowconfigure(3, weight=0)
        for i in range(4, 11):
            self.master.grid_rowconfigure(i, weight=1)
        for i in range(5):
            self.master.grid_columnconfigure(i, weight=1)

    def setup_rounding_switch(self):
        frame = tk.Frame(self.switch_frame)
        frame.pack(side=tk.LEFT, padx=10)
        tk.Label(frame, text="ROUND").pack()
        # HS-1210TS: up / 5/4 / down.  Default is 5/4.
        self.round_var = tk.IntVar(value=1)
        tk.Scale(
            frame, from_=0, to=2, orient=tk.HORIZONTAL, showvalue=0, length=110,
            variable=self.round_var, command=self.update_settings,
        ).pack()
        self._add_selector_labels(frame, ["↑", "5/4", "↓"], 110, self.round_var)

    def setup_decimal_switch(self):
        frame = tk.Frame(self.switch_frame)
        frame.pack(side=tk.LEFT, padx=10)
        tk.Label(frame, text="DECIMAL").pack()
        # HS-1210TS: + / 4 / 3 / 2 / 1 / 0 / F.  Default is F.
        self.dec_var = tk.IntVar(value=6)
        tk.Scale(
            frame, from_=0, to=6, orient=tk.HORIZONTAL, showvalue=0, length=260,
            variable=self.dec_var, command=self.update_settings,
        ).pack()
        self._add_selector_labels(
            frame, ["+", "4", "3", "2", "1", "0", "F"], 260, self.dec_var
        )

    @staticmethod
    def _selector_label_centers(length, count):
        # A Tk Scale's 30 px slider cannot put its centre at either end
        # of the widget: the centre travels from 15 px to length-15 px.
        # Put each label centre on the corresponding slider centre.
        if count == 1:
            return [length / 2]
        travel = length - 30
        return [15 + travel * index / (count - 1) for index in range(count)]

    def _add_selector_labels(self, frame, labels, length, variable):
        canvas = tk.Canvas(
            frame, width=length, height=24, bd=0, highlightthickness=0,
            bg=frame.cget("bg"), cursor="hand2",
        )
        canvas.pack(pady=(1, 0))
        selector = {
            "canvas": canvas,
            "labels": labels,
            "length": length,
            "variable": variable,
        }
        self._selector_labels.append(selector)
        canvas.bind(
            "<Button-1>",
            lambda event, item=selector: self._selector_label_click(event, item),
        )
        self._draw_selector_labels(selector)

    def _draw_selector_labels(self, selector):
        canvas = selector["canvas"]
        canvas.delete("all")
        selected = selector["variable"].get()
        centers = self._selector_label_centers(
            selector["length"], len(selector["labels"])
        )
        for index, (label, center_x) in enumerate(zip(selector["labels"], centers)):
            is_selected = index == selected
            font = ("Arial", 9, "bold" if is_selected else "normal")
            fill = "#005fb8" if is_selected else "#333333"
            text_id = canvas.create_text(
                center_x, 12, text=label, font=font, fill=fill
            )
            if is_selected:
                x0, y0, x1, y1 = canvas.bbox(text_id)
                box_id = canvas.create_rectangle(
                    x0 - 4, y0 - 2, x1 + 4, y1 + 2,
                    outline="#0096ff", fill="#eaf6ff", width=1,
                )
                canvas.tag_lower(box_id, text_id)

    def _selector_label_click(self, event, selector):
        centers = self._selector_label_centers(
            selector["length"], len(selector["labels"])
        )
        index = min(range(len(centers)), key=lambda i: abs(centers[i] - event.x))
        if selector["variable"].get() != index:
            selector["variable"].set(index)
            self.update_settings()

    def _refresh_selector_labels(self):
        for selector in self._selector_labels:
            self._draw_selector_labels(selector)

    def setup_buttons(self):
        buttons = [
            ("VAT-", 0, 3, 1, 1), ("VAT+", 0, 4, 1, 1),
            ("", 1, 0, 1, 1), ("%", 1, 1, 1, 1), ("√", 1, 2, 1, 1), ("▶", 1, 3, 1, 1), ("GT", 1, 4, 1, 1),
            ("MC", 2, 0, 1, 1), ("MR", 2, 1, 1, 1), ("M-", 2, 2, 1, 1), ("M+", 2, 3, 1, 1), ("÷", 2, 4, 1, 1),
            ("+/-", 3, 0, 1, 1), ("7", 3, 1, 1, 1), ("8", 3, 2, 1, 1), ("9", 3, 3, 1, 1), ("×", 3, 4, 1, 1),
            ("C", 4, 0, 1, 1), ("4", 4, 1, 1, 1), ("5", 4, 2, 1, 1), ("6", 4, 3, 1, 1), ("-", 4, 4, 1, 1),
            ("AC", 5, 0, 1, 1), ("1", 5, 1, 1, 1), ("2", 5, 2, 1, 1), ("3", 5, 3, 1, 1), ("+", 5, 4, 2, 1),
            ("0", 6, 0, 1, 1), ("00", 6, 1, 1, 1), (".", 6, 2, 1, 1), ("=", 6, 3, 1, 1),
        ]

        self.btn_objs = {}
        for text, row, col, rowspan, colspan in buttons:
            bg = "#f0f0f0"
            if text in ("AC", "C"):
                bg = "orange"
            elif text.isdigit() or text in (".", "00"):
                bg = "white"
            elif text in ("+", "-", "×", "÷", "="):
                bg = "#e0e0e0"

            state = tk.DISABLED if text == "" else tk.NORMAL
            btn = tk.Button(
                self.master, text=text, font=("Arial", 14, "bold"), bg=bg,
                relief="raised", bd=3, state=state,
                command=lambda t=text: self.on_click(t),
            )
            btn.grid(
                row=row + 4, column=col, rowspan=rowspan, columnspan=colspan,
                sticky="nsew", padx=2, pady=2,
            )
            if text:
                self.btn_objs[text] = btn

    def update_engine_mode(self):
        self.engine.calc_mode = self.calc_type_var.get()
        self.precision_var.set(self.precision_by_mode[self.engine.calc_mode])
        self.engine.set_precision(self.precision_var.get())
        self.engine.all_clear()
        # The same physical keys are VAT on the Canon and TAX in K mode.
        if self.engine.calc_mode == "K":
            self.btn_objs["VAT-"].config(text="TAX-")
            self.btn_objs["VAT+"].config(text="TAX+")
        else:
            self.btn_objs["VAT-"].config(text="VAT-")
            self.btn_objs["VAT+"].config(text="VAT+")
        self._append_log_context_if_needed()
        self.update_display()

    def update_precision(self):
        self.precision_by_mode[self.calc_type_var.get()] = self.precision_var.get()
        self.engine.set_precision(self.precision_var.get())
        self.engine.all_clear()
        self._append_log_context_if_needed()
        self.update_display()

    def update_settings(self, _val=None):
        rounding_modes = ["UP", "5/4", "DOWN"]
        decimal_modes = ["+", "4", "3", "2", "1", "0", "F"]
        self.engine.set_rounding_selector(rounding_modes[self.round_var.get()])
        self.engine.set_decimal_selector(decimal_modes[self.dec_var.get()])
        self._refresh_selector_labels()
        self._schedule_setting_log()
        self.update_display()

    def on_click(self, key):
        before = self._log_snapshot()
        if key.isdigit() or key in (".", "00"):
            if key == "00":
                self.engine.input_digit("0")
                self.engine.input_digit("0")
            else:
                self.engine.input_digit(key)
        elif key in ("+", "-", "×", "÷"):
            self.engine.set_operator(key)
        elif key == "=":
            self.engine.equals()
        elif key == "AC":
            self.engine.all_clear()
        elif key == "C":
            self.engine.clear()
        elif key == "▶":
            self.engine.backspace()
        elif key == "+/-":
            self.engine.change_sign()
        elif key == "√":
            self.engine.square_root()
        elif key == "M+":
            self.engine.m_plus()
        elif key == "M-":
            self.engine.m_minus()
        elif key == "MR":
            self.engine.m_recall()
        elif key == "MC":
            self.engine.m_clear()
        elif key == "GT":
            self.engine.gt_recall()
        elif key == "VAT+":
            self.engine.vat_plus()
        elif key == "VAT-":
            self.engine.vat_minus()
        elif key == "%":
            self.engine.percent()

        self._record_history_key(key, before, self._log_snapshot())
        self.update_display()

    # ------------------------------------------------------------------
    # Copyable key-sequence log
    # ------------------------------------------------------------------
    def _reset_history_log(self):
        self._log_lines = []
        self._log_tokens = []
        self._log_notes = []
        self._log_button_count = 0
        self._log_number_open = False
        self._log_initial_context = None
        self._log_last_context = None

    def _log_has_content(self):
        return bool(self._log_lines or self._log_tokens)

    def _log_context_text(self):
        if self.engine.calc_mode == "K":
            mode = "K-Type (JS-40B)"
        else:
            mode = "Non-K (HS-1210TS)"
        decimal = self.engine.decimal_selector
        if decimal == "+":
            decimal = "ADD"
        return (
            f"{mode} · {self.engine.precision_limit}자리 · "
            f"DECIMAL {decimal} · ROUND {self.engine.rounding_selector}"
        )

    def _append_log_context_if_needed(self):
        self._setting_log_after_id = None
        if not self._log_has_content():
            return
        context = self._log_context_text()
        if context == self._log_last_context:
            return
        self._finalize_log_line()
        line = f"설정 변경: {context}"
        self._log_lines.append(line)
        self._log_last_context = context
        print(line, flush=True)

    def _schedule_setting_log(self):
        """Record a slider change once, after it settles."""
        if not self._log_has_content():
            return
        if self._log_context_text() == self._log_last_context:
            return
        if self._setting_log_after_id is not None:
            self.master.after_cancel(self._setting_log_after_id)
        self._setting_log_after_id = self.master.after(
            600, self._append_log_context_if_needed
        )

    def _flush_setting_log(self):
        if self._setting_log_after_id is not None:
            self.master.after_cancel(self._setting_log_after_id)
            self._setting_log_after_id = None
        self._append_log_context_if_needed()

    def _log_snapshot(self):
        engine = self.engine
        return {
            "display": engine.get_display_text(),
            "value": engine.display_value,
            "pending_left": engine.pending_left,
            "pending_op": engine.pending_op,
            "operand_entered": engine.operand_entered,
            "entry_started": engine.entry_started,
            "constant_op": engine.constant_op,
            "constant_val": engine.constant_val,
            "constant_source": engine.constant_source,
            "memory": engine.memory_m,
            "error": engine.error,
            "is_k_active": engine.is_k_active,
        }

    @staticmethod
    def _log_trim_dot(text):
        return text[:-1] if text.endswith(".") else text

    def _log_value(self, value):
        return self._log_trim_dot(self.engine.format_number(value))

    def _log_display(self, snapshot):
        return self._log_trim_dot(snapshot["display"])

    def _log_note_for_key(self, key, label, before, after):
        after_display = self._log_display(after)

        if key in ("+", "-", "×", "÷"):
            if before["is_k_active"] and before["entry_started"]:
                return (
                    f"K: {self._log_display(before)} {before['constant_op']} "
                    f"{self._log_value(before['constant_val'])} → {after_display}"
                )
            if before["pending_op"] is not None and before["operand_entered"]:
                prefix = "K: " if before["is_k_active"] else ""
                return (
                    f"{prefix}{self._log_value(before['pending_left'])} "
                    f"{before['pending_op']} {self._log_display(before)} "
                    f"→ {after_display}"
                )
            return None

        if key == "=":
            if before["pending_op"] is not None:
                prefix = "K: " if before["is_k_active"] else ""
                left = self._log_value(before["pending_left"])
                if before["operand_entered"]:
                    return (
                        f"{prefix}{left} {before['pending_op']} "
                        f"{self._log_display(before)} = {after_display}"
                    )
                return (
                    f"{prefix}{left} {before['pending_op']} (같은 값) "
                    f"= {after_display}"
                )
            if before["constant_op"] is not None:
                if before["constant_source"] == "percent":
                    return (
                        f"K: {self._log_display(before)} → {after_display} "
                        f"(%{before['constant_op']} "
                        f"{self._log_value(before['constant_val'])})"
                    )
                prefix = "K: " if before["is_k_active"] else ""
                return (
                    f"{prefix}{self._log_display(before)} {before['constant_op']} "
                    f"{self._log_value(before['constant_val'])} = {after_display}"
                )
            return None

        if key == "√":
            return f"√{self._log_display(before)} = {after_display}"

        if key == "%":
            if before["pending_op"] is not None:
                return (
                    f"{self._log_value(before['pending_left'])} "
                    f"{before['pending_op']} {self._log_display(before)}% "
                    f"= {after_display}"
                )
            return f"{self._log_display(before)}% = {after_display}"

        if key in ("VAT+", "VAT-"):
            return f"{self._log_display(before)} {label} = {after_display}"
        if key in ("MR", "GT"):
            return f"{label} → {after_display}"
        if key in ("M+", "M-"):
            return f"M → {self._log_value(after['memory'])}"
        if key == "MC":
            return "M → 0"
        if key == "+/-" and before["display"] != after["display"]:
            return f"{self._log_display(before)} → {after_display}"
        return None

    def _record_history_key(self, key, before, after):
        self._flush_setting_log()
        if self._log_initial_context is None:
            self._log_initial_context = self._log_context_text()
            self._log_last_context = self._log_initial_context

        self._log_button_count += 1

        label = key
        if self.engine.calc_mode == "K" and key in ("VAT+", "VAT-"):
            label = key.replace("VAT", "TAX")

        if key.isdigit() or key in (".", "00"):
            if self._log_number_open and self._log_tokens:
                self._log_tokens[-1] += key
            else:
                self._log_tokens.append(key)
            self._log_number_open = True
        else:
            token = {"+": "＋", "-": "－"}.get(label, label)
            self._log_tokens.append(token)
            self._log_number_open = False

        note = self._log_note_for_key(key, label, before, after)
        if note:
            self._log_notes.append(note)
        if after["error"] and key not in ("AC", "C"):
            if self._log_notes:
                self._log_notes[-1] += " [E]"
            else:
                self._log_notes.append("[E]")

        if self._should_finalize_log_line(key, after):
            self._finalize_log_line()

    @staticmethod
    def _should_finalize_log_line(key, after):
        if key in ("=", "AC"):
            return True
        if after["error"]:
            return True
        if key in ("√", "%", "+/-", "VAT+", "VAT-", "MR", "GT", "M+", "M-", "MC", "C"):
            # Inside a pending expression these are part of the same
            # button sequence; otherwise they complete one step.
            return after["pending_op"] is None
        return False

    @staticmethod
    def _log_note_result(note):
        for separator in (" → ", " = "):
            if separator in note:
                return note.rsplit(separator, 1)[1].removesuffix(" [E]")
        return None

    def _current_log_line(self):
        if not self._log_tokens:
            return ""
        tokens = "".join(f"【{token}】" for token in self._log_tokens)
        if not self._log_notes:
            return tokens

        # In an operator chain, each intermediate result is already the
        # end of one note and the start of the next.  Show it once and
        # put the following operations on continuation lines:
        #   1.001... - 1 → 0.001...
        #   ↳ ÷ 3 → 0.000393...
        #   ↳ + 1 = 1.000393...
        notes = list(self._log_notes)
        is_chain = False
        for index in range(1, len(notes)):
            previous_result = self._log_note_result(self._log_notes[index - 1])
            if previous_result and notes[index].startswith(previous_result + " "):
                notes[index] = notes[index][len(previous_result) + 1:]
                is_chain = True

        if is_chain:
            lines = [f"{tokens}  {notes[0]}"]
            lines.extend(f"↳ {note}" for note in notes[1:])
            return "\n".join(lines)
        return f"{tokens}  " + "; ".join(notes)

    def _finalize_log_line(self):
        line = self._current_log_line()
        if line:
            self._log_lines.append(line)
            # Also leave the process in the command window when the GUI
            # was started from one.
            print(line, flush=True)
        self._log_tokens = []
        self._log_notes = []
        self._log_number_open = False

    def _format_history_log(self):
        self._flush_setting_log()
        lines = list(self._log_lines)
        current = self._current_log_line()
        if current:
            lines.append(current)
        if not lines:
            return ""
        header = self._log_initial_context or self._log_context_text()
        return "\n".join(
            [header, "", *lines, "", f"총 버튼 입력 횟수: {self._log_button_count}회"]
        )

    @staticmethod
    def _history_log_html(text):
        """HTML version with only the leading key tokens coloured.

        The plain-text clipboard format is supplied separately, so
        Notepad receives the original text with no tags at all.  A rich
        web editor can choose this HTML format instead.
        """
        escaped = html.escape(text, quote=False)
        coloured = re.sub(
            r"^(?:【[^】]+】)+",
            lambda match: (
                # Both forms: newer editors keep the span style, older
                # board editors sometimes keep only <font color>.
                '<span style="color:#0096ff;">'
                f'<font color="#0096ff">{match.group(0)}</font></span>'
            ),
            escaped,
            flags=re.MULTILINE,
        )
        # HTML would otherwise collapse the two-space gap after the keys.
        coloured = coloured.replace("  ", "&nbsp;&nbsp;")
        return coloured.replace("\r\n", "\n").replace("\n", "<br>\n")

    @staticmethod
    def _windows_html_clipboard_payload(fragment):
        """Wrap an HTML fragment in Windows' CF_HTML clipboard format."""
        header_template = (
            "Version:0.9\r\n"
            "StartHTML:{:010d}\r\n"
            "EndHTML:{:010d}\r\n"
            "StartFragment:{:010d}\r\n"
            "EndFragment:{:010d}\r\n"
        )
        prefix = "<html><body>\r\n<!--StartFragment-->"
        suffix = "<!--EndFragment-->\r\n</body></html>"

        start_html = len(header_template.format(0, 0, 0, 0).encode("utf-8"))
        start_fragment = start_html + len(prefix.encode("utf-8"))
        end_fragment = start_fragment + len(fragment.encode("utf-8"))
        end_html = end_fragment + len(suffix.encode("utf-8"))
        header = header_template.format(
            start_html, end_html, start_fragment, end_fragment
        )
        return (header + prefix + fragment + suffix).encode("utf-8") + b"\0"

    def _copy_windows_rich_clipboard(self, text):
        """Put HTML and plain text on the Windows clipboard together."""
        import ctypes
        import time
        from ctypes import wintypes

        user32 = ctypes.WinDLL("user32", use_last_error=True)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

        user32.OpenClipboard.argtypes = [wintypes.HWND]
        user32.OpenClipboard.restype = wintypes.BOOL
        user32.EmptyClipboard.restype = wintypes.BOOL
        user32.CloseClipboard.restype = wintypes.BOOL
        user32.RegisterClipboardFormatW.argtypes = [wintypes.LPCWSTR]
        user32.RegisterClipboardFormatW.restype = wintypes.UINT
        user32.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
        user32.SetClipboardData.restype = wintypes.HANDLE

        kernel32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
        kernel32.GlobalAlloc.restype = wintypes.HGLOBAL
        kernel32.GlobalLock.argtypes = [wintypes.HGLOBAL]
        kernel32.GlobalLock.restype = wintypes.LPVOID
        kernel32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
        kernel32.GlobalUnlock.restype = wintypes.BOOL
        kernel32.GlobalFree.argtypes = [wintypes.HGLOBAL]
        kernel32.GlobalFree.restype = wintypes.HGLOBAL

        cf_unicode_text = 13
        gmem_moveable = 0x0002
        cf_html = user32.RegisterClipboardFormatW("HTML Format")
        if not cf_html:
            raise ctypes.WinError(ctypes.get_last_error())

        html_data = self._windows_html_clipboard_payload(
            self._history_log_html(text)
        )
        plain_data = (
            text.replace("\r\n", "\n").replace("\n", "\r\n")
            .encode("utf-16le") + b"\0\0"
        )

        def set_data(format_id, data):
            handle = kernel32.GlobalAlloc(gmem_moveable, len(data))
            if not handle:
                raise ctypes.WinError(ctypes.get_last_error())
            pointer = kernel32.GlobalLock(handle)
            if not pointer:
                kernel32.GlobalFree(handle)
                raise ctypes.WinError(ctypes.get_last_error())
            try:
                ctypes.memmove(pointer, data, len(data))
            finally:
                kernel32.GlobalUnlock(handle)
            if not user32.SetClipboardData(format_id, handle):
                error = ctypes.get_last_error()
                kernel32.GlobalFree(handle)
                raise ctypes.WinError(error)
            # On success the clipboard owns the memory handle.

        hwnd = self.master.winfo_id()
        for attempt in range(10):
            if user32.OpenClipboard(hwnd):
                break
            if attempt == 9:
                raise ctypes.WinError(ctypes.get_last_error())
            time.sleep(0.01)
        try:
            if not user32.EmptyClipboard():
                raise ctypes.WinError(ctypes.get_last_error())
            # HTML first: rich editors should prefer it, while plain-text
            # programs simply ignore it and take CF_UNICODETEXT.
            set_data(cf_html, html_data)
            set_data(cf_unicode_text, plain_data)
        finally:
            user32.CloseClipboard()

    def copy_history_log(self):
        text = self._format_history_log()
        if not text:
            return
        copied = False
        if sys.platform == "win32":
            try:
                self._copy_windows_rich_clipboard(text)
                copied = True
            except Exception:
                copied = False
        if not copied:
            self.master.clipboard_clear()
            self.master.clipboard_append(text)
            self.master.update()
        self._show_copy_feedback("복사됨")

    def clear_history_log(self):
        if self._setting_log_after_id is not None:
            self.master.after_cancel(self._setting_log_after_id)
            self._setting_log_after_id = None
        self._reset_history_log()
        self.update_display()
        self._show_copy_feedback("지움", clear_button=True)

    def _show_copy_feedback(self, text, clear_button=False):
        button = self.clear_log_button if clear_button else self.copy_log_button
        default_text = "지우기" if clear_button else "복사"
        button.config(text=text)
        button_id = id(button)
        if button_id in self._copy_feedback_after_ids:
            self.master.after_cancel(self._copy_feedback_after_ids[button_id])

        def restore_text():
            self._copy_feedback_after_ids.pop(button_id, None)
            button.config(text=default_text)

        self._copy_feedback_after_ids[button_id] = self.master.after(
            1000, restore_text
        )

    def flash_button(self, btn_name, color="#ffffff"):
        if btn_name not in self.btn_objs:
            return
        if btn_name in self.active_flashes:
            self.master.after_cancel(self.active_flashes[btn_name])
        self.btn_objs[btn_name].config(bg=color)
        self.master.update_idletasks()

        def end_flash():
            self.active_flashes.pop(btn_name, None)
            self.update_display()

        self.active_flashes[btn_name] = self.master.after(200, end_flash)

    def _comma_format(self, raw_text):
        try:
            sign = ""
            text = raw_text
            if text.startswith("-"):
                sign, text = "-", text[1:]
            if "." in text:
                integer, decimal = text.split(".", 1)
                integer = "{:,}".format(int(integer)) if integer else "0"
                return f"{sign}{integer}.{decimal}"
            return sign + "{:,}".format(int(text))
        except ValueError:
            return raw_text

    def _history_number(self, value):
        """Format a stored register the same way as the main display."""
        return self._comma_format(self.engine.format_number(value))

    def _build_history_text(self):
        segments = []

        if self.engine.pending_op is not None:
            pending = (
                f"{self._history_number(self.engine.pending_left)} "
                f"{self.engine.pending_op}"
            )
            if self.engine.operand_entered:
                if self.engine.is_entering_number and self.engine.entry_started:
                    operand = self._comma_format(self.engine.get_display_text())
                else:
                    operand = self._history_number(self.engine.display_value)
                pending += f" {operand}"
            segments.append(pending)

        if self.engine.constant_op is not None:
            # Do not expose the engine's internal 'normal'/'percent'
            # source names.  A percent constant is shown compactly as,
            # for example, K %- 200.
            operator = self.engine.constant_op
            if self.engine.constant_source == "percent":
                operator = f"%{operator}"
            segments.append(
                f"K {operator} {self._history_number(self.engine.constant_val)}"
            )

        if self.engine.memory_m != 0 or self.engine.memory_overflow:
            segments.append(f"M {self._history_number(self.engine.memory_m)}")
        if (
            self.engine.memory_gt != 0
            or self.engine.gt_indicator
            or self.engine.gt_overflow
        ):
            segments.append(f"GT {self._history_number(self.engine.memory_gt)}")

        return "  \u2502  ".join(segments)

    def _elide_history_text(self, text, font, available_width):
        """Shorten the middle while preserving both ends of the history."""
        ellipsis = "\u2026"
        text_width = max(0, available_width - font.measure(ellipsis))
        prefix_width = int(text_width * 0.4)
        suffix_width = text_width - prefix_width

        prefix_end = 0
        while (
            prefix_end < len(text)
            and font.measure(text[:prefix_end + 1]) <= prefix_width
        ):
            prefix_end += 1

        suffix_start = len(text)
        while (
            suffix_start > prefix_end
            and font.measure(text[suffix_start - 1:]) <= suffix_width
        ):
            suffix_start -= 1

        return text[:prefix_end].rstrip() + ellipsis + text[suffix_start:].lstrip()

    def _fit_history_text(self):
        if self._fitting_history or not hasattr(self, "history_label"):
            return

        text = self._history_text
        width = self.history_label.winfo_width()
        if width <= 50:
            # The window has not been mapped yet.  The Configure binding
            # calls this again with the real width.
            self.history_label.config(text=text, font=("Segoe UI", 12))
            return

        available_width = max(1, width - 16)
        font = None
        font_size = 9
        for size in range(12, 8, -1):
            font = tkfont.Font(family="Segoe UI", size=size)
            font_size = size
            if font.measure(text) <= available_width:
                break

        if font is not None and font.measure(text) > available_width:
            text = self._elide_history_text(text, font, available_width)

        self._fitting_history = True
        try:
            self.history_label.config(text=text, font=("Segoe UI", font_size))
        finally:
            self._fitting_history = False

    def update_display(self):
        indicators = self.engine.get_indicators()
        self.indicator_label.config(text="  ".join(f"[{item}]" for item in indicators))

        raw_text = self.engine.get_display_text()
        if self.engine.is_entering_number:
            display_str = raw_text
        else:
            display_str = self._comma_format(raw_text)

        self.display.delete("1.0", tk.END)
        self.display.insert("1.0", display_str, "right")

        self._history_text = self._build_history_text()
        self._fit_history_text()
        log_state = tk.NORMAL if self._log_has_content() else tk.DISABLED
        self.copy_log_button.config(state=log_state)
        self.clear_log_button.config(state=log_state)

        if self.engine.gt_updated:
            self.engine.gt_updated = False
            self.flash_button("GT", "#ffffff")
        if self.engine.m_updated:
            self.engine.m_updated = False
            self.flash_button("MR", "#ffffff")

        if "MR" not in self.active_flashes:
            self.btn_objs["MR"].config(bg="#c8ffc8" if self.engine.memory_m != 0 else "#f0f0f0")
        if "GT" not in self.active_flashes:
            self.btn_objs["GT"].config(bg="#c8c8ff" if self.engine.memory_gt != 0 else "#f0f0f0")


def main():
    root = tk.Tk()
    RiceCalculatorV4(root)
    root.mainloop()


if __name__ == "__main__":
    main()

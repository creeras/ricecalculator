"""Rice Calculator engine v4.

Non-K mode follows the verified Canon HS-1210TS behaviour recorded in
HS1210TS_NonK_verified_notes.md.  K mode will be verified against the
14-digit Casio JS-40B; for now it keeps the v3 Casio-style constant and
percent formulas as a legacy path.
"""

from decimal import Decimal, InvalidOperation, ROUND_DOWN, ROUND_HALF_UP, ROUND_UP, getcontext


ZERO = Decimal("0")
HUNDRED = Decimal("100")
DISPLAY_DIGITS = 12  # default width; 14 is also selectable
OVERFLOW_LIMIT = Decimal("1000000000000")  # 10^12, the 12-digit limit


class CalculatorEngineV4:
    def __init__(self):
        getcontext().prec = 28

        self.calc_mode = "NON_K"  # "NON_K" or "K"
        self.precision_limit = DISPLAY_DIGITS

        # Physical switches on the HS-1210TS.
        self.decimal_selector = "F"       # '+', '4', '3', '2', '1', '0', 'F'
        self.rounding_selector = "5/4"    # 'UP', '5/4', 'DOWN'

        # Compatibility names used by the v3 GUI/settings code.
        self.rounding_mode = "F"
        self.decimal_places = "F"

        self.memory_m = ZERO
        self.memory_gt = ZERO
        self.memory_overflow = False
        self.gt_overflow = False
        self.vat_rate = Decimal("20")
        self.tax_rate = Decimal("10")  # K-mode legacy TAX rate

        self.gt_updated = False
        self.m_updated = False

        # Legacy exchange fields kept so old GUI code does not break.
        self.exchange_rates = {
            "C1": Decimal("1"),
            "C2": Decimal("1350"),
            "C3": Decimal("160"),
            "C4": Decimal("0.95"),
        }
        self.currency_symbols = {"C1": "$", "C2": "₩", "C3": "¥", "C4": "€"}
        self.mode = "M"

        self.reset_state()
        self.last_button = "AC"

    # ------------------------------------------------------------------
    # State
    # ------------------------------------------------------------------
    def reset_state(self):
        self.display_value = ZERO
        self.input_buffer = "0"
        self.is_entering_number = True
        self.entry_started = False
        self.entry_dot_only = False
        self.negative_zero_display = False
        self.memory_plain_zero_display = None
        self.memory_plain_display = None
        self.gt_recall_display = False
        self.entry_dot_suppressed = False

        self.pending_left = None
        self.pending_op = None
        self.operand_entered = False

        self.constant_op = None
        self.constant_val = None
        self.constant_source = None  # 'normal' or 'percent'
        self.new_input_since_constant = False

        self.is_k_active = False
        self.percentage_base = None
        self.last_percent_op = None
        self.last_k_input = None

        self.error = False
        self.error_display_text = None
        self.error_indicator = True
        self.error_source = None
        self.c_stage = 0
        self.equals_indicator = False
        self.gt_indicator = False
        self.gt_stage = 0  # 0 normal, 1 recalled, 2 cleared-but-display-kept
        self.add_left_display_floating = False
        self.c_entry_like = False

        self.vat_stage = None  # None, 'gross', 'net', 'tax'
        self.vat_direction = None
        self.vat_net = None
        self.vat_gross = None
        self.vat_tax = None
        self.vat_indicator = None  # 'VAT+', 'VAT-', 'VAT_TAX', 'VAT_RATE'
        self.vat_setting = False
        self.vat_rate_check = False

        self.last_button = None

    @property
    def stack(self):
        """Compatibility view for the old GUI status line."""
        if self.pending_op is None:
            return []
        return [(self.pending_left, self.pending_op)]

    @stack.setter
    def stack(self, value):
        if value:
            self.pending_left, self.pending_op = value[-1]
        else:
            self.pending_left = None
            self.pending_op = None
            self.operand_entered = False

    @property
    def display_digits(self):
        return self.precision_limit

    @property
    def overflow_limit(self):
        return Decimal(10) ** self.precision_limit

    def set_precision(self, digits):
        # The HS-1210TS itself is 12-digit, but the GUI also offers a
        # 14-digit Non-K variant.  K mode defaults to the 14-digit
        # JS-40B in the GUI; either width can be selected in either mode.
        digits = int(digits)
        if digits not in (12, 14):
            raise ValueError("digits must be 12 or 14")
        self.precision_limit = digits

    def set_decimal_selector(self, selector):
        self.decimal_selector = str(selector)
        self.decimal_places = self.decimal_selector

    def set_rounding_selector(self, selector):
        self.rounding_selector = str(selector)

    # ------------------------------------------------------------------
    # Formatting
    # ------------------------------------------------------------------
    def _rounding(self):
        if self.rounding_selector == "UP":
            return ROUND_UP
        if self.rounding_selector == "DOWN":
            return ROUND_DOWN
        return ROUND_HALF_UP

    def _register_value(self, value, quantize=True):
        """Store a Non-K value the way the selected-width register holds it.

        Verified in F mode: 2 / 3 stores 0.66666666666, so multiplying
        by 3 gives 1.99999999998 rather than 2.  Fixed decimal and ADD
        positions quantize stored results to the selected places with
        the rounding switch.  Operands are not quantized: at decimal 0,
        1.5 x 100 gives 150, not 200.  K mode keeps legacy precision.
        """
        if value is None:
            return value
        if self.calc_mode == "K":
            if not isinstance(value, Decimal):
                value = Decimal(str(value))
            if value.is_nan() or value.is_infinite():
                return value
            # App-verified: fixed decimal positions quantize the stored
            # result, not only its display.  Thus at decimal 2,
            # 1 / 3 = x 3 = gives 0.99, not 1.00.
            try:
                if quantize and self.decimal_selector in ("4", "3", "2", "1", "0"):
                    places = int(self.decimal_selector)
                    quantum = Decimal("1").scaleb(-places)
                    value = value.quantize(quantum, rounding=self._rounding())
                elif quantize and self.decimal_selector == "+":
                    value = value.quantize(Decimal("0.01"), rounding=self._rounding())
            except InvalidOperation:
                pass
            # Presumed physical behaviour, held against the app: the
            # app shows exponent E-12/E-13 for tiny results, but a
            # desktop JS-40B is expected to underflow to 0 instead.
            if value != 0 and abs(value) < Decimal("1").scaleb(
                -(self.precision_limit - 1)
            ):
                return ZERO
            return value
        if self.calc_mode != "NON_K":
            return value
        if not isinstance(value, Decimal):
            value = Decimal(str(value))
        if value.is_nan() or value.is_infinite():
            return value
        try:
            if quantize and self.decimal_selector in ("4", "3", "2", "1", "0"):
                places = int(self.decimal_selector)
                quantum = Decimal("1").scaleb(-places)
                value = value.quantize(quantum, rounding=self._rounding())
            elif quantize and self.decimal_selector == "+":
                value = value.quantize(Decimal("0.01"), rounding=self._rounding())
        except InvalidOperation:
            pass
        integer_digits = 1 if abs(value) < 1 else value.adjusted() + 1
        allowed_fraction = max(0, self.precision_limit - integer_digits)
        quantum = Decimal("1").scaleb(-allowed_fraction)
        try:
            return value.quantize(quantum, rounding=ROUND_DOWN)
        except InvalidOperation:
            return value

    def _truncate_significant(self, value, digits):
        """Truncate toward zero to the given significant digits."""
        if value == 0:
            return ZERO
        quantum = Decimal("1").scaleb(value.adjusted() - digits + 1)
        return value.quantize(quantum, rounding=ROUND_DOWN)

    def _round_significant(self, value, digits):
        """Round toward nearest, ties away from zero, to significant digits."""
        if value == 0:
            return ZERO
        quantum = Decimal("1").scaleb(value.adjusted() - digits + 1)
        return value.quantize(quantum, rounding=ROUND_HALF_UP)

    def _truncate_to_display_digits(self, text):
        """Keep at most the selected number of digit characters."""
        sign = ""
        if text.startswith("-"):
            sign, text = "-", text[1:]
        if "." in text:
            integer, fraction = text.split(".", 1)
        else:
            integer, fraction = text, ""
        allowed_fraction = max(0, self.precision_limit - len(integer))
        fraction = fraction[:allowed_fraction]
        return f"{sign}{integer}.{fraction}"

    def format_number(self, number):
        if number is None:
            number = ZERO
        if not isinstance(number, Decimal):
            number = Decimal(str(number))
        if number.is_nan():
            return "0."

        # Fixed decimal-place positions use the rounding switch.
        if self.decimal_selector in ("4", "3", "2", "1", "0"):
            places = int(self.decimal_selector)
            quantum = Decimal("1") if places == 0 else Decimal("1." + "0" * places)
            try:
                quantized = number.quantize(quantum, rounding=self._rounding())
            except InvalidOperation:
                quantized = number
            text = format(quantized, "f")
            if places == 0 and "." not in text:
                text += "."
            return self._truncate_to_display_digits(text)

        if self.decimal_selector == "+":
            # ADD mode results are shown to two decimal places.
            try:
                quantized = number.quantize(Decimal("1.00"), rounding=self._rounding())
            except InvalidOperation:
                quantized = number
            return self._truncate_to_display_digits(format(quantized, "f"))

        # F mode: trim trailing zeroes, but keep the decimal point.
        text = format(number, "f")
        if "." in text:
            text = text.rstrip("0")
            if text.endswith("."):
                pass
            elif "." not in text:
                text += "."
        else:
            text += "."
        if text in ("-0.", "-0") and self.calc_mode != "K":
            text = "0."
        return self._truncate_to_display_digits(text)

    def _entry_display_text(self):
        text = self.input_buffer or "0"
        # App-verified K entry: . displays 0., then 5 displays 0.5.
        if "." not in text:
            if self.entry_dot_suppressed and text != "0":
                return text
            return text + "."
        return text

    def get_display_text(self):
        if self.error and self.error_display_text:
            return self.error_display_text
        if (
            self.memory_plain_zero_display is not None
            and self.display_value == 0
            and not self.is_entering_number
        ):
            return "-0." if self.memory_plain_zero_display < 0 else "0."
        if self.memory_plain_display and not self.is_entering_number:
            text = format(self.display_value, "f")
            if "." in text:
                text = text.rstrip("0").rstrip(".")
            if (
                self.memory_plain_display == "dot"
                or (
                    self.memory_plain_display == "recall"
                    and self.decimal_selector != "2"
                )
            ) and "." not in text:
                text += "."
            if len(text.replace("-", "").replace(".", "")) <= self.precision_limit:
                return text
            return self._truncate_to_display_digits(text)
        if (
            self.negative_zero_display
            and self.display_value == 0
            and not self.is_entering_number
            and self.decimal_selector == "F"
        ):
            return "-0."
        if (
            (
                self.pending_op is not None
                and not self.operand_entered
                and self.add_left_display_floating
            )
            or self.vat_stage == "original"
        ) and not self.is_entering_number:
            text = format(self.display_value, "f")
            if "." in text:
                text = text.rstrip("0")
            else:
                text += "."
            if text in ("-0.", "-0"):
                # App-verified: entry -0. + shows 0. in F, but -0.
                # at a fixed decimal position.
                text = "-0." if self.calc_mode == "K" and self.decimal_selector != "F" else "0."
            return self._truncate_to_display_digits(text)
        if self.is_entering_number and self.entry_started:
            return self._entry_display_text()
        if self.is_entering_number and not self.entry_started:
            return "0."
        return self.format_number(self.display_value)

    def get_indicators(self):
        indicators = []
        if self.calc_mode != "K" and self.error and self.error_indicator:
            indicators.append("E")
        memory_indicator = None
        if self.memory_overflow and self.calc_mode != "K":
            memory_indicator = "M 깜빡임"
        elif self.memory_m != 0:
            memory_indicator = "M"
        gt_indicator = None
        if self.gt_overflow and self.calc_mode != "K":
            gt_indicator = "GT 깜빡임"
        elif self.gt_indicator:
            gt_indicator = "GT"
        ordered = (
            (gt_indicator, memory_indicator)
            if self.calc_mode == "K"
            else (memory_indicator, gt_indicator)
        )
        indicators.extend(x for x in ordered if x)
        if self.calc_mode == "K" and self.error and self.error_indicator:
            indicators.append("E")
        if self.equals_indicator:
            indicators.append("=")
        if self.is_k_active:
            indicators.append("K")
            if self.constant_op:
                indicators.append(self.constant_op)
        elif self.pending_op:
            indicators.append(self.pending_op)
        if self.vat_setting:
            indicators.append("VAT % 깜빡임")
        elif self.vat_rate_check:
            indicators.append("VAT %")
        elif self.vat_indicator == "VAT_TAX":
            indicators.append("VAT금액")
        elif self.vat_indicator:
            indicators.append(self.vat_indicator)
        return indicators

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _set_error(self, display_value=ZERO, display_text=None, source=None):
        self.error = True
        self.error_source = source
        # App-verified K percent error: display E. with no [E] indicator.
        # Overflow passes explicit scaled text and keeps [E].
        self.error_indicator = display_text is not None or self.calc_mode != "K"
        if self.calc_mode == "K" and display_text is None:
            display_text = "E."
        self.error_display_text = display_text
        self.display_value = display_value
        self.is_entering_number = False
        self.entry_started = False
        self.equals_indicator = False
        self.add_left_display_floating = False
        self.c_entry_like = False
        self.vat_indicator = None
        self.vat_stage = None

    def _check_overflow(self, value, source=None):
        if value is None or value.is_nan():
            self._set_error(ZERO, source=source)
            return True
        if abs(value) >= self.overflow_limit:
            scaled = value / self.overflow_limit
            # Overflow keeps all display digits: at 12 digits it shows
            # 1.00000000000, not 1; at 14 digits, 1.0000000000000.
            quantum = Decimal("1").scaleb(-(self.precision_limit - 1))
            text = format(scaled.quantize(quantum, rounding=ROUND_DOWN), "f")
            self._set_error(scaled, display_text=text, source=source)
            return True
        return False

    def _perform_op(self, a, op, b):
        if op == "+":
            return a + b
        if op == "-":
            return a - b
        if op == "×":
            return a * b
        if op == "÷":
            if b == 0:
                return None
            return a / b
        return b

    def _clear_vat_cycle(self):
        self.vat_stage = None
        self.vat_direction = None
        self.vat_net = None
        self.vat_gross = None
        self.vat_tax = None
        self.vat_indicator = None
        self.vat_rate_check = False

    def _clear_constant(self):
        self.constant_op = None
        self.constant_val = None
        self.constant_source = None
        self.new_input_since_constant = False
        self.is_k_active = False

    def _touch(self, button):
        self.last_button = button
        if button != ".":
            self.entry_dot_only = False
        if button not in ("+/-", "+", "-", "×", "÷", "M+", "M-"):
            # App-verified: result -0. keeps its sign through an
            # operator press, e.g. -0. + displays -0. with [+].
            self.negative_zero_display = False
        if button not in ("M+", "M-", "MR", "MC"):
            self.memory_plain_zero_display = None
        if button in ("+/-", "+", "-", "×", "÷") and self.memory_plain_display == "recall":
            self.memory_plain_display = "dot"
        elif button not in ("MR", "MC", "M+", "M-", "+/-", "+", "-", "×", "÷"):
            self.memory_plain_display = None
        if self.calc_mode == "K" and self.gt_recall_display:
            if button in ("+/-", "+", "-", "×", "÷", "MC"):
                # App-verified at decimal 2: GT displays 8.00, but
                # GT +/- , GT + and GT MC display 8. / -8.
                self.memory_plain_display = "dot"
            if button != "GT":
                self.gt_recall_display = False
        if button != "▶" and not button.isdigit():
            self.entry_dot_suppressed = False
        if button not in ("C",):
            self.c_stage = 0

    def _add_mode_value(self, value, op):
        """Convert an integer entry to yen/sen style value in ADD mode."""
        if (
            self.decimal_selector == "+"
            and op in ("+", "-")
            and self.is_entering_number
            and "." not in self.input_buffer
        ):
            return value / HUNDRED
        return value

    def _resolve_pending(self, add_to_gt=False, quantize_result=True):
        """Resolve pending_left pending_op display_value.

        Returns True on success.  Sets the normal constant from the
        operation that was just resolved.
        """
        if self.pending_op is None:
            return True
        left = self.pending_left
        op = self.pending_op
        operand = self._register_value(
            self._add_mode_value(self.display_value, op), quantize=False
        )
        result = self._perform_op(left, op, operand)
        self.pending_left = None
        self.pending_op = None
        self.operand_entered = False
        if result is None:
            self._set_error(ZERO)
            if add_to_gt and self.calc_mode == "K":
                self.gt_indicator = True
            return False
        if self._check_overflow(result):
            if add_to_gt and self.calc_mode == "K":
                self.gt_indicator = True
            return False
        result = self._register_value(result, quantize=quantize_result)
        if (
            self.calc_mode == "K"
            and self.decimal_selector != "F"
            and result == 0
            and result.is_signed()
        ):
            # App-verified at decimal 2: -0.00 x 5 = gives 0.00,
            # unlike F where -0. x 5 = gives -0.
            result = abs(result)
        self.display_value = result
        self.negative_zero_display = bool(
            self.calc_mode == "K" and result == 0 and result.is_signed()
        )
        self.add_left_display_floating = False
        self.c_entry_like = False
        if self.calc_mode == "K":
            # App-verified: an ordinary K-mode operation does not leave
            # a Non-K style constant behind.  5 + 3 = = stays 8 and a
            # following 10 = stays 10.  Constants require K activation.
            self.constant_op = None
            self.constant_val = None
            self.constant_source = None
        else:
            self.constant_op = op
            self.constant_val = self._register_value(
                left if op == "×" else operand, quantize=False
            )
            self.constant_source = "normal"
        self.new_input_since_constant = False
        self.is_entering_number = False
        self.entry_started = False
        if add_to_gt:
            self._accumulate_gt(result)
        return True

    def _accumulate_gt(self, value):
        self.memory_gt = self._register_value(self.memory_gt + value)
        self.gt_updated = True
        # App-verified K: accumulating 0 still leaves [GT] shown.
        self.gt_indicator = True if self.calc_mode == "K" else self.memory_gt != 0
        self.gt_stage = 0
        if self.calc_mode == "K":
            # App-verified: GT overflow does not error at equals; it
            # appears when GT is recalled.
            self.gt_overflow = abs(self.memory_gt) >= self.overflow_limit
            return True
        if self._check_overflow(self.memory_gt):
            # Verified: 999999999999 + 0 = 1 + 0 = shows blinking
            # [GT] with E 1.00000000000 at the second equals.
            self.gt_overflow = True
            return False
        self.gt_overflow = False
        return True

    def _finish_equals(self, result, normalize_signed_zero=False):
        if result is None:
            self._set_error(ZERO)
            if self.calc_mode == "K":
                self.gt_indicator = True
            return False
        if self._check_overflow(result):
            if self.calc_mode == "K":
                self.gt_indicator = True
            return False
        result = self._register_value(result)
        if (
            normalize_signed_zero
            and self.calc_mode == "K"
            and self.decimal_selector != "F"
            and result == 0
            and result.is_signed()
        ):
            result = abs(result)
        self.display_value = result
        self.negative_zero_display = bool(
            self.calc_mode == "K" and result == 0 and result.is_signed()
        )
        self.add_left_display_floating = False
        self.c_entry_like = False
        self.is_entering_number = False
        self.entry_started = False
        self.operand_entered = False
        # The K app shows no [=] indicator; Non-K does.
        self.equals_indicator = self.calc_mode != "K"
        self._accumulate_gt(result)
        self._touch("=")
        return True

    # ------------------------------------------------------------------
    # Digit entry
    # ------------------------------------------------------------------
    def input_digit(self, digit):
        if self.error:
            return

        if self.vat_rate_check:
            self.vat_rate_check = False
            self.vat_indicator = None
            self.is_entering_number = False
            self.entry_started = False

        starting_new_entry = False
        if not self.is_entering_number:
            starting_new_entry = True
            self.is_entering_number = True
            self.entry_started = False
            self.input_buffer = "0"
            self.equals_indicator = False
            self.gt_stage = 0
            self._clear_vat_cycle()
            if self.pending_op is not None:
                self.operand_entered = True
            elif self.constant_op is not None:
                self.new_input_since_constant = True
        elif not self.entry_started:
            starting_new_entry = True
            if self.pending_op is not None:
                self.operand_entered = True
            elif self.constant_op is not None and self.last_button in ("=", "%", "M+", "M-", "MR", "GT", "C"):
                self.new_input_since_constant = True

        if digit == ".":
            if "." in self.input_buffer and self.entry_started:
                return
            if not self.entry_started:
                self.input_buffer = "0."
                self.entry_started = True
                self.entry_dot_only = self.calc_mode == "K"
            elif "." not in self.input_buffer:
                self.input_buffer += "."
            self.display_value = Decimal(self.input_buffer)
            self.entry_dot_suppressed = False
            self._touch(".")
            return

        if not digit.isdigit():
            return

        if not self.entry_started:
            self.input_buffer = digit
            self.entry_started = True
        elif self.input_buffer in ("0", "-0"):
            sign = "-" if self.input_buffer.startswith("-") else ""
            self.input_buffer = sign + digit
        else:
            digit_count = sum(ch.isdigit() for ch in self.input_buffer)
            if digit_count >= self.precision_limit:
                return
            self.input_buffer += digit

        self.display_value = Decimal(self.input_buffer)
        if self.pending_op is not None:
            self.operand_entered = True
        self._touch(digit)

    # ------------------------------------------------------------------
    # Operators and equals
    # ------------------------------------------------------------------
    def set_operator(self, op):
        if self.error or self.vat_setting:
            return
        self.vat_rate_check = False

        if self.calc_mode == "K" and self.last_button == op and self.pending_op == op:
            self.is_k_active = True
            self.constant_op = op
            self.constant_val = self.pending_left
            self.pending_left = None
            self.pending_op = None
            self.operand_entered = False
            self.is_entering_number = False
            self._touch(op)
            return

        if (
            self.calc_mode == "K"
            and self.is_k_active
            and op == self.constant_op
            and self.last_button == op
        ):
            # App-verified: a third identical operator cancels K and
            # returns to an ordinary pending operation (5 + + +).
            self._clear_constant()
            self.pending_left = self.display_value
            self.pending_op = op
            self.operand_entered = False
            self.is_entering_number = False
            self.entry_started = False
            self.equals_indicator = False
            self.gt_stage = 0
            self.c_entry_like = False
            self._clear_vat_cycle()
            self._touch(op)
            return

        if self.calc_mode == "K" and self.is_k_active and self.is_entering_number:
            # App-verified: 5 + + 3 + first applies K (3 + 5 = 8),
            # without GT accumulation, then starts an ordinary 8 + chain.
            result = self._perform_op(
                self.display_value, self.constant_op, self.constant_val
            )
            if self.constant_op == "×":
                result = self.constant_val * self.display_value
            if result is None:
                self._set_error(ZERO)
                return
            if self._check_overflow(result):
                return
            result = self._register_value(result, quantize=False)
            self.display_value = result
            # App-verified at decimal 1: applying K with an operator
            # displays 2.48 / 1.5376, so this intermediate is plain.
            self.memory_plain_display = "dot"
            self._clear_constant()
            self.pending_left = result
            self.pending_op = op
            self.operand_entered = False
            self.is_entering_number = False
            self.entry_started = False
            self.equals_indicator = False
            self.gt_stage = 0
            self.c_entry_like = False
            self._clear_vat_cycle()
            self._touch(op)
            return

        if self.calc_mode == "K" and self.is_k_active and op != self.constant_op:
            # App-verified: 5 + + - cancels K and starts 5 - instead.
            self._clear_constant()
            self.pending_left = self.display_value
            self.pending_op = op
            self.operand_entered = False
            self.is_entering_number = False
            self.entry_started = False
            self.equals_indicator = False
            self.gt_stage = 0
            self.c_entry_like = False
            self._clear_vat_cycle()
            self._touch(op)
            return

        if self.pending_op is not None and self.operand_entered:
            if not self._resolve_pending(
                add_to_gt=False, quantize_result=self.calc_mode != "K"
            ):
                return
            if self.calc_mode == "K":
                # App-verified at decimal 1: 1.24 + 1.24 + displays
                # [+] 2.48; chain intermediates are not quantized.
                self.memory_plain_display = "dot"
            self.add_left_display_floating = False
        elif self.pending_op is not None and not self.operand_entered:
            # Operator correction: replace only the operator.
            self.pending_op = op
            self.equals_indicator = False
            self.c_entry_like = False
            self._clear_vat_cycle()
            self._touch(op)
            return
        else:
            # A fresh entry followed by an operator starts a new chain.
            if self.new_input_since_constant:
                self._clear_constant()
            self.add_left_display_floating = (
                self.is_entering_number and self.entry_started
            )
            self.display_value = self._add_mode_value(self.display_value, op)

        self.c_entry_like = False
        self.pending_left = self.display_value
        self.pending_op = op
        self.operand_entered = False
        self.is_entering_number = False
        self.entry_started = False
        self.equals_indicator = False
        self.gt_stage = 0
        self._clear_vat_cycle()
        self._touch(op)

    def equals(self):
        if self.error or self.vat_setting:
            return
        self.vat_rate_check = False
        self._clear_vat_cycle()

        if self.calc_mode == "K" and self.is_k_active:
            result = self._perform_op(self.display_value, self.constant_op, self.constant_val)
            if self.constant_op == "×":
                result = self.constant_val * self.display_value
            self._finish_equals(result, normalize_signed_zero=True)
            return

        if self.pending_op is not None:
            if self.operand_entered:
                if self._resolve_pending(add_to_gt=True):
                    self.equals_indicator = self.calc_mode != "K" and not self.error
                    self._touch("=")
                return

            # Operator pressed, then equals with no operand.
            display = self.pending_left
            k = self.constant_val if self.constant_val is not None else ZERO
            op = self.pending_op
            self.pending_left = None
            self.pending_op = None
            if op == "+":
                result = display + k
                self.constant_op = "+"
                self.constant_val = k
            elif op == "-":
                result = k - display
                self.constant_op = "-"
                self.constant_val = k
            elif op == "×":
                result = display * display
                self.constant_op = "×"
                self.constant_val = display
            elif op == "÷":
                if display == 0:
                    self._set_error(ZERO)
                    return
                result = Decimal("1") / display
                self.constant_op = "÷"
                self.constant_val = display
            else:
                result = display
            self.constant_source = "normal"
            self.new_input_since_constant = False
            self._finish_equals(result)
            return

        if self.constant_op is not None:
            display = self.display_value
            k = self.constant_val
            add_converted = False
            if (
                self.decimal_selector == "+"
                and self.new_input_since_constant
                and self.is_entering_number
                and self.entry_started
                and "." not in self.input_buffer
                and self.constant_op in ("+", "-")
            ):
                display = display / HUNDRED
                add_converted = True
            if (
                self.constant_source == "percent"
                and self.constant_op == "-"
                and self.new_input_since_constant
                and not add_converted
            ):
                # Verified HS-1210TS asymmetry:
                # 200 - 10% then 20 = gives 160, not 20 - 200.
                result = k - (k * display / HUNDRED)
                self.constant_source = "normal"
            else:
                result = self._perform_op(display, self.constant_op, k)
            self.new_input_since_constant = False
            self._finish_equals(result)
            return

        # Simple equals: display is accumulated into GT.  In ADD mode a
        # fresh integer entry is converted first: 123 = gives 1.23,
        # while 123. = gives 123.00.
        display = self.display_value
        if (
            self.decimal_selector == "+"
            and self.is_entering_number
            and self.entry_started
            and "." not in self.input_buffer
        ):
            display = display / HUNDRED
        self._finish_equals(display)

    # ------------------------------------------------------------------
    # Percent
    # ------------------------------------------------------------------
    def percent(self):
        if self.error or self.vat_setting:
            return
        self.vat_rate_check = False

        if self.calc_mode == "K":
            self._percent_k()
            return

        if self.pending_op is not None and self.operand_entered:
            a = self.pending_left
            op = self.pending_op
            b = self.display_value
            if op == "+":
                result = a + (a * b / HUNDRED)
                k = a
            elif op == "-":
                result = a - (a * b / HUNDRED)
                k = a
            elif op == "×":
                result = a * b / HUNDRED
                k = a
            elif op == "÷":
                if b == 0:
                    self.pending_left = None
                    self.pending_op = None
                    self.operand_entered = False
                    self._set_error(ZERO)
                    self._touch("%")
                    return
                result = a / (b / HUNDRED)
                k = b
            else:
                return
            self.pending_left = None
            self.pending_op = None
            self.operand_entered = False
            if self._check_overflow(result):
                return
            self.display_value = self._register_value(result)
            self.add_left_display_floating = False
            self.c_entry_like = False
            self.constant_op = op
            self.constant_val = self._register_value(k, quantize=False)
            self.constant_source = "percent"
            self.new_input_since_constant = False
            self.is_entering_number = False
            self.entry_started = False
            self.equals_indicator = False
            self._clear_vat_cycle()
            self._touch("%")
            return

        if self.constant_op is not None and self.new_input_since_constant:
            k = self.constant_val
            op = self.constant_op
            b = self.display_value
            if op == "+":
                result = k + (k * b / HUNDRED)
            elif op == "-":
                result = k - (k * b / HUNDRED)
            elif op == "×":
                result = k * b / HUNDRED
            elif op == "÷":
                if k == 0:
                    self._set_error(ZERO)
                    self._touch("%")
                    return
                result = b / (k / HUNDRED)
            else:
                return
            if self._check_overflow(result):
                return
            self.display_value = self._register_value(result)
            self.add_left_display_floating = False
            self.c_entry_like = False
            self.constant_source = "percent"
            self.new_input_since_constant = False
            self.is_entering_number = False
            self.entry_started = False
            self.equals_indicator = False
            self._clear_vat_cycle()
            self._touch("%")
            return

        # No pending operand and no fresh input against a constant:
        # percent is a no-op on the HS-1210TS.
        self._touch("%")

    def _percent_k(self):
        # App-verified formulas use a op b, where:
        # - ordinary pending operation: a=left operand, b=display
        # - K operation: a=display operand, b=constant
        # - pending operation with no entered operand: b is still the
        #   display, so 200 + % evaluates 200 + 200%.
        if self.is_k_active:
            a = self.display_value
            op = self.constant_op
            b = self.constant_val
        elif self.pending_op is not None:
            a = self.pending_left
            op = self.pending_op
            b = self.display_value
            self.pending_left = None
            self.pending_op = None
            self.operand_entered = False
        else:
            # Standalone percent leaves the display unchanged and
            # accumulates it into GT: 50 % -> [GT] 50.
            self._accumulate_gt(self.display_value)
            self.is_entering_number = False
            self.entry_started = False
            self._touch("%")
            return

        if op == "×":
            result = a * b / HUNDRED
            self.percentage_base = a
        elif op == "÷":
            result = None if b == 0 else (a / b) * HUNDRED
        elif op == "+":
            result = None if b == 100 else a / (1 - b / HUNDRED)
            self.percentage_base = None if result is None else result - a
            if not self.is_k_active:
                self.constant_val = a
        elif op == "-":
            result = None if b == 0 else (a - b) / b * HUNDRED
        else:
            result = b
        self.last_percent_op = op
        if result is None:
            self._set_error(ZERO)
            self.gt_indicator = True
        elif self._check_overflow(result):
            self.gt_indicator = True
        else:
            # App-verified: 5 / (1 - 5/100) displays 5.26315789474,
            # rounded to 12 significant digits rather than truncated.
            result = self._register_value(
                self._round_significant(result, self.precision_limit)
            )
            self.display_value = result
            self._accumulate_gt(result)
        self.is_entering_number = False
        self.entry_started = False
        self._touch("%")

    # ------------------------------------------------------------------
    # Clear
    # ------------------------------------------------------------------
    def clear(self):
        if self.vat_setting:
            self.vat_setting = False
            self.vat_indicator = None
            self.display_value = ZERO
            self.input_buffer = "0"
            self.is_entering_number = True
            self.entry_started = False
            self.last_button = "C"
            return

        if self.error:
            self.error = False
            self.error_display_text = None
            self.pending_left = None
            self.pending_op = None
            self.operand_entered = False
            self._clear_constant()
            self._clear_vat_cycle()
            self.display_value = ZERO
            self.input_buffer = "0"
            self.is_entering_number = True
            self.entry_started = False
            self.equals_indicator = False
            self.add_left_display_floating = False
            self.c_entry_like = False
            if self.calc_mode == "K":
                if self.error_source in ("memory_recall", "gt_recall"):
                    # App-verified: C after GT-recall overflow keeps
                    # [GT] and the overflowed total.
                    self.gt_indicator = self.memory_gt != 0 or self.gt_indicator
                else:
                    # App-verified: C after other errors clears the
                    # GT total, not only its indicator.
                    self.memory_gt = ZERO
                    self.gt_overflow = False
                    self.gt_indicator = False
            self.error_source = None
            self.c_stage = 1
            self.last_button = "C"
            return

        # App-verified K behaviour: C clears only the current entry.
        # Even a second C preserves the pending operation, so
        # 5 + 3 C C 4 = is 9.
        if self.calc_mode == "K":
            self.display_value = ZERO
            self.input_buffer = "0"
            self.is_entering_number = True
            self.entry_started = False
            if self.pending_op is not None:
                self.operand_entered = False
            self.equals_indicator = False
            self.add_left_display_floating = False
            self.c_entry_like = False
            self._clear_vat_cycle()
            self.c_stage = 1
            self.last_button = "C"
            return

        # Entering an operand, or an entry-like value produced by
        # backspace/sqrt/VAT/MR/GT: first C clears only that value and
        # preserves any pending operation or constant.
        if self.c_stage == 0 and (
            (self.is_entering_number and self.entry_started) or self.c_entry_like
        ):
            self.display_value = ZERO
            self.input_buffer = "0"
            self.is_entering_number = True
            self.entry_started = False
            if self.pending_op is not None:
                self.operand_entered = False
            self.equals_indicator = False
            self.add_left_display_floating = False
            self.c_entry_like = False
            self._clear_vat_cycle()
            self.c_stage = 1
            self.last_button = "C"
            return

        # Second C, operator-only C, result/percent/sign/memory C:
        # clear pending operation and constant as well.
        self.pending_left = None
        self.pending_op = None
        self.operand_entered = False
        self._clear_constant()
        self._clear_vat_cycle()
        self.display_value = ZERO
        self.input_buffer = "0"
        self.is_entering_number = True
        self.entry_started = False
        self.equals_indicator = False
        self.add_left_display_floating = False
        self.c_entry_like = False
        self.gt_stage = 0
        self.c_stage = 2
        self.last_button = "C"

    def all_clear(self):
        mode = self.calc_mode
        decimal_selector = self.decimal_selector
        rounding_selector = self.rounding_selector
        vat_rate = self.vat_rate
        tax_rate = self.tax_rate
        memory_m = self.memory_m
        memory_overflow = self.memory_overflow
        self.reset_state()
        self.calc_mode = mode
        self.decimal_selector = decimal_selector
        self.decimal_places = decimal_selector
        self.rounding_selector = rounding_selector
        self.vat_rate = vat_rate
        self.tax_rate = tax_rate
        if mode == "K":
            # App-verified: AC does not clear M; MC is required.
            self.memory_m = memory_m
            self.memory_overflow = memory_overflow
        else:
            self.memory_m = ZERO
            self.memory_overflow = False
        self.memory_gt = ZERO
        self.gt_overflow = False
        self.gt_indicator = False
        self.last_button = "AC"

    # ------------------------------------------------------------------
    # Memory and GT
    # ------------------------------------------------------------------
    def _memory_add(self, sign):
        if self.error or self.vat_setting:
            return
        self.vat_rate_check = False
        had_pending = self.pending_op is not None
        if self.calc_mode == "K" and self.is_k_active:
            result = self._perform_op(
                self.display_value, self.constant_op, self.constant_val
            )
            if self.constant_op == "×":
                result = self.constant_val * self.display_value
            if result is None:
                self._set_error(ZERO)
                return
            if self._check_overflow(result):
                return
            self.display_value = self._register_value(result, quantize=False)
            # K remains active; the M+/M- result does not enter GT.
        elif had_pending and self.operand_entered:
            if not self._resolve_pending(
                add_to_gt=False, quantize_result=self.calc_mode != "K"
            ):
                return
            self._clear_constant()
        elif had_pending and not self.operand_entered:
            self.pending_left = None
            self.pending_op = None
            self._clear_constant()
        elif self.constant_source != "percent":
            # M+/M- terminates a normal constant.  A percent constant is
            # deliberately preserved on the HS-1210TS.
            self._clear_constant()

        # Verified in ADD mode: MC 123 M+ shows [M] 1.23 and MR recalls
        # 1.23, so a fresh integer entry is converted before storage.
        if self.calc_mode == "K":
            # App-verified at decimal 0: 5.5 M+ MR recalls 5.5;
            # a direct entry is not quantized before memory storage.
            self.display_value = self._add_mode_value(self.display_value, "+")
            self.memory_m = self._register_value(
                self.memory_m + sign * self.display_value, quantize=False
            )
        else:
            self.display_value = self._register_value(
                self._add_mode_value(self.display_value, "+")
            )
            self.memory_m = self._register_value(
                self.memory_m + sign * self._register_value(self.display_value)
            )
        self.add_left_display_floating = False
        if self.calc_mode == "K":
            # App-verified: memory overflow does not error at M+; it
            # appears when MR is pressed.
            self.memory_overflow = abs(self.memory_m) >= self.overflow_limit
        elif self._check_overflow(self.memory_m):
            # Verified: MC 999999999999 M+ 1 M+ shows blinking [M]
            # with E 1.00000000000; MR then shows the same.
            self.memory_overflow = True
            self.m_updated = True
            self.c_entry_like = False
            self.gt_stage = 0
            self._clear_vat_cycle()
            self._touch("M+" if sign > 0 else "M-")
            return
        if self.calc_mode != "K":
            self.memory_overflow = False
        if self.calc_mode == "K":
            # App-verified at decimal 2: 5 M+ displays 5., not 5.00.
            self.memory_plain_display = "dot"
        if self.calc_mode == "K" and self.display_value == 0:
            # App-verified at decimal 2: -0.00 M+ displays -0.,
            # without the fixed decimal places.
            self.memory_plain_zero_display = -1 if self.display_value.is_signed() else 1
        self.m_updated = True
        self.is_entering_number = False
        self.entry_started = False
        self.equals_indicator = False
        self.c_entry_like = False
        self.gt_stage = 0
        self._clear_vat_cycle()
        self._touch("M+" if sign > 0 else "M-")

    def m_plus(self):
        self._memory_add(Decimal("1"))

    def m_minus(self):
        self._memory_add(Decimal("-1"))

    def m_recall(self):
        if self.error or self.vat_setting:
            return
        self.vat_rate_check = False
        if self._check_overflow(self.memory_m, source="memory_recall"):
            self.memory_overflow = True
            self._touch("MR")
            return
        self.display_value = self.memory_m
        if self.calc_mode == "K" and self.display_value == 0:
            self.memory_plain_zero_display = 1
        if self.calc_mode == "K":
            # App-verified at decimal 2: MR displays 5, not 5.00.
            self.memory_plain_display = "recall"
        self.is_entering_number = False
        self.entry_started = False
        self.equals_indicator = False
        self.add_left_display_floating = False
        self.c_entry_like = True
        self.gt_stage = 0
        self._clear_vat_cycle()
        if self.pending_op is not None:
            self.operand_entered = True
        elif self.constant_op is not None:
            self.new_input_since_constant = True
        self._touch("MR")

    def m_clear(self):
        if self.vat_setting:
            return
        self.memory_m = ZERO
        self.memory_overflow = False
        self._touch("MC")

    def gt_recall(self):
        if self.error or self.vat_setting:
            return
        self.vat_rate_check = False
        if self.calc_mode == "K":
            # App-verified: pressing GT again recalls the same total and
            # keeps [GT]; it does not clear GT.
            self.gt_stage = 0
        elif self.gt_stage == 1:
            # Second GT clears the GT total/indicator but keeps display.
            self.memory_gt = ZERO
            self.gt_overflow = False
            self.gt_indicator = False
            self.equals_indicator = False
            self.gt_stage = 2
            self._touch("GT")
            return
        if self.gt_stage == 2:
            self._touch("GT")
            return

        if self._check_overflow(self.memory_gt, source="gt_recall"):
            self.gt_overflow = True
            self._touch("GT")
            return
        self.display_value = self.memory_gt
        self.is_entering_number = False
        self.entry_started = False
        self.equals_indicator = False
        self.add_left_display_floating = False
        self.c_entry_like = True
        if self.calc_mode != "K":
            self.gt_indicator = self.memory_gt != 0
        elif self.memory_gt != 0:
            self.gt_indicator = True
        self.gt_stage = 1
        if self.calc_mode == "K":
            self.gt_recall_display = True
        self._clear_vat_cycle()
        if self.pending_op is not None:
            self.operand_entered = True
        elif self.constant_op is not None:
            self.new_input_since_constant = True
        self._touch("GT")

    def gt_clear(self):
        self.memory_gt = ZERO
        self.gt_overflow = False
        self.gt_indicator = False
        self.gt_stage = 0
        self._touch("GTC")

    # ------------------------------------------------------------------
    # VAT / TAX
    # ------------------------------------------------------------------
    def set_tax_rate(self, rate):
        self.tax_rate = Decimal(str(rate))

    def set_vat_rate(self, rate):
        self.vat_rate = Decimal(str(rate))

    def tax_plus(self):
        self.vat_plus()

    def tax_minus(self):
        self.vat_minus()

    def vat_plus(self):
        if self.error:
            return
        if self.calc_mode == "K":
            self.display_value = self.display_value * (1 + self.tax_rate / HUNDRED)
            self.is_entering_number = False
            self._touch("TAX+")
            return

        if self.vat_setting:
            # Verified procedure: AC, VAT+ (set), rate, VAT+ (store).
            # [VAT %] blinks while setting and stops blinking on store.
            if self.entry_started:
                self.vat_rate = Decimal(self.input_buffer)
            self.vat_setting = False
            self.vat_rate_check = True
            self.vat_indicator = "VAT_RATE"
            self.display_value = self.vat_rate
            self.is_entering_number = False
            self.entry_started = False
            self._touch("VAT+")
            return

        if self.last_button == "AC" and self.pending_op is None and self.constant_op is None:
            self.vat_setting = True
            self.vat_rate_check = False
            self.vat_indicator = "VAT_RATE"
            self.display_value = ZERO
            self.input_buffer = "0"
            self.is_entering_number = True
            self.entry_started = False
            self._touch("VAT+")
            return

        self.vat_rate_check = False
        if self.vat_stage == "gross" and self.vat_direction == "+":
            self.display_value = self.vat_tax
            self.vat_stage = "tax"
            self.vat_indicator = "VAT_TAX"
        elif self.vat_stage == "tax" and self.vat_direction == "+":
            self.display_value = self.vat_net
            self.vat_stage = "original"
            self.vat_indicator = None
        else:
            # Verified at decimal 0: 1.5 VAT+ VAT+ VAT+ gives
            # 2., 0., 1.5.  The net input is retained unquantized;
            # gross and tax are quantized separately as results.
            net = self._register_value(self.display_value, quantize=False)
            gross = net * (1 + self.vat_rate / HUNDRED)
            if self._check_overflow(gross):
                return
            self.vat_net = net
            self.vat_gross = self._register_value(gross)
            self.vat_tax = self._register_value(net * self.vat_rate / HUNDRED)
            self.vat_direction = "+"
            self.vat_stage = "gross"
            self.vat_indicator = "VAT+"
            self.display_value = self.vat_gross

        self.is_entering_number = False
        self.entry_started = False
        self.equals_indicator = False
        self.add_left_display_floating = False
        self.c_entry_like = True
        self.gt_stage = 0
        if self.pending_op is not None:
            self.operand_entered = True
        elif self.constant_op is not None:
            self.new_input_since_constant = True
        self._touch("VAT+")

    def vat_minus(self):
        if self.error:
            return
        if self.calc_mode == "K":
            self.display_value = self.display_value / (1 + self.tax_rate / HUNDRED)
            self.is_entering_number = False
            self._touch("TAX-")
            return

        if self.vat_setting:
            self.vat_setting = False
            self.vat_rate_check = True
            self.vat_indicator = "VAT_RATE"
            self.display_value = self.vat_rate
            self.is_entering_number = False
            self.entry_started = False
            self._touch("VAT-")
            return

        if self.last_button == "AC" and self.pending_op is None and self.constant_op is None:
            self.vat_rate_check = True
            self.vat_indicator = "VAT_RATE"
            self.display_value = self.vat_rate
            self.is_entering_number = False
            self.entry_started = False
            self._touch("VAT-")
            return

        self.vat_rate_check = False
        if self.vat_stage == "net" and self.vat_direction == "-":
            self.display_value = self.vat_tax
            self.vat_stage = "tax"
            self.vat_indicator = "VAT_TAX"
        elif self.vat_stage == "tax" and self.vat_direction == "-":
            self.display_value = self.vat_gross
            self.vat_stage = "original"
            self.vat_indicator = None
        else:
            # Verified at decimal 0: 1.5 VAT- VAT- VAT- gives
            # 2., 0., 1.5.  The gross input is retained unquantized;
            # tax is quantized first, then subtracted from that gross,
            # and the resulting net is quantized as a result.
            gross = self._register_value(self.display_value, quantize=False)
            # Verified precision at 12 digits: VAT- first truncates the
            # tax amount to 11 significant digits, then subtracts it.
            # Thus 100 VAT- -> 83.333333334 and 10 VAT- -> 8.3333333334.
            # The 14-digit variant generalizes this to 13 digits.
            tax = self._register_value(
                self._truncate_significant(
                    gross * self.vat_rate / (HUNDRED + self.vat_rate),
                    self.precision_limit - 1,
                )
            )
            self.vat_gross = gross
            self.vat_tax = tax
            self.vat_net = self._register_value(gross - tax)
            self.vat_direction = "-"
            self.vat_stage = "net"
            self.vat_indicator = "VAT-"
            self.display_value = self.vat_net

        self.is_entering_number = False
        self.entry_started = False
        self.equals_indicator = False
        self.add_left_display_floating = False
        self.c_entry_like = True
        self.gt_stage = 0
        if self.pending_op is not None:
            self.operand_entered = True
        elif self.constant_op is not None:
            self.new_input_since_constant = True
        self._touch("VAT-")

    # ------------------------------------------------------------------
    # Editing keys
    # ------------------------------------------------------------------
    def square_root(self):
        if self.error or self.vat_setting:
            return
        self.vat_rate_check = False
        if self.display_value < 0:
            self._set_error(self._register_value(abs(self.display_value).sqrt()))
            self._touch("√")
            return
        self.display_value = self._register_value(
            self.display_value.sqrt(), quantize=self.calc_mode != "K"
        )
        # App-verified at decimal 1: 1.24 + 2 √ = gives 2.7, so a
        # K-mode square root remains unquantized as an operand.
        self.is_entering_number = False
        self.entry_started = False
        self.equals_indicator = False
        self.add_left_display_floating = False
        self.c_entry_like = True
        self.gt_stage = 0
        self._clear_vat_cycle()
        if self.pending_op is not None:
            self.operand_entered = True
        elif self.constant_op is not None:
            self.new_input_since_constant = True
        self._touch("√")

    def change_sign(self):
        if self.error or self.vat_setting:
            return
        if self.display_value == 0 and self.calc_mode == "K":
            # App-verified: . +/- displays -0., then 5 gives -0.5.
            # A zero result also toggles to -0.; the next digit starts
            # a fresh positive entry.
            if self.is_entering_number and self.entry_started:
                if self.input_buffer.startswith("-"):
                    self.input_buffer = self.input_buffer[1:]
                else:
                    self.input_buffer = "-" + self.input_buffer
                self.display_value = Decimal(self.input_buffer)
            else:
                self.display_value = self.display_value.copy_negate()
                self.negative_zero_display = self.display_value.is_signed()
            self.equals_indicator = False
            self.c_entry_like = False
            self.gt_stage = 0
            self._clear_vat_cycle()
            self._touch("+/-")
            return
        if self.display_value == 0:
            self._touch("+/-")
            return
        self.vat_rate_check = False

        if self.pending_op is not None and not self.operand_entered:
            if self.calc_mode == "K":
                # App-verified: 7 + +/- displays -7, but the pending
                # left operand stays 7, so 5 = gives 12.  Only the
                # display register changes sign.
                self.display_value = -self.display_value
            else:
                # HS-1210TS-verified: 5 + +/- displays -5 and the
                # pending left operand itself becomes -5.
                self.pending_left = -self.pending_left
                self.display_value = self.pending_left
        elif self.is_entering_number and self.entry_started:
            if self.input_buffer.startswith("-"):
                self.input_buffer = self.input_buffer[1:]
            else:
                self.input_buffer = "-" + self.input_buffer
            self.display_value = Decimal(self.input_buffer)
        else:
            self.display_value = -self.display_value

        self.equals_indicator = False
        self.c_entry_like = False
        self.gt_stage = 0
        self._clear_vat_cycle()
        self._touch("+/-")

    def backspace(self):
        if self.error or self.vat_setting:
            return
        self.vat_rate_check = False

        if self.pending_op is not None and not self.operand_entered:
            self._touch("▶")
            return

        if self.is_entering_number and self.entry_started:
            text = self.input_buffer
            # Verified: 1. -> 0. -> 0.
            if len(text) == 2 and text[1] == "." and text[0].isdigit():
                text = "0."
            elif text == "0.":
                text = "0."
            elif text == "-0.":
                # App-verified: -0. backspaces to 0., and the decimal
                # point state is gone: a following 5 displays as 5.
                text = "0"
                self.entry_dot_suppressed = True
            elif len(text) == 3 and text[0] == "-" and text[2] == ".":
                # App-verified: -1. backspaces to 0., not -0.
                text = "0."
            else:
                text = text[:-1]
                if text in ("", "-"):
                    text = "0"
            self.input_buffer = text
            self.display_value = Decimal(text)
            self.entry_started = True
        else:
            # Result/percent/operand values are editable.
            text = format(self.display_value, "f")
            if "." in text:
                text = text.rstrip("0").rstrip(".")
            if len(text) <= 1 or (len(text) == 2 and text.startswith("-")):
                text = "0"
            else:
                text = text[:-1]
                if text in ("", "-", ".", "-."):
                    text = "0"
            self.input_buffer = text
            self.display_value = Decimal(text)
            self.is_entering_number = True
            self.entry_started = True
            if self.pending_op is not None:
                self.operand_entered = True

        self.equals_indicator = False
        self.add_left_display_floating = False
        self.c_entry_like = True
        self.gt_stage = 0
        self._clear_vat_cycle()
        if self.pending_op is None and self.constant_op is not None:
            self.new_input_since_constant = True
        self._touch("▶")


# Backwards-compatible alias for code that imported the v3 name.
CalculatorEngineV3 = CalculatorEngineV4

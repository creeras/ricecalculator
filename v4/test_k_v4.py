from calculator_engine_v4 import CalculatorEngineV4


def press(engine, token):
    if token == "AC":
        engine.all_clear()
    elif token == "C":
        engine.clear()
    elif token == "=":
        engine.equals()
    elif token in ("+", "-", "×", "÷"):
        engine.set_operator(token)
    elif token == "%":
        engine.percent()
    elif token == "√":
        engine.square_root()
    elif token == "▶":
        engine.backspace()
    elif token == "+/-":
        engine.change_sign()
    elif token == "M+":
        engine.m_plus()
    elif token == "M-":
        engine.m_minus()
    elif token == "MR":
        engine.m_recall()
    elif token == "MC":
        engine.m_clear()
    elif token == "GT":
        engine.gt_recall()
    else:
        for ch in token:
            engine.input_digit(ch)
    return engine.get_display_text()


def check(sequence, expected, decimal="F", rounding="5/4"):
    """expected: list of (display, indicators) after each token."""
    engine = CalculatorEngineV4()
    engine.calc_mode = "K"
    engine.set_precision(12)
    engine.set_decimal_selector(decimal)
    engine.set_rounding_selector(rounding)
    engine.all_clear()
    actual = []
    for token in sequence.split():
        actual.append((press(engine, token), engine.get_indicators()))
    assert actual == expected, f"{sequence}\n expected {expected}\n actual   {actual}"



def check_final(sequence, expected, decimal="F", rounding="5/4", precision=12):
    engine = CalculatorEngineV4()
    engine.calc_mode = "K"
    engine.set_precision(precision)
    engine.set_decimal_selector(decimal)
    engine.set_rounding_selector(rounding)
    engine.all_clear()
    actual = None
    for token in sequence.split():
        actual = (press(engine, token), engine.get_indicators())
    assert actual == expected, f"{sequence}\n expected {expected}\n actual   {actual}"


# App-verified entry display and width at 12 digits.
check("AC . 5", [("0.", []), ("0.", []), ("0.5", [])])
check("AC 1234567890123", [("0.", []), ("123456789012.", [])])

# K activation with +: constant is the left operand, [=] is not shown.
check(
    "AC 5 + + 3 = 10 =",
    [
        ("0.", []),
        ("5.", []),
        ("5.", ["+"]),
        ("5.", ["K", "+"]),
        ("3.", ["K", "+"]),
        ("8.", ["GT", "K", "+"]),
        ("10.", ["GT", "K", "+"]),
        ("15.", ["GT", "K", "+"]),
    ],
)

# Without K activation there is no ordinary constant.
check(
    "AC 5 + 3 = = 10 =",
    [
        ("0.", []),
        ("5.", []),
        ("5.", ["+"]),
        ("3.", ["+"]),
        ("8.", ["GT"]),
        ("8.", ["GT"]),
        ("10.", ["GT"]),
        ("10.", ["GT"]),
    ],
)

check(
    "AC MC . 5 ▶ 5",
    [("0.", []), ("0.", []), ("0.", []), ("0.5", []), ("0.", []), ("0.5", [])],
)
check(
    "AC MC . +/- +/- 5",
    [("0.", []), ("0.", []), ("0.", []), ("-0.", []), ("0.", []), ("0.5", [])],
)
check(
    "AC MC 0 +/- 5",
    [("0.", []), ("0.", []), ("0.", []), ("-0.", []), ("-5.", [])],
)
check(
    "AC MC 0 . +/- 5",
    [("0.", []), ("0.", []), ("0.", []), ("0.", []), ("-0.", []), ("-0.5", [])],
)
check(
    "AC MC 5 - 5 = +/- 5",
    [("0.", []), ("0.", []), ("5.", []), ("5.", ["-"]), ("5.", ["-"]),
     ("0.", ["GT"]), ("-0.", ["GT"]), ("5.", ["GT"])],
)
check(
    "AC MC . +/- ▶ 5",
    [("0.", []), ("0.", []), ("0.", []), ("-0.", []), ("0.", []), ("5", [])],
)
check(
    "AC MC .5 +/- +/- ▶",
    [("0.", []), ("0.", []), ("0.5", []), ("-0.5", []), ("0.5", []), ("0.", [])],
)

check(
    "AC MC . +/- ▶ 5 6 . 7",
    [("0.", []), ("0.", []), ("0.", []), ("-0.", []), ("0.", []),
     ("5", []), ("56", []), ("56.", []), ("56.7", [])],
)
check(
    "AC MC 1 +/- ▶ 5",
    [("0.", []), ("0.", []), ("1.", []), ("-1.", []), ("0.", []), ("5.", [])],
)
check(
    "AC MC .5 ▶ 5",
    [("0.", []), ("0.", []), ("0.5", []), ("0.", []), ("0.5", [])],
)
# App-verified: after an operator, +/- changes only the display.
# The pending left operand remains 7, so the result is 12, not -2.
check(
    "AC MC 7 + +/- 5 =",
    [("0.", []), ("0.", []), ("7.", []), ("7.", ["+"]),
     ("-7.", ["+"]), ("5.", ["+"]), ("12.", ["GT"])],
)
check(
    "AC MC 5 - 5 = +/- +/- 5",
    [("0.", []), ("0.", []), ("5.", []), ("5.", ["-"]), ("5.", ["-"]),
     ("0.", ["GT"]), ("-0.", ["GT"]), ("0.", ["GT"]), ("5.", ["GT"])],
)
check(
    "AC MC 5 - 5 = +/- + 5 =",
    [("0.", []), ("0.", []), ("5.", []), ("5.", ["-"]), ("5.", ["-"]),
     ("0.", ["GT"]), ("-0.", ["GT"]), ("-0.", ["GT", "+"]),
     ("5.", ["GT", "+"]), ("5.", ["GT"])],
)
check(
    "AC MC 5 - 5 = +/- ▶ 5",
    [("0.", []), ("0.", []), ("5.", []), ("5.", ["-"]), ("5.", ["-"]),
     ("0.", ["GT"]), ("-0.", ["GT"]), ("0.", ["GT"]), ("5.", ["GT"])],
)

check(
    "AC MC 5 - 5 = +/- + + 5 =",
    [("0.", []), ("0.", []), ("5.", []), ("5.", ["-"]), ("5.", ["-"]),
     ("0.", ["GT"]), ("-0.", ["GT"]), ("-0.", ["GT", "+"]),
     ("-0.", ["GT", "K", "+"]), ("5.", ["GT", "K", "+"]),
     ("5.", ["GT", "K", "+"])],
)
check(
    "AC MC 5 - 5 = +/- + - 5 =",
    [("0.", []), ("0.", []), ("5.", []), ("5.", ["-"]), ("5.", ["-"]),
     ("0.", ["GT"]), ("-0.", ["GT"]), ("-0.", ["GT", "+"]),
     ("-0.", ["GT", "-"]), ("5.", ["GT", "-"]), ("-5.", ["GT"])],
)
check(
    "AC MC 5 - 5 = +/- + =",
    [("0.", []), ("0.", []), ("5.", []), ("5.", ["-"]), ("5.", ["-"]),
     ("0.", ["GT"]), ("-0.", ["GT"]), ("-0.", ["GT", "+"]), ("0.", ["GT"])],
)
check(
    "AC MC 5 - 5 = +/- × 5 =",
    [("0.", []), ("0.", []), ("5.", []), ("5.", ["-"]), ("5.", ["-"]),
     ("0.", ["GT"]), ("-0.", ["GT"]), ("-0.", ["GT", "×"]),
     ("5.", ["GT", "×"]), ("-0.", ["GT"])],
)
check(
    "AC MC 5 - 5 = +/- M+ MR",
    [("0.", []), ("0.", []), ("5.", []), ("5.", ["-"]), ("5.", ["-"]),
     ("0.", ["GT"]), ("-0.", ["GT"]), ("-0.", ["GT"]), ("0.", ["GT"])],
)
check(
    "AC MC . +/- + 5 =",
    [("0.", []), ("0.", []), ("0.", []), ("-0.", []), ("0.", ["+"]),
     ("5.", ["+"]), ("5.", ["GT"])],
)

check(
    "AC MC 5 - 5 = +/- × 5 +/- =",
    [("0.", []), ("0.", []), ("5.", []), ("5.", ["-"]), ("5.", ["-"]),
     ("0.", ["GT"]), ("-0.", ["GT"]), ("-0.", ["GT", "×"]),
     ("5.", ["GT", "×"]), ("-5.", ["GT", "×"]), ("0.", ["GT"])],
)
check(
    "AC MC 0 × 5 +/- =",
    [("0.", []), ("0.", []), ("0.", []), ("0.", ["×"]), ("5.", ["×"]),
     ("-5.", ["×"]), ("-0.", ["GT"])],
)
check(
    "AC MC 5 - 5 = +/- ÷ 5 =",
    [("0.", []), ("0.", []), ("5.", []), ("5.", ["-"]), ("5.", ["-"]),
     ("0.", ["GT"]), ("-0.", ["GT"]), ("-0.", ["GT", "÷"]),
     ("5.", ["GT", "÷"]), ("-0.", ["GT"])],
)
check(
    "AC MC 5 × . +/- =",
    [("0.", []), ("0.", []), ("5.", []), ("5.", ["×"]), ("0.", ["×"]),
     ("-0.", ["×"]), ("-0.", ["GT"])],
)
check(
    "AC MC 5 - 5 = +/- - 0 =",
    [("0.", []), ("0.", []), ("5.", []), ("5.", ["-"]), ("5.", ["-"]),
     ("0.", ["GT"]), ("-0.", ["GT"]), ("-0.", ["GT", "-"]),
     ("0.", ["GT", "-"]), ("-0.", ["GT"])],
)
check(
    "AC MC 5 - 5 = +/- M- MR",
    [("0.", []), ("0.", []), ("5.", []), ("5.", ["-"]), ("5.", ["-"]),
     ("0.", ["GT"]), ("-0.", ["GT"]), ("-0.", ["GT"]), ("0.", ["GT"])],
)

check(
    "AC MC 5 - 5 = +/- C 5",
    [("0.", []), ("0.", []), ("5.", []), ("5.", ["-"]), ("5.", ["-"]),
     ("0.", ["GT"]), ("-0.", ["GT"]), ("0.", ["GT"]), ("5.", ["GT"])],
)
check(
    "AC MC 5 - 5 = +/- GT",
    [("0.", []), ("0.", []), ("5.", []), ("5.", ["-"]), ("5.", ["-"]),
     ("0.", ["GT"]), ("-0.", ["GT"]), ("0.", ["GT"])],
)
check(
    "AC MC 5 - 5 = +/- %",
    [("0.", []), ("0.", []), ("5.", []), ("5.", ["-"]), ("5.", ["-"]),
     ("0.", ["GT"]), ("-0.", ["GT"]), ("-0.", ["GT"])],
)
check(
    "AC MC 5 - 5 = +/- + . +/- =",
    [("0.", []), ("0.", []), ("5.", []), ("5.", ["-"]), ("5.", ["-"]),
     ("0.", ["GT"]), ("-0.", ["GT"]), ("-0.", ["GT", "+"]),
     ("0.", ["GT", "+"]), ("-0.", ["GT", "+"]), ("-0.", ["GT"])],
)
check(
    "AC MC 0 - . +/- =",
    [("0.", []), ("0.", []), ("0.", []), ("0.", ["-"]), ("0.", ["-"]),
     ("-0.", ["-"]), ("0.", ["GT"])],
)
check(
    "AC MC 5 - 5 = +/- × × 5 =",
    [("0.", []), ("0.", []), ("5.", []), ("5.", ["-"]), ("5.", ["-"]),
     ("0.", ["GT"]), ("-0.", ["GT"]), ("-0.", ["GT", "×"]),
     ("-0.", ["GT", "K", "×"]), ("5.", ["GT", "K", "×"]),
     ("-0.", ["GT", "K", "×"])],
)

check(
    "AC MC 5 - 5 = +/-",
    [("0.", []), ("0.", []), ("5.", []), ("5.", ["-"]), ("5.", ["-"]),
     ("0.00", ["GT"]), ("-0.00", ["GT"])],
    decimal="2",
)
check(
    "AC MC . +/- 5",
    [("0.", []), ("0.", []), ("0.", []), ("-0.", []), ("-0.5", [])],
    decimal="2",
)
check(
    "AC MC .001 +/- =",
    [("0.", []), ("0.", []), ("0.001", []), ("-0.001", []),
     ("-0.00", ["GT"])],
    decimal="2",
)
check(
    "AC MC .4 +/- =",
    [("0.", []), ("0.", []), ("0.4", []), ("-0.4", []), ("-0.", ["GT"])],
    decimal="0",
)
check(
    "AC MC .1 +/- =",
    [("0.", []), ("0.", []), ("0.1", []), ("-0.1", []), ("-1.", ["GT"])],
    decimal="0", rounding="UP",
)
check(
    "AC MC .001 +/- =",
    [("0.", []), ("0.", []), ("0.001", []), ("-0.001", []),
     ("-0.00", ["GT"])],
    decimal="2", rounding="DOWN",
)

check(
    "AC MC 5 - 5 = +/- + 5 =",
    [("0.", []), ("0.", []), ("5.", []), ("5.", ["-"]), ("5.", ["-"]),
     ("0.00", ["GT"]), ("-0.00", ["GT"]), ("-0.00", ["GT", "+"]),
     ("5.", ["GT", "+"]), ("5.00", ["GT"])],
    decimal="2",
)
check(
    "AC MC 5 - 5 = +/- × 5 =",
    [("0.", []), ("0.", []), ("5.", []), ("5.", ["-"]), ("5.", ["-"]),
     ("0.00", ["GT"]), ("-0.00", ["GT"]), ("-0.00", ["GT", "×"]),
     ("5.", ["GT", "×"]), ("0.00", ["GT"])],
    decimal="2",
)
check(
    "AC MC 5 - 5 = +/- M+ MR",
    [("0.", []), ("0.", []), ("5.", []), ("5.", ["-"]), ("5.", ["-"]),
     ("0.00", ["GT"]), ("-0.00", ["GT"]), ("-0.", ["GT"]), ("0.", ["GT"])],
    decimal="2",
)
check(
    "AC MC 5 - 5 = +/-",
    [("0.", []), ("0.", []), ("5.", []), ("5.", ["-"]), ("5.", ["-"]),
     ("0.0000", ["GT"]), ("-0.0000", ["GT"])],
    decimal="4",
)
check(
    "AC MC .04 +/- =",
    [("0.", []), ("0.", []), ("0.04", []), ("-0.04", []), ("-0.0", ["GT"])],
    decimal="1",
)
check(
    "AC MC . +/- + 5 =",
    [("0.", []), ("0.", []), ("0.", []), ("-0.", []), ("-0.", ["+"]),
     ("5.", ["+"]), ("5.00", ["GT"])],
    decimal="2",
)

check_final("AC MC 5 - 5 = +/- + . +/- =", ("0.00", ["GT"]), decimal="2")
check_final("AC MC 5 - 5 = +/- ÷ 5 =", ("0.00", ["GT"]), decimal="2")
check_final(
    "AC MC 5 - 5 = +/- × × 5 =", ("0.00", ["GT", "K", "×"]), decimal="2"
)
check_final("AC MC 5 M+ MR", ("5", ["M"]), decimal="2")
check_final("AC MC 0 M+ MR", ("0.", []), decimal="2")
check_final("AC MC 5 - 5 = +/- M+ MC", ("-0.", ["GT"]), decimal="2")

check_final("AC MC 5 M+", ("5.", ["M"]), decimal="2")
check_final("AC MC 5.5 M+ MR", ("5.5", ["M"]), decimal="2")
check_final("AC MC 5.25 M+ MR", ("5.25", ["M"]), decimal="2")
check_final("AC MC 5 M+ MR +/-", ("-5.", ["M"]), decimal="2")
check_final("AC MC 5 M+ MR +", ("5.", ["M", "+"]), decimal="2")
check_final("AC MC 5 - 5 = +/- × =", ("0.00", ["GT"]), decimal="2")

check_final("AC MC 5 M+ MC", ("5.", []), decimal="2")
check_final("AC MC 5 M+ MR MC", ("5", []), decimal="2")
check_final("AC MC 5 M+ MC MR", ("0.", []), decimal="2")
check_final("AC MC 5 M+ MC 3", ("3.", []), decimal="2")
check_final("AC MC 5 M+ MC +", ("5.", ["+"]), decimal="2")
check_final("AC MC 5 M+ AC", ("0.", ["M"]), decimal="2")

check_final("AC MC 5 + 3 = GT +/-", ("-8.", ["GT"]), decimal="2")
check_final("AC MC 5 + 3 = GT +", ("8.", ["GT", "+"]), decimal="2")
check_final("AC MC 5 + 3 = GT MC", ("8.", ["GT"]), decimal="2")
check_final("AC MC 5 M+ MR C", ("0.", ["M"]), decimal="2")
check_final("AC MC 5 M+ MR ▶", ("0.", ["M"]), decimal="2")
check_final("AC MC 5 M+ +/-", ("-5.", ["M"]), decimal="2")

check_final("AC MC 5 + 3 = GT =", ("8.00", ["GT"]), decimal="2")
check_final("AC MC 5 + 3 = GT M+", ("8.", ["GT", "M"]), decimal="2")
check_final("AC MC 5 + 3 = GT C", ("0.", ["GT"]), decimal="2")
check_final("AC MC 5 + 3 = GT ▶", ("0.", ["GT"]), decimal="2")
check_final("AC MC 5 + 3 = GT 3", ("3.", ["GT"]), decimal="2")
check_final("AC MC 5 + 3 = GT %", ("8.00", ["GT"]), decimal="2")

check_final("AC MC 5 M+", ("5.", ["M"]), decimal="0")
check_final("AC MC 5 M+ MR", ("5.", ["M"]), decimal="0")
check_final("AC MC 5 + 3 = GT", ("8.", ["GT"]), decimal="0")
check_final("AC MC 1 ÷ 3 =", ("0.", ["GT"]), decimal="0")
check_final("AC MC 2 ÷ 3 =", ("1.", ["GT"]), decimal="0")
check_final("AC MC 5.5 M+ MR", ("5.5", ["M"]), decimal="0")

check_final("AC MC 5 M+ MR", ("5.", ["M"]), decimal="1")
check_final("AC MC 5.55 M+ MR", ("5.55", ["M"]), decimal="1")
check_final("AC MC 5 M+ MR", ("5.", ["M"]), decimal="4")
check_final("AC MC 5.55555 M+ MR", ("5.55555", ["M"]), decimal="4")
check_final("AC MC 5.555 M+", ("5.555", ["M"]), decimal="2")
check_final("AC MC 5.555 M+ MR", ("5.555", ["M"]), decimal="2")

check_final("AC MC 5 M+ MR", ("5.", ["M"]), decimal="F")
check_final("AC MC 5.50 M+ MR", ("5.5", ["M"]), decimal="F")
check_final("AC MC 5.50 M+ MR", ("5.5", ["M"]), decimal="2")
check_final("AC MC 5.50 M+ MR", ("5.5", ["M"]), decimal="1")
check_final("AC MC 5.5 M+ MR", ("5.5", ["M"]), decimal="4")
check_final("AC MC 5.0 M+ MR", ("5.", ["M"]), decimal="0")

check_final("AC MC 5.5 =", ("6.", ["GT"]), decimal="0")
check_final("AC MC 5.5 = GT", ("6.", ["GT"]), decimal="0")
check_final("AC MC 1.24 M+ 1.24 M+ MR", ("2.48", ["M"]), decimal="1")
check_final("AC MC 1.24 + 1.24 M+ MR", ("2.48", ["M"]), decimal="1")
check_final("AC MC 1 ÷ 3 = M+ MR", ("0.33", ["GT", "M"]), decimal="2")
check_final("AC MC 5.5 %", ("6.", ["GT"]), decimal="0")

check_final("AC MC 1.24 + 1.24 +", ("2.48", ["+"]), decimal="1")
check_final("AC MC 1.24 + 1.24 =", ("2.5", ["GT"]), decimal="1")
check_final("AC MC 1.24 + + 1.24 M+", ("2.48", ["M", "K", "+"]), decimal="1")
check_final("AC MC 1.24 + + 1.24 =", ("2.5", ["GT", "K", "+"]), decimal="1")
check_final("AC MC 1.24 × 1.24 M+ MR", ("1.5376", ["M"]), decimal="1")
check_final("AC MC 1.24 ÷ 1.24 M+ MR", ("1.", ["M"]), decimal="1")
check_final("AC MC 1 ÷ 3 M+ MR", ("0.33333333333", ["M"]), decimal="1")
check_final("AC MC 1 ÷ 3 = M+ MR", ("0.3", ["GT", "M"]), decimal="1")
check_final("AC MC 1.24 %", ("1.2", ["GT"]), decimal="1")
check_final("AC MC 100 + 1.24 %", ("101.3", ["GT"]), decimal="1")
check_final("AC MC 1.24 M- MR", ("-1.24", ["M"]), decimal="1")
check_final("AC MC 1.24 + 1.24 M- MR", ("-2.48", ["M"]), decimal="1")

check_final("AC MC 1.24 + 1.24 + 1.24 =", ("3.7", ["GT"]), decimal="1")
check_final("AC MC 1.24 + 1.24 × 2 =", ("5.0", ["GT"]), decimal="1")
check_final("AC MC 1.24 + + 1.24 +", ("2.48", ["+"]), decimal="1")
check_final("AC MC 1.24 × × 1.24 +", ("1.5376", ["+"]), decimal="1")
check_final("AC MC 1.24 + 1.24 %", ("1.3", ["GT"]), decimal="1")
check_final("AC MC 1.24 - 1.24 %", ("0.0", ["GT"]), decimal="1")
check_final("AC MC 1.24 × 1.24 %", ("0.0", ["GT"]), decimal="1")
check_final("AC MC 1.24 ÷ 1.24 %", ("100.0", ["GT"]), decimal="1")
check_final("AC MC 1.24 + 1.24 M+ +", ("2.48", ["M", "+"]), decimal="1")
check_final("AC MC 1.24 + 1.24 = +", ("2.5", ["GT", "+"]), decimal="1")
check_final("AC MC 1.24 + 1.24 + M+ MR", ("2.48", ["M"]), decimal="1")
check_final("AC MC 1.24 + 1.24 + =", ("2.5", ["GT"]), decimal="1")

check_final("AC MC 1.24 + + 1.24 + 1.24 =", ("3.7", ["GT"]), decimal="1")
check_final("AC MC 1.24 × × 1.24 + 1.24 =", ("2.8", ["GT"]), decimal="1")
check_final("AC MC 1.24 + + 1.24 ×", ("2.48", ["×"]), decimal="1")

check_final("AC MC 1.24 + 2 √ =", ("2.7", ["GT"]), decimal="1")

# Derived 14-digit regression: the 12-digit app rules are applied at
# JS-40B width.  These are not separate app verifications.
check_final("AC 123456789012345", ("12345678901234.", []), precision=14)
check_final("AC MC 1 ÷ 3 =", ("0.3333333333333", ["GT"]), precision=14)
check_final("AC MC 2 ÷ 3 =", ("0.6666666666666", ["GT"]), precision=14)
check_final(
    "AC MC 99999999999999 + 1 =",
    ("1.0000000000000", ["GT", "E"]),
    precision=14,
)
check_final("AC MC 1.24 + 2 √ =", ("2.7", ["GT"]), decimal="1", precision=14)

print("All K-mode regression tests passed.")

"""Regression tests for the HS-1210TS Non-K behaviour in engine v4."""

from calculator_engine_v4 import CalculatorEngineV4


def press(engine, token):
    if len(token) > 1 and token != "00" and all(ch.isdigit() or ch == "." for ch in token):
        for ch in token:
            engine.input_digit(ch)
    elif token == "00":
        engine.input_digit("0")
        engine.input_digit("0")
    elif token.isdigit() or token == ".":
        engine.input_digit(token)
    elif token in ("+", "-", "×", "÷"):
        engine.set_operator(token)
    elif token == "=":
        engine.equals()
    elif token == "%":
        engine.percent()
    elif token == "AC":
        engine.all_clear()
    elif token == "C":
        engine.clear()
    elif token == "▶":
        engine.backspace()
    elif token == "+/-":
        engine.change_sign()
    elif token == "√":
        engine.square_root()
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
    elif token == "VAT+":
        engine.vat_plus()
    elif token == "VAT-":
        engine.vat_minus()
    else:
        raise ValueError(token)
    return engine.get_display_text()


def run(sequence, decimal="F", rounding="5/4", precision=12):
    engine = CalculatorEngineV4()
    engine.set_precision(precision)
    engine.set_decimal_selector(decimal)
    engine.set_rounding_selector(rounding)
    engine.all_clear()
    return [press(engine, token) for token in sequence.split()]


def check(sequence, expected, decimal="F", rounding="5/4", precision=12):
    actual = run(sequence, decimal=decimal, rounding=rounding, precision=precision)
    assert actual == expected, f"{sequence}\n expected {expected}\n actual   {actual}"


def check_last(sequence, expected, decimal="F", rounding="5/4", precision=12):
    actual = run(sequence, decimal=decimal, rounding=rounding, precision=precision)[-1]
    assert actual == expected, f"{sequence}: expected {expected}, actual {actual}"


# Display and entry
check("AC", ["0."])
check("AC . 5", ["0.", "0.", "0.5"])
check_last("AC 1234567890123", "123456789012.")
check("AC 5 00 00", ["0.", "5.", "500.", "50000."])
check("AC 1.23 ▶ ▶ ▶ ▶", ["0.", "1.23", "1.2", "1.", "0.", "0."])
check("AC 5 +/- 3", ["0.", "5.", "-5.", "-53."])
check("AC +/- 5", ["0.", "0.", "5."])
check_last("AC 2 ÷ 3 =", "0.66666666666")
check_last("AC 2 ÷ 3 =", "0.66666666666", rounding="UP")
check("AC 2 ÷ 3 = × 3 =", ["0.", "2.", "2.", "3.", "0.66666666666", "0.66666666666", "3.", "1.99999999998"])
check_last("AC 2 ÷ 3 =", "0.67", decimal="2")
check_last("AC 1 ÷ 81 =", "0.02", decimal="2", rounding="UP")
check_last("AC 2 ÷ 3 =", "0.66", decimal="2", rounding="DOWN")
check_last("AC 1 +/- ÷ 81 =", "-0.01", decimal="2", rounding="DOWN")
check_last("AC 1 +/- ÷ 81 =", "-0.02", decimal="2", rounding="UP")
check("AC 2 ÷ 3 = × 3 =", ["0.", "2.", "2.", "3.", "0.67", "0.67", "3.", "2.01"], decimal="2")
check("AC 2 ÷ 3 =", ["0.", "2.", "2.", "3.", "0.6667"], decimal="4")
check("AC 2 ÷ 3 =", ["0.", "2.", "2.", "3.", "0.667"], decimal="3")
check("AC 2 ÷ 3 =", ["0.", "2.", "2.", "3.", "0.7"], decimal="1")
check("AC 2 ÷ 3 =", ["0.", "2.", "2.", "3.", "1."], decimal="0")
check("AC 1.5 × 100 =", ["0.", "1.5", "1.5", "100.", "150."], decimal="0")
check("AC 100 × 1.5 =", ["0.", "100.", "100.", "1.5", "150."], decimal="0")
check("AC MC 1.5 M+ MR", ["0.", "0.", "1.5", "2.", "2."], decimal="0")
check("AC 1.5 =", ["0.", "1.5", "2."], decimal="0")
check("AC 1.5 VAT+ VAT+ VAT+", ["0.", "1.5", "2.", "0.", "1.5"], decimal="0")
check("AC 1.5 VAT- VAT- VAT-", ["0.", "1.5", "2.", "0.", "1.5"], decimal="0")
check("AC 1.5 VAT+ × 100 =", ["0.", "1.5", "2.", "2.", "100.", "200."], decimal="0")
check("AC 1.5 VAT+ VAT+ × 100 =", ["0.", "1.5", "2.", "0.", "0.", "100.", "0."], decimal="0")
check("AC 1.5 VAT- × 100 =", ["0.", "1.5", "2.", "2.", "100.", "200."], decimal="0")
check("AC 1.5 VAT- VAT- × 100 =", ["0.", "1.5", "2.", "0.", "0.", "100.", "0."], decimal="0")
check("AC 123 + 456 =", ["0.", "123.", "1.23", "456.", "5.79"], decimal="+")
check("AC 123 + 456 %", ["0.", "123.", "1.23", "456.", "6.84"], decimal="+")
check("AC 123 × 456 =", ["0.", "123.", "123.", "456.", "56088.00"], decimal="+")
check("AC 456 ÷ 123 =", ["0.", "456.", "456.", "123.", "3.71"], decimal="+")
check("AC 123 =", ["0.", "123.", "1.23"], decimal="+")
check_last("AC 123 + 456 = 789 =", "12.45", decimal="+")
check("AC MC 123 M+ MR", ["0.", "0.", "123.", "1.23", "1.23"], decimal="+")
check("AC 123 × + 456 =", ["0.", "123.", "123.", "123.", "456.", "127.56"], decimal="+")
check("AC 123 + × 456 =", ["0.", "123.", "1.23", "1.23", "456.", "560.88"], decimal="+")
check("AC 200 - 10 % 20 =", ["0.", "200.", "2.", "10.", "1.80", "20.", "-1.80"], decimal="+")
check_last("AC 200 + 10 % 20 =", "2.20", decimal="+")
check("AC 123. =", ["0.", "123.", "123.00"], decimal="+")
check_last("AC MC 5 M+ 10 + MR C 3 =", "13.")
check_last("AC MC 5 M+ 10 + MR C 3 =", "0.13", decimal="+")
check("AC 5 + 3 = 10 + GT C 3 =", ["0.", "5.", "5.", "3.", "8.", "10.", "10.", "8.", "0.", "3.", "13."])
check("AC 10 + 100 VAT+ C 3 =", ["0.", "10.", "10.", "100.", "120.", "0.", "3.", "13."])
check_last("AC MC 10 M+ 200 + MR %", "220.")
check_last("AC 5 + 3 = 200 + GT %", "216.")
check("AC 9 + √ =", ["0.", "9.", "9.", "3.", "12."])
check_last("AC 100 VAT+ VAT+ VAT-", "16.6666666667")
check_last("AC 100 VAT-", "83.333333334")
check_last("AC 10 VAT-", "8.3333333334")
check_last("AC 100 VAT+ VAT+ VAT- VAT+", "20.")
check_last("AC 16.6666666667 VAT+", "20.")

# Normal constants and chains
check_last("AC 2 × 3 + 4 = =", "14.")
check_last("AC 2 + 3 × 4 = =", "100.")
check_last("AC 5 + 3 = 10 =", "13.")
check_last("AC 10 - 3 = 20 =", "17.")
check_last("AC 2 × 3 = 4 =", "8.")
check_last("AC 6 ÷ 3 = 20 =", "6.66666666666")
check_last("AC 5 + × 3 =", "15.")
check_last("AC 5 × - 3 =", "2.")
check("AC 5 + +/- 3 =", ["0.", "5.", "5.", "-5.", "3.", "-2."])
check_last("AC 5 + +/- =", "-5.")

# Equals with no operand after an operator
check_last("AC 5 + =", "5.")
check_last("AC 5 - =", "-5.")
check_last("AC 5 × =", "25.")
check_last("AC 5 ÷ =", "0.2")
check_last("AC 5 + 3 = + =", "11.")
check_last("AC 5 + 3 = - =", "-5.")
check_last("AC 5 + 3 = × =", "64.")
check_last("AC 5 + 3 = ÷ =", "0.125")
check_last("AC 2 × 3 = - =", "-4.")
check_last("AC 3 × 4 = - =", "-9.")
check_last("AC 200 + 10 % + =", "420.")

# Percent basics and repeat equals
check_last("AC 200 + 10 %", "220.")
check_last("AC 200 - 10 %", "180.")
check_last("AC 200 × 10 %", "20.")
check_last("AC 200 ÷ 10 %", "2000.")
check_last("AC 200 + 10 % =", "420.")
check_last("AC 200 - 10 % =", "-20.")
check_last("AC 200 × 10 % =", "4000.")
check_last("AC 200 ÷ 10 % =", "200.")

# Percent, then fresh input
check_last("AC 200 + 10 % 20 =", "220.")
check_last("AC 200 + 10 % 20 %", "240.")
check_last("AC 200 - 10 % 20 =", "160.")
check_last("AC 200 - 10 % 20 %", "160.")
check_last("AC 200 × 10 % 20 =", "4000.")
check_last("AC 200 × 10 % 20 %", "40.")
check_last("AC 200 ÷ 10 % 20 =", "2.")
check_last("AC 200 ÷ 10 % 20 %", "200.")
check_last("AC 200 + 10 % 20 + 5 =", "25.")

# Fresh input percent against a normal constant
check_last("AC 5 + 3 = 10 %", "3.3")
check_last("AC 10 - 3 = 10 %", "2.7")
check_last("AC 2 × 3 = 4 %", "0.08")
check_last("AC 6 ÷ 3 = 20 %", "666.666666666")

# Percent no-ops
check("AC 50 % % %", ["0.", "50.", "50.", "50.", "50."])
check_last("AC 5 + 3 = %", "8.")
check_last("AC 200 + %", "200.")

# Percent after an intervening operator uses the new left value
check_last("AC 200 + 10 % + 20 %", "264.")
check_last("AC 200 × 10 % + 20 %", "24.")
check_last("AC 200 - 10 % - 20 %", "144.")
check_last("AC 200 + 10 % + 20 % = =", "704.")
check_last("AC 200 ÷ 10 % ÷ 20 % = =", "25.")

# Editing a result keeps the constant
check_last("AC 200 + 10 % ▶ =", "222.")
check("AC 200 + 10 % ▶ % =", ["0.", "200.", "200.", "10.", "220.", "22.", "244.", "444."])
check_last("AC 200 + 10 % √ =", "214.832396974")
check("AC 200 + 10 % √ % =", ["0.", "200.", "200.", "10.", "220.", "14.8323969741", "229.664793948", "429.664793948"])
check_last("AC 200 + 10 % +/- =", "-20.")
check("AC 200 + 10 % +/- % =", ["0.", "200.", "200.", "10.", "220.", "-220.", "-220.", "-20."])
check_last("AC 5 + 3 = ▶ =", "3.")
check_last("AC 5 + 3 = +/- =", "-5.")

# Memory
check_last("AC MC 5 + 3 M+ =", "8.")
check_last("AC MC 5 + 3 M+ 10 =", "10.")
check_last("AC MC 5 + 3 M- =", "8.")
check_last("AC MC 200 + 10 % M+ =", "420.")
check_last("AC MC 200 + 10 % M+ 20 =", "220.")
check("AC 200 + 10 % M- =", ["0.", "200.", "200.", "10.", "220.", "220.", "420."])
check_last("AC MC 5 + 3 M+ M+ MR", "16.")
check_last("AC MC 10 M+ AC MR", "0.")
check_last("AC MC 10 M+ 5 + MR =", "15.")
check_last("AC MC 10 M+ 5 + 3 = MR =", "13.")
check_last("AC MC 10 M+ 5 + 3 = MR %", "3.3")
check("AC 10 M+ 200 + 10 % MR % =", ["0.", "10.", "10.", "200.", "200.", "10.", "220.", "10.", "220.", "420."])

# C behaviour by state
check_last("AC 5 + 3 C 4 =", "9.")
check_last("AC 5 + 3 C C 4 =", "4.")
check_last("AC 5 + C 3 =", "3.")
check_last("AC 5 + 3 = C 10 =", "10.")
check_last("AC 200 + 10 % C 20 %", "20.")
check_last("AC 200 + 10 % C =", "0.")
check("AC 200 + 10 % ▶ C 20 %", ["0.", "200.", "200.", "10.", "220.", "22.", "0.", "20.", "240."])
check("AC 200 + 10 % √ C 20 %", ["0.", "200.", "200.", "10.", "220.", "14.8323969741", "0.", "20.", "240."])
check("AC 200 + 10 % VAT+ C 20 %", ["0.", "200.", "200.", "10.", "220.", "264.", "0.", "20.", "240."])
check("AC 10 M+ 5 + 3 = MR C 10 %", ["0.", "10.", "10.", "5.", "5.", "3.", "8.", "10.", "0.", "10.", "3.3"])
check("AC 5 + 3 = GT C 10 %", ["0.", "5.", "5.", "3.", "8.", "8.", "0.", "10.", "3.3"])
check("AC 200 + 10 % +/- C 20 %", ["0.", "200.", "200.", "10.", "220.", "-220.", "0.", "20.", "20."])
check("AC 200 + 10 % M+ C 20 %", ["0.", "200.", "200.", "10.", "220.", "220.", "0.", "20.", "20."])

# GT
check_last("AC 200 + 10 % GT", "0.")
check_last("AC 200 + 10 % = GT", "420.")
check_last("AC MC 5 + 3 M+ GT", "0.")
check_last("AC 5 + 3 = GT =", "11.")
check_last("AC 200 + 10 % GT 20 %", "240.")
check("AC 200 + 10 % GT %", ["0.", "200.", "200.", "10.", "220.", "0.", "200."])
check_last("AC 5 + 3 = GT + 2 =", "10.")
check("AC 5 + 3 = GT %", ["0.", "5.", "5.", "3.", "8.", "8.", "3.24"])
check("AC 5 + 3 = GT GT GT", ["0.", "5.", "5.", "3.", "8.", "8.", "8.", "8."])

# VAT, rate 20%
check_last("AC VAT-", "20.")
check("AC VAT+ 20 VAT+ AC VAT-", ["0.", "0.", "20.", "20.", "0.", "20."])
_engine = CalculatorEngineV4()
_engine.all_clear()
press(_engine, "VAT+")
assert _engine.get_display_text() == "0."
assert _engine.get_indicators() == ["VAT % 깜빡임"], _engine.get_indicators()
press(_engine, "20")
assert _engine.get_display_text() == "20."
assert _engine.get_indicators() == ["VAT % 깜빡임"], _engine.get_indicators()
press(_engine, "VAT+")
assert _engine.get_display_text() == "20."
assert _engine.get_indicators() == ["VAT %"], _engine.get_indicators()
press(_engine, "AC")
assert _engine.get_display_text() == "0."
assert _engine.get_indicators() == [], _engine.get_indicators()
press(_engine, "VAT-")
assert _engine.get_display_text() == "20."
assert _engine.get_indicators() == ["VAT %"], _engine.get_indicators()
_engine = CalculatorEngineV4()
_engine.all_clear()
for _token, _display, _indicators in [
    ("MC", "0.", []),
    ("5", "5.", []),
    ("+", "5.", ["+"]),
    ("3", "3.", ["+"]),
    ("=", "8.", ["GT", "="]),
    ("M+", "8.", ["M", "GT"]),
    ("GT", "8.", ["M", "GT"]),
    ("VAT+", "9.6", ["M", "GT", "VAT+"]),
    ("VAT+", "1.6", ["M", "GT", "VAT금액"]),
]:
    assert press(_engine, _token) == _display
    assert _engine.get_indicators() == _indicators, (_token, _engine.get_indicators())
check("AC 100 VAT+ VAT+ VAT+", ["0.", "100.", "120.", "20.", "100."])
check("AC 120 VAT- VAT- VAT-", ["0.", "120.", "100.", "20.", "120."])
check_last("AC 100 VAT+ =", "120.")
check_last("AC 100 VAT+ VAT+ =", "20.")
check_last("AC 200 + 100 VAT+ =", "320.")
check_last("AC 100 VAT+ 10 %", "10.")
check_last("AC 200 + 100 VAT+ %", "440.")
check("AC 200 + 10 % VAT+ % =", ["0.", "200.", "200.", "10.", "220.", "264.", "728.", "928."])

# Errors and overflow
check("AC 5 ÷ 0 = C 3 =", ["0.", "5.", "5.", "0.", "0.", "0.", "3.", "3."])
check_last("AC 200 ÷ 0 %", "0.")
check_last("AC 5 +/- √", "2.23606797749")
check_last("AC 5 +/- √ C", "0.")
check_last("AC 999999999999 + 1 =", "1.00000000000")
check_last("AC 999999999999 +/- - 1 =", "-1.00000000000", decimal="0")
check(
    "AC MC 999999999999 M+ 1 M+ MR",
    ["0.", "0.", "999999999999.", "999999999999.", "1.", "1.00000000000", "1.00000000000"],
    decimal="0",
)
_engine = CalculatorEngineV4()
_engine.set_decimal_selector("0")
_engine.all_clear()
for _token in "MC 999999999999 M+ 1 M+".split():
    press(_engine, _token)
assert _engine.get_indicators() == ["E", "M 깜빡임"], _engine.get_indicators()
press(_engine, "MR")
assert _engine.get_indicators() == ["E", "M 깜빡임"], _engine.get_indicators()
check(
    "AC 999999999999 + 0 = 1 + 0 =",
    ["0.", "999999999999.", "999999999999.", "0.", "999999999999.", "1.", "1.", "0.", "1.00000000000"],
    decimal="0",
)
_engine = CalculatorEngineV4()
_engine.set_decimal_selector("0")
_engine.all_clear()
for _token in "999999999999 + 0 = 1 + 0 =".split():
    press(_engine, _token)
assert _engine.get_indicators() == ["E", "GT 깜빡임"], _engine.get_indicators()
check_last("AC 999999999999 × 10 =", "9.99999999999", decimal="0")
check(
    "AC 1 ÷ 999999999999 = × 100000000000 =",
    ["0.", "1.", "1.", "999999999999.", "0.", "0.", "100000000000.", "0."],
)

# 14-digit selector: Non-K generalizes the same register rules.
check_last("AC 123456789012345", "12345678901234.", precision=14)
check(
    "AC 2 ÷ 3 = × 3 =",
    ["0.", "2.", "2.", "3.", "0.6666666666666", "0.6666666666666", "3.", "1.9999999999998"],
    precision=14,
)
check_last("AC 100 VAT-", "83.33333333334", precision=14)
check_last("AC 99999999999999 + 1 =", "1.0000000000000", precision=14)

# K mode also honours the 14-digit width for entry/display/overflow.
_engine = CalculatorEngineV4()
_engine.calc_mode = "K"
_engine.set_precision(14)
_engine.all_clear()
assert press(_engine, "123456789012345") == "12345678901234."
press(_engine, "AC")
for _token in "2 ÷ 3 =".split():
    press(_engine, _token)
assert _engine.get_display_text() == "0.6666666666666", _engine.get_display_text()
press(_engine, "AC")
for _token in "99999999999999 + 1 =".split():
    press(_engine, _token)
assert _engine.get_display_text() == "1.0000000000000", _engine.get_display_text()
assert "E" in _engine.get_indicators(), _engine.get_indicators()

# Invalid set_calc_mode arguments leave the current state untouched.
_engine = CalculatorEngineV4()
_engine.set_decimal_selector("2")
_engine.all_clear()
press(_engine, "5")
press(_engine, "M+")
_state = (_engine.calc_mode, _engine.precision_limit,
          _engine.get_display_text(), _engine.memory_m)
for _args in (("X", 14), ("K", 13)):
    try:
        _engine.set_calc_mode(*_args)
    except ValueError:
        pass
    else:
        raise AssertionError(f"set_calc_mode{_args} did not raise")
    assert (_engine.calc_mode, _engine.precision_limit,
            _engine.get_display_text(), _engine.memory_m) == _state

print("All HS-1210TS Non-K regression tests passed.")

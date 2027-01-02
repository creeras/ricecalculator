"""v4 차분 테스트: 변경 전(oracle)과 변경 후(candidate)의 '동일성'만 확인한다.

oracle은 2단계 코드 정리 직전 calculator_engine_v4.py의 스냅샷이다.
의도적인 동작 변경을 확정할 때만 oracle을 갱신한다.
oracle SHA-256: e443c61160abdb405a19067574628fe39603c13faab4760fdab446a4d615704e

python v4/test_diff_v4.py                 # 무작위 비교
python v4/test_diff_v4.py --selftest      # 테스트가 차이를 잡는지 확인
python v4/test_diff_v4.py --replay f.json # 실패 재현
"""
import argparse, copy, importlib.util, json, pathlib, random, sys, tempfile
from dataclasses import fields as snapshot_fields
from decimal import Decimal

HERE = pathlib.Path(__file__).resolve().parent
ORACLE = HERE / "calculator_engine_v4_oracle.py"
CANDIDATE = HERE / "calculator_engine_v4.py"

KEYS = {"+": ("set_operator", "+"), "-": ("set_operator", "-"),
        "×": ("set_operator", "×"), "÷": ("set_operator", "÷"),
        "=": ("equals",), "AC": ("all_clear",), "C": ("clear",),
        "▶": ("backspace",), "+/-": ("change_sign",), "√": ("square_root",),
        "M+": ("m_plus",), "M-": ("m_minus",), "MR": ("m_recall",),
        "MC": ("m_clear",), "GT": ("gt_recall",), "VAT+": ("vat_plus",),
        "VAT-": ("vat_minus",), "%": ("percent",)}
DIGITS = list("0123456789.") + ["00"]
ROUNDS = ["UP", "5/4", "DOWN"]
DECIMALS = ["+", "4", "3", "2", "1", "0", "F"]
PROBES = ["=", "= =", "5 =", "GT", "GT GT", "MR", "VAT+", "VAT-",
          "C =", "+ =", "%", "+/-", "M+", "▶", "MC"]
FRAGMENTS = ["5 + + 3 + 4 =", "5 + + +", "5 + + - 2 =", "2 × × 3 = 4 =",
             "2 + 3 = 5 = =", "5 + =", "5 - =", "5 ÷ =", "7 + +/- 5 =",
             "2 0 0 - 1 0 % 2 0 =", "5 + 3 C C 4 =", "GT GT", "VAT+ VAT+ VAT-",
             "8 × - 2 =", ". +/- 5 =", ". +/- ▶ 5 =", "1 ÷ 0 = C",
             "9 9 9 9 9 9 9 × = = =",
             "1 ÷ 9 9 9 9 9 9 9 9 9 9 9 9 = ÷ 1 0 = ÷ 1 0 =",
             "SW:5/4,2 5 M+ MR +/-", "SW:DOWN,0 MR MC",
             "SW:5/4,2 GT +/-", "SW:UP,4 GT MC",
             "1 2 0 VAT- VAT- VAT- VAT+", "1 0 0 VAT+ VAT+ VAT+ VAT-",
             "AC VAT+ C", "AC VAT+ VAT-",
             "9 9 9 9 9 9 9 9 9 9 9 9 M+ M+ MR"]


FIELDS = """calc_mode precision_limit decimal_selector rounding_selector
display_text display_value indicators is_entering_number entry_started
pending_left pending_op operand_entered constant_op constant_val
constant_source is_k_active memory_m memory_gt memory_overflow gt_overflow
gt_indicator error""".split()


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


class Driver:
    """GUI의 키/스위치 처리 순서를 그대로 따른다."""

    def __init__(self, module):
        self.engine = module.CalculatorEngineV4()
        self.precision_by_mode = {"NON_K": 12, "K": 14}
        self.mode = "NON_K"  # 엔진 내부가 아니라 드라이버가 의도한 모드

    def _set_mode(self, mode):
        # candidate는 새 경계 API를, oracle은 옛 세 단계를 쓴다.
        e = self.engine
        digits = self.precision_by_mode[mode]
        if hasattr(e, "set_calc_mode"):
            e.set_calc_mode(mode, digits)
        else:
            e.calc_mode = mode
            e.set_precision(digits)
            e.all_clear()
        self.mode = mode

    def _observe(self):
        """snapshot 전체 필드. 필드 개수도 같이 봐서 추가/삭제를 잡는다."""
        e = self.engine
        if hasattr(e, "snapshot"):
            snap = e.snapshot()
            count = len(snapshot_fields(snap))
            values = [getattr(snap, k) for k in FIELDS]
        else:
            count = len(FIELDS)
            values = [e.get_display_text() if k == "display_text"
                      else tuple(e.get_indicators()) if k == "indicators"
                      else getattr(e, k) for k in FIELDS]
        # Decimal은 -0과 지수까지 구분한다.
        return count, tuple(v.as_tuple() if isinstance(v, Decimal) else v
                            for v in values)

    def _consume_update_flags(self):
        e = self.engine
        if hasattr(e, "consume_update_flags"):
            return tuple(e.consume_update_flags())
        flags = (e.m_updated, e.gt_updated)
        e.m_updated = e.gt_updated = False
        return flags

    def apply(self, action):
        e = self.engine
        kind, _, arg = action.partition(":")
        if kind == "INIT":
            mode, non_k_prec, k_prec, rounding, decimal = arg.split(",")
            self.precision_by_mode = {"NON_K": int(non_k_prec), "K": int(k_prec)}
            self._set_mode(mode)
            e.set_rounding_selector(rounding)
            e.set_decimal_selector(decimal)
        elif kind == "MODE":
            self._set_mode(arg)
        elif kind == "PREC":
            self.precision_by_mode[self.mode] = int(arg)
            self._set_mode(self.mode)
        elif kind == "SW":  # 둘 다 적용한 뒤에만 비교
            rounding, decimal = arg.split(",")
            e.set_rounding_selector(rounding)
            e.set_decimal_selector(decimal)
        elif action == "00":
            e.input_digit("0")
            e.input_digit("0")
        elif action in DIGITS:
            e.input_digit(action)
        else:
            method, *args = KEYS[action]
            getattr(e, method)(*args)

    def step(self, action):
        """적용 후 관찰값. 예외도 관찰 대상이다."""
        if ":" not in action and action not in DIGITS and action not in KEYS:
            raise ValueError(f"알 수 없는 액션: {action}")  # 테스트 자체의 오류
        try:
            self.apply(action)
            observation = self._observe()
        except Exception as exc:
            observation = ("EXCEPTION", type(exc).__name__)
        # 예외가 나도 플래그는 매 액션 한 번씩 소비해 비교한다.
        try:
            flags = self._consume_update_flags()
        except Exception as exc:
            flags = ("EXCEPTION", type(exc).__name__)
        return observation, flags


def generate(oracle, seed, length):
    """oracle 상태만 보고 액션을 고른다."""
    rng = random.Random(seed)
    driver, actions = Driver(oracle), []

    def emit(items):
        for a in items:
            actions.append(a)
            driver.step(a)

    def number():
        return rng.choices(DIGITS, k=rng.randint(1, 4))

    # 모드는 시드마다 번갈아 시작하고, 나머지는 무작위 설정에서 출발한다.
    mode = "K" if seed % 2 else "NON_K"
    emit([f"INIT:NON_K,{rng.choice([12, 14])},{rng.choice([12, 14])},"
          f"{rng.choice(ROUNDS)},{rng.choice(DECIMALS)}"])
    # VAT 세율은 Non-K에서만 설정할 수 있다. K 시작 시드도 먼저
    # Non-K에서 세율을 정한 뒤 전환하고, M과 GT는 전환 뒤에 쌓는다.
    emit(["AC", "VAT+", str(rng.randint(1, 9)), "VAT+", "AC"])
    if mode == "K":
        emit(["MODE:K"])
    emit([str(rng.randint(1, 9)), "M+", str(rng.randint(1, 9)), "="])
    while len(actions) < length:
        e, r = driver.engine, rng.random()
        if e.error and r < 0.7:
            emit([rng.choice(["C", "AC"])])
        elif e.vat_setting and r < 0.7:
            emit(rng.choice([number() + ["VAT+"], ["AC"]]))
        elif r < 0.20:
            emit(rng.choice(FRAGMENTS).split())
        elif r < 0.45:
            emit(number())
        elif r < 0.62:
            op = rng.choice("+-×÷")
            emit([op] * rng.choice([1, 1, 2, 3]))
        elif r < 0.92:
            emit([rng.choice(list(KEYS))])
        elif r < 0.96:
            emit([f"SW:{rng.choice(ROUNDS)},{rng.choice(DECIMALS)}"])
        elif r < 0.98:
            emit([f"PREC:{14 if e.precision_limit == 12 else 12}"])
        else:
            emit([f"MODE:{'NON_K' if e.calc_mode == 'K' else 'K'}"])
    return actions


def compare(oracle, candidate, actions, every=5):
    """첫 차이를 설명하는 문자열, 같으면 None."""
    a, b = Driver(oracle), Driver(candidate)
    for i, action in enumerate(actions, 1):
        x, y = a.step(action), b.step(action)
        if x != y:
            return f"{i}번째 {action!r}\n oracle   ={x}\n candidate={y}"
        if i % every == 0 or i == len(actions):
            for probe in PROBES:  # 탐침마다 새 복사본
                pa, pb = copy.deepcopy(a), copy.deepcopy(b)
                for key in probe.split():
                    x, y = pa.step(key), pb.step(key)
                    if x != y:
                        return (f"{i}번째 뒤 탐침 {probe!r}\n"
                                f" oracle   ={x}\n candidate={y}")
    return None


def shrink(oracle, candidate, actions):
    """차이가 남는 한 덩어리를 지운다. 매 액션 뒤 탐침."""
    fails = lambda s: compare(oracle, candidate, s, every=1) is not None
    size = len(actions) // 2
    while size:
        i = 0
        while i < len(actions):
            trial = actions[:i] + actions[i + size:]
            if fails(trial):
                actions = trial
            else:
                i += size
        size //= 2
    return actions


def run(oracle, candidate, seeds, length, start=0):
    for seed in range(start, start + seeds):
        actions = generate(oracle, seed, length)
        if compare(oracle, candidate, actions):
            small = shrink(oracle, candidate, actions)
            return seed, small, compare(oracle, candidate, small, every=1)
    return None


def selftest(args):
    oracle = load(ORACLE, "oracle")
    assert run(oracle, load(ORACLE, "same"), 50, args.length) is None
    print("동일 엔진: 통과")
    source = ORACLE.read_text(encoding="utf-8")
    mutants = {
        "× 상수 출처": ('left if op == "×" else operand', 'operand'),
        "K의 AC에서 M 유지": ("self.memory_m = memory_m\n", "self.memory_m = ZERO\n"),
        "K에서 다른 연산자로 K 취소": ('and op != self.constant_op:', 'and op == "?":'),
        "-0 토글": ("self.display_value.copy_negate()", "abs(self.display_value)"),
        "-0 백스페이스": ("self.entry_dot_suppressed = True",
                         "self.entry_dot_suppressed = False"),
        "MR 평문 표시": ('self.memory_plain_display = "recall"',
                         "self.memory_plain_display = None"),
        "GT 평문 표시": ("self.gt_recall_display = True",
                         "self.gt_recall_display = False"),
        "VAT- 절단": ("gross * self.vat_rate / (HUNDRED + self.vat_rate),\n"
                      "                    self.precision_limit - 1,",
                      "gross * self.vat_rate / (HUNDRED + self.vat_rate),\n"
                      "                    self.precision_limit,"),
        "VAT- 원금 단계": ('self.display_value = self.vat_gross\n'
                           '            self.vat_stage = "original"',
                           'self.display_value = self.vat_gross\n'
                           '            self.vat_stage = "tax"'),
        "K 언더플로": ("abs(value) < Decimal(\"1\").scaleb(\n"
                        "                -(self.precision_limit - 1)",
                        "abs(value) < Decimal(\"1\").scaleb(\n"
                        "                -(self.precision_limit + 1)"),
        "% 상수 비대칭": ("result = k - (k * display / HUNDRED)",
                           "result = display - k"),
    }
    ok = True
    with tempfile.TemporaryDirectory() as tmp:
        for n, (name, (old, new)) in enumerate(mutants.items()):
            assert source.count(old) == 1, f"변이 대상 확인: {name}"
            path = pathlib.Path(tmp) / f"mutant{n}.py"
            path.write_text(source.replace(old, new), encoding="utf-8")
            found = run(oracle, load(path, path.stem), args.seeds, args.length)
            ok &= found is not None
            print(f"{name}: " + (f"검출 (seed {found[0]}, {len(found[1])}개 액션: "
                  f"{' '.join(found[1])})" if found else "놓침"))
    return 0 if ok else 1


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--seeds", type=int, default=500)
    p.add_argument("--start", type=int, default=0)
    p.add_argument("--length", type=int, default=80)
    p.add_argument("--replay")
    p.add_argument("--selftest", action="store_true")
    args = p.parse_args()
    if args.selftest:
        return selftest(args)
    oracle, candidate = load(ORACLE, "oracle"), load(CANDIDATE, "candidate")
    if args.replay:
        saved = json.loads(pathlib.Path(args.replay).read_text(encoding="utf-8"))
        result = compare(oracle, candidate, saved["actions"], every=1)
        print(result or "차이 없음")
        return 1 if result else 0
    found = run(oracle, candidate, args.seeds, args.length, args.start)
    if not found:
        print(f"{args.seeds}개 시드: 차이 없음")
        return 0
    seed, actions, message = found
    name = f"diff_fail_{seed}.json"
    pathlib.Path(name).write_text(json.dumps(
        {"seed": seed, "length": args.length, "actions": actions},
        ensure_ascii=False), encoding="utf-8")
    print(f"seed {seed}: {message}\n액션: {' '.join(actions)}\n저장: {name}")
    return 1


if __name__ == "__main__":
    sys.exit(main())

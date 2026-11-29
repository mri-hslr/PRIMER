"""
verify_pool.py : checks every question in the pool with SymPy.

It does NOT use the code that generated the questions. For each question it
solves the problem again from the `check` data, and compares with the stored
answer. It also makes sure every wrong option really is wrong.

Run from the PRIMER folder:
    python3 content/verify_pool.py              # just report
    python3 content/verify_pool.py --write      # also set verified_by_code in the files
    python3 content/verify_pool.py --selftest   # prove the verifier catches broken answers

Install once:   python3 -m pip install sympy
"""
import argparse
import copy
import glob
import json
import re
import sys
from pathlib import Path

import sympy as sp
from sympy.parsing.sympy_parser import (
    convert_xor, implicit_multiplication, parse_expr, standard_transformations)

x, y, z, k = sp.symbols("x y z k")
TRANSFORMS = standard_transformations + (implicit_multiplication, convert_xor)

REQUIRED = ["id", "concept_id", "difficulty", "is_probe", "question", "answer", "hints",
            "solution", "wrong_options", "check", "verified_by_code"]


# ---------------------------------------------------------------- helpers
def parse(text):
    """'3x(2x - 5)' or '(x - 2)^2' or '3√x' -> a SymPy expression."""
    s = text.replace("√x", "sqrt(x)")
    s = re.sub(r"(?<=[0-9x\)])\(", "*(", s)   # make multiplication explicit: 3( x( )(
    s = s.replace("**(", "*(")
    return parse_expr(s, local_dict={"x": x}, transformations=TRANSFORMS)


def poly(coeffs):
    """[2, -3, 1] -> 2x^2 - 3x + 1 (highest power first)"""
    n = len(coeffs) - 1
    return sum(sp.Integer(c) * x ** (n - i) for i, c in enumerate(coeffs))


def num(text):
    return sp.Rational(text)


def is_number_equal(text, truth):
    return sp.simplify(num(text) - truth) == 0


# --------------------------------------------------- generic answer checks
def number_checks(rec, truth):
    problems = []
    if not is_number_equal(rec["answer"], truth):
        problems.append(f"answer is {rec['answer']} but SymPy gets {truth}")
    for w in rec["wrong_options"]:
        if is_number_equal(w["text"], truth):
            problems.append(f"wrong option {w['text']} ({w['misconception']}) is actually correct")
    return problems


def text_checks(rec, truth):
    problems = []
    if rec["answer"] != truth:
        problems.append(f"answer is '{rec['answer']}' but SymPy gets '{truth}'")
    for w in rec["wrong_options"]:
        if w["text"] == truth:
            problems.append(f"wrong option '{w['text']}' is actually correct")
    return problems


def expression_checks(rec, truth):
    problems = []
    if sp.expand(parse(rec["answer"]) - truth) != 0:
        problems.append(f"answer {rec['answer']} does not expand to {sp.expand(truth)}")
    for w in rec["wrong_options"]:
        if sp.expand(parse(w["text"]) - truth) == 0:
            problems.append(f"wrong option {w['text']} ({w['misconception']}) is actually correct")
    return problems


def completeness_problems(answer_text):
    """'Factorise completely': every bracket must be primitive and irreducible."""
    problems = []
    start = answer_text.find("(")
    if start == -1:
        return ["no brackets in a factorised answer"]
    for group, _power in re.findall(r"\(([^()]*)\)(?:\^(\d+))?", answer_text[start:]):
        content, parts = sp.factor_list(parse(group))
        if abs(content) != 1 or len(parts) != 1 or parts[0][1] != 1:
            problems.append(f"bracket ({group}) can still be factorised")
    return problems


# -------------------------------------------------------- one checker per kind
def check_value(rec):
    c = rec["check"]
    return number_checks(rec, poly(c["coeffs"]).subs(x, c["x"]))


def check_is_polynomial(rec):
    c, problems = rec["check"], []
    try:
        sp.Poly(parse(rec["answer"]), x)
    except sp.PolynomialError:
        problems.append("the answer is not a polynomial")
    for w in rec["wrong_options"]:
        try:
            sp.Poly(parse(w["text"]), x)
            problems.append(f"wrong option {w['text']} is a polynomial")
        except sp.PolynomialError:
            pass
    return problems


def check_coefficient(rec):
    c = rec["check"]
    return number_checks(rec, sp.Poly(poly(c["coeffs"]), x).coeff_monomial(x ** c["power"]))


def check_degree(rec):
    truth = sum(sp.Poly(poly(p), x).degree() for p in rec["check"]["polys"])
    return number_checks(rec, truth)


def check_num_terms(rec):
    names = {1: "monomial", 2: "binomial", 3: "trinomial", 4: "polynomial with four terms"}
    expr = sum(sp.Integer(c) * x ** p for c, p in rec["check"]["terms"])
    return text_checks(rec, names[len(sp.Poly(expr, x).terms())])


def check_degree_name(rec):
    names = {0: "constant", 1: "linear", 2: "quadratic", 3: "cubic"}
    deg = sum(sp.Poly(poly(p), x).degree() for p in rec["check"]["polys"])
    return text_checks(rec, names[deg])


def check_is_zero(rec):
    p, problems = poly(rec["check"]["coeffs"]), []
    if p.subs(x, num(rec["answer"])) != 0:
        problems.append(f"p({rec['answer']}) is not 0")
    for w in rec["wrong_options"]:
        if p.subs(x, num(w["text"])) == 0:
            problems.append(f"wrong option {w['text']} is actually a zero")
    return problems


def check_zero_linear(rec):
    c = rec["check"]
    return number_checks(rec, sp.solve(c["a"] * x + c["b"], x)[0])


def check_poly_op(rec):
    c = rec["check"]
    p, q = poly(c["p"]), poly(c["q"])
    truth = {"add": p + q, "sub": p - q, "mul": p * q}[c["op"]]
    problems = expression_checks(rec, truth)
    if sp.expand(poly(c["answer_coeffs"]) - truth) != 0:
        problems.append("check.answer_coeffs is wrong")
    return problems


def check_expand_power(rec):
    c = rec["check"]
    truth = sp.expand(poly(c["base"]) ** c["power"])
    problems = expression_checks(rec, truth)
    if sp.expand(poly(c["answer_coeffs"]) - truth) != 0:
        problems.append("check.answer_coeffs is wrong")
    return problems


def check_identity_value(rec):
    c = rec["check"]
    roots = sp.solve(z ** 2 - c["s"] * z + c["p"], z)       # real or complex numbers X, Y
    X, Y = (roots[0], roots[1]) if len(roots) > 1 else (roots[0], roots[0])
    truth = sp.simplify(X ** 2 + Y ** 2) if c["target"] == "x^2+y^2" else sp.simplify(X ** 3 + Y ** 3)
    return number_checks(rec, truth)


def check_divide(rec):
    c = rec["check"]
    q, r = sp.div(poly(c["p"]), x - c["a"], x)
    problems = expression_checks(rec, q)
    if r != c["remainder"]:
        problems.append(f"remainder is {c['remainder']} but SymPy gets {r}")
    return problems


def check_remainder(rec):
    c = rec["check"]
    return number_checks(rec, sp.rem(poly(c["p"]), poly(c["divisor"]), x))


def check_is_factor(rec):
    p, problems = poly(rec["check"]["p"]), []
    if sp.rem(p, parse(rec["answer"]), x) != 0:
        problems.append(f"{rec['answer']} is not a factor")
    for w in rec["wrong_options"]:
        if sp.rem(p, parse(w["text"]), x) == 0:
            problems.append(f"wrong option {w['text']} is actually a factor")
    return problems


def check_find_k(rec):
    c = rec["check"]
    sol = sp.solve((x ** 3 + k * x ** 2 + c["m"] * x + c["n"]).subs(x, c["a"]), k)
    return number_checks(rec, sol[0])


def check_factorise(rec):
    c = rec["check"]
    expr = poly(c["expr"])
    problems = []
    if sp.expand(parse(rec["answer"]) - expr) != 0:
        problems.append(f"answer {rec['answer']} does not expand to {sp.expand(expr)}")
    problems += completeness_problems(rec["answer"])
    product = 1
    for f in c["factors"]:
        product *= poly(f)
    if sp.expand(product - expr) != 0:
        problems.append("check.factors do not multiply to the expression")
    for w in rec["wrong_options"]:
        same = sp.expand(parse(w["text"]) - expr) == 0
        # A wrong option may be equal to the expression ONLY if it is not fully factorised
        if same and not completeness_problems(w["text"]):
            problems.append(f"wrong option {w['text']} is also a complete correct factorisation")
    return problems


CHECKERS = {
    "value": check_value, "is_polynomial": check_is_polynomial, "coefficient": check_coefficient,
    "degree": check_degree, "num_terms": check_num_terms, "degree_name": check_degree_name,
    "is_zero": check_is_zero, "zero_linear": check_zero_linear, "poly_op": check_poly_op,
    "expand_power": check_expand_power, "identity_value": check_identity_value,
    "divide": check_divide, "remainder": check_remainder, "is_factor": check_is_factor,
    "find_k": check_find_k, "factorise": check_factorise,
}


# ------------------------------------------------------------ verify a record
def verify_record(rec, known_concepts=None):
    problems = [f"missing field '{f}'" for f in REQUIRED if f not in rec]
    if problems:
        return problems
    if rec["difficulty"] not in ("easy", "medium", "hard"):
        problems.append(f"bad difficulty '{rec['difficulty']}'")
    if known_concepts is not None and rec["concept_id"] not in known_concepts:
        problems.append(f"concept_id '{rec['concept_id']}' is not in the concept map")
    if not rec["id"].startswith(rec["concept_id"] + "."):
        problems.append("id does not start with concept_id")
    if len(rec["hints"]) != 3:
        problems.append("need exactly 3 hints")
    options = [rec["answer"]] + [w["text"] for w in rec["wrong_options"]]
    if len(rec["wrong_options"]) != 3 or len(set(options)) != 4:
        problems.append("need 1 answer + 3 distinct wrong options")
    if any(not w.get("misconception") for w in rec["wrong_options"]):
        problems.append("a wrong option has no misconception tag")
    kind = rec["check"].get("kind")
    if kind not in CHECKERS:
        return problems + [f"unknown check kind '{kind}'"]
    try:
        problems += CHECKERS[kind](rec)
    except Exception as ex:                      # a crash is also a failure
        problems.append(f"checker crashed: {type(ex).__name__}: {ex}")
    return problems


# ----------------------------------------------------------------------- main
def load_concepts(map_dir):
    known = set()
    for f in Path(map_dir).glob("*.json"):
        known |= set(json.load(open(f)).keys())
    return known or None


def run(pools_dir, map_dir, write):
    known = load_concepts(map_dir)
    files = sorted(glob.glob(str(Path(pools_dir) / "*.json")))
    if not files:
        sys.exit(f"no pool files found in {pools_dir}")
    total = bad = 0
    for f in files:
        records = json.load(open(f))
        file_bad = 0
        for rec in records:
            total += 1
            problems = verify_record(rec, known)
            if problems:
                bad += 1
                file_bad += 1
                print(f"FAIL {rec.get('id', '?')}")
                for p in problems:
                    print("      -", p)
            if write:
                rec["verified_by_code"] = not problems
        print(f"{Path(f).name}: {len(records) - file_bad}/{len(records)} ok")
        if write:
            with open(f, "w") as fh:
                json.dump(records, fh, indent=2)
    print(f"\nchecked {total} questions, {bad} failed")
    if write:
        print("verified_by_code written to the files")
    return bad == 0


def selftest(pools_dir, map_dir):
    """Break each answer on purpose (swap it with a wrong option). A good verifier must complain every time."""
    known = load_concepts(map_dir)
    caught = missed = 0
    for f in sorted(glob.glob(str(Path(pools_dir) / "*.json"))):
        for rec in json.load(open(f)):
            broken = copy.deepcopy(rec)
            wrong = broken["wrong_options"][0]
            broken["answer"], wrong["text"] = wrong["text"], rec["answer"]
            if verify_record(broken, known):
                caught += 1
            else:
                missed += 1
                print("NOT CAUGHT:", rec["id"], "| swapped answer:", broken["answer"])
    print(f"selftest: {caught} broken questions caught, {missed} missed")
    return missed == 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--pools", default="content/question_pools")
    ap.add_argument("--maps", default="content/concepts_maps")
    ap.add_argument("--write", action="store_true", help="set verified_by_code in the pool files")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    ok = selftest(a.pools, a.maps) if a.selftest else run(a.pools, a.maps, a.write)
    sys.exit(0 if ok else 1)
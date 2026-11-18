"""
Primer: question pool generator for the Class 9 Polynomials chapter.

Run from the PRIMER folder:   python3 content/build_pool.py

One template function (make_...) per concept. Each template draws random
numbers from a seeded generator and returns ONE question record. generate_pool()
calls a template many times, removes duplicates and adds id / concept_id /
difficulty / flags.  Wrong options always come from a named misconception.
"""
import json
import random
from fractions import Fraction
from math import gcd, isqrt
from pathlib import Path


# ======================================================================
# 1. Small maths helpers (polynomials are lists, highest power first)
#    [2, -3, 1]  means  2x^2 - 3x + 1
# ======================================================================
def terms_to_str(terms):
    """terms = [(coefficient, power), ...] in the order you want them printed."""
    parts = []
    for c, power in terms:
        if c == 0:
            continue
        a = abs(c)
        if power == 0:
            body = str(a)
        else:
            body = ("" if a == 1 else str(a)) + "x" + ("" if power == 1 else f"^{power}")
        if not parts:
            parts.append(("-" if c < 0 else "") + body)
        else:
            parts.append(("- " if c < 0 else "+ ") + body)
    return " ".join(parts) if parts else "0"


def poly_to_str(coeffs):
    n = len(coeffs) - 1
    return terms_to_str([(c, n - i) for i, c in enumerate(coeffs)])


def trim(p):
    i = 0
    while i < len(p) - 1 and p[i] == 0:
        i += 1
    return list(p[i:])


def pad(p, length):
    return [0] * (length - len(p)) + list(p)


def padd(p, q):
    n = max(len(p), len(q))
    return trim([a + b for a, b in zip(pad(p, n), pad(q, n))])


def psub(p, q):
    n = max(len(p), len(q))
    return trim([a - b for a, b in zip(pad(p, n), pad(q, n))])


def pmul(p, q):
    res = [0] * (len(p) + len(q) - 1)
    for i, a in enumerate(p):
        for j, b in enumerate(q):
            res[i + j] += a * b
    return trim(res)


def evaluate(coeffs, x):
    total = 0
    for c in coeffs:
        total = total * x + c
    return total


def terms_to_coeffs(terms):
    top = max(p for _, p in terms)
    coeffs = [0] * (top + 1)
    for c, p in terms:
        coeffs[top - p] += c
    return coeffs


def lin(t):
    """(x - t) as text"""
    return "(" + poly_to_str([1, -t]) + ")"


def signed(s):
    return " - " + s[1:] if s.startswith("-") else " + " + s


def pick_nz(rng, lo, hi):
    return rng.choice([v for v in range(lo, hi + 1) if v != 0])


def rand_coeffs(rng, degree, lo=-5, hi=5, all_nonzero=False):
    lead = pick_nz(rng, lo, hi)
    rest = [pick_nz(rng, lo, hi) if all_nonzero else rng.randint(lo, hi) for _ in range(degree)]
    return [lead] + rest


def reducible_quadratic(c):
    """ax^2 + bx + c splits into integer-coefficient brackets only if b^2 - 4ac is a perfect square."""
    a, b, cc = c
    disc = b * b - 4 * a * cc
    return disc >= 0 and isqrt(disc) ** 2 == disc


def coprime(*nums):
    g = 0
    for n in nums:
        g = gcd(g, abs(n))
    return g == 1


# ======================================================================
# 2. Packaging helpers
# ======================================================================
def package(question, answer, hints, solution, candidates, check):
    """Keep the first 3 DISTINCT wrong options (never equal to the answer).
    Returns None when fewer than 3 exist, so the caller draws new numbers."""
    answer = str(answer)
    seen = {answer}
    wrong = []
    for item in candidates:
        if item is None:
            continue
        text, tag = item
        text = str(text)
        if text not in seen:
            seen.add(text)
            wrong.append({"text": text, "misconception": tag})
    if len(wrong) < 3:
        return None
    return {
        "question": question,
        "answer": answer,
        "hints": hints,
        "solution": solution,
        "wrong_options": wrong[:3],
        "check": check,
    }


def retrying(draw):
    """Turns draw(rng, difficulty) -> record-or-None into a maker that retries."""
    def maker(rng, difficulty):
        for _ in range(300):
            rec = draw(rng, difficulty)
            if rec is not None:
                return rec
        raise RuntimeError(f"{draw.__name__}: no valid {difficulty} question after 300 tries")
    maker.__name__ = draw.__name__
    return maker


def generate_pool(concept_id, maker, per_difficulty, seed):
    rng = random.Random(seed)
    records, seen_q, n = [], set(), 0
    for difficulty, count in per_difficulty.items():
        made, tries = 0, 0
        while made < count:
            tries += 1
            if tries > 1000:
                raise RuntimeError(f"not enough unique {difficulty} questions for {concept_id}")
            rec = maker(rng, difficulty)
            key = rec["question"] + "||" + rec["answer"]
            if key in seen_q:
                continue
            seen_q.add(key)
            n += 1
            made += 1
            rec["id"] = f"{concept_id}.{n:04d}"
            rec["concept_id"] = concept_id
            rec["difficulty"] = difficulty
            rec["is_probe"] = False
            rec["verified_by_code"] = False
            records.append(rec)
    return records


# ======================================================================
# 3. Templates, one per concept
# ======================================================================

# ---- c9.poly.intro --------------------------------------------------
@retrying
def make_intro(rng, difficulty):
    deg = {"easy": 2, "medium": 3, "hard": 4}[difficulty]
    coeffs = rand_coeffs(rng, deg, -9, 9)
    correct = poly_to_str(coeffs)
    a, b, k = pick_nz(rng, 2, 9), pick_nz(rng, 1, 9), rng.randint(2, 4)
    den = (f"{a}/x + {b}", "variable_in_denominator")
    root = (f"{a}√x + {b}", "variable_under_root")
    neg = (f"x^(-{k}) + {b}", "negative_exponent")
    frac = (f"x^(1/{k}) + {a}", "fractional_exponent")
    if difficulty == "easy":
        cands = [den, root, neg]
    elif difficulty == "medium":
        cands = [den, root, neg, frac]
        rng.shuffle(cands)
    else:
        cands = [
            (f"{a}x^3 + {b}x + 1/x", "variable_in_denominator"),
            (f"x^4 - {a}x^(1/2) + {b}", "fractional_exponent"),
            (f"{a}x^2 + x^(-1) + {b}", "negative_exponent"),
        ]
    rec = package(
        "Which of the following is a polynomial in x?",
        correct,
        ["A polynomial can only have whole-number powers of x: 0, 1, 2, 3, ...",
         "Look for x in a denominator, under a root, or with a negative or fractional power.",
         "Pick the expression where none of these appear."],
        f"{correct} has only whole-number powers of x, so it is a polynomial. The other options contain x in a denominator, under a root, or with a negative or fractional power.",
        cands, {"kind": "is_polynomial", "correct": correct})
    if rec:
        rec["check"]["wrong"] = [w["text"] for w in rec["wrong_options"]]
    return rec


# ---- c9.poly.terms_coeff --------------------------------------------
@retrying
def make_terms_coeff(rng, difficulty):
    deg = {"easy": 2, "medium": 3, "hard": 4}[difficulty]
    coeffs = rand_coeffs(rng, deg, -9, 9, all_nonzero=(difficulty == "easy"))
    k = rng.randint(1, deg)
    ans = coeffs[deg - k]
    lower = coeffs[deg - k + 1]
    upper = coeffs[deg - k - 1] if k < deg else None
    cands = [
        (lower, "coefficient_of_next_term"),
        (upper, "coefficient_of_previous_term") if upper is not None else None,
        (k, "exponent_as_coefficient"),
        (-ans, "sign_flipped"),
        (coeffs[-1], "constant_term_as_coefficient"),
        (1, "assumed_coefficient_is_one"),
    ]
    xk = "x" if k == 1 else f"x^{k}"
    sol = (f"The term with {xk} has coefficient {ans}." if ans != 0
           else f"There is no {xk} term, so its coefficient is 0.")
    return package(
        f"What is the coefficient of {xk} in p(x) = {poly_to_str(coeffs)}?",
        ans,
        [f"Find the term that contains {xk}.",
         "The coefficient is the number multiplying it, including its sign.",
         f"If there is no {xk} term at all, the coefficient is 0."],
        sol, cands, {"kind": "coefficient", "coeffs": coeffs, "power": k})


# ---- c9.poly.degree -------------------------------------------------
@retrying
def make_degree(rng, difficulty):
    if difficulty == "hard":
        def factor():
            d = rng.randint(2, 3)
            powers = [d] + rng.sample(range(0, d), rng.randint(1, 2))
            terms = sorted([(pick_nz(rng, -5, 5), p) for p in powers], key=lambda t: -t[1])
            return d, terms
        d1, f1 = factor()
        d2, f2 = factor()
        expr = f"({terms_to_str(f1)})({terms_to_str(f2)})"
        cands = [
            (d1 * d2, "multiplied_degrees"),
            (max(d1, d2), "took_larger_degree"),
            (len(f1) + len(f2), "counted_terms"),
            (d1 + d2 - 1, "off_by_one"),
            (d1 + d2 + 1, "off_by_one"),
        ]
        return package(
            f"What is the degree of the product {expr}? (Do not expand it.)",
            d1 + d2,
            ["Find the degree of each bracket first.",
             "When you multiply, the highest powers multiply, so their exponents add.",
             f"The brackets have degrees {d1} and {d2}."],
            f"The brackets have degrees {d1} and {d2}. In the product the highest term is x^{d1} * x^{d2} = x^{d1 + d2}, so the degree is {d1 + d2}.",
            cands, {"kind": "degree", "polys": [terms_to_coeffs(f1), terms_to_coeffs(f2)]})
    d = rng.randint(2, 4) if difficulty == "easy" else rng.randint(3, 6)
    k = rng.randint(1, 2) if difficulty == "easy" else rng.randint(2, 3)
    powers = [d] + rng.sample(range(0, d), k)
    terms = [(pick_nz(rng, -9, 9), p) for p in powers]
    if difficulty == "easy":
        terms.sort(key=lambda t: -t[1])
    else:
        rng.shuffle(terms)
        if terms[0][1] == d:
            return None
    lead_c = [c for c, p in terms if p == d][0]
    cands = [
        (lead_c, "leading_coefficient_as_degree"),
        (len(terms), "term_count_as_degree"),
        (sum(powers), "sum_of_exponents"),
        (terms[0][1], "first_term_power_as_degree"),
        (d + 1, "counted_constant_term"),
        (min(powers), "lowest_power_as_degree"),
    ]
    return package(
        f"What is the degree of the polynomial {terms_to_str(terms)}?",
        d,
        ["The degree is the highest power of x that appears.",
         "The terms may not be in order. Check every term.",
         "Ignore the coefficients when you look for the highest power."],
        f"The powers of x are {sorted(powers, reverse=True)}. The highest is {d}, so the degree is {d}.",
        cands, {"kind": "degree", "polys": [terms_to_coeffs(terms)]})


# ---- c9.poly.classify_terms -----------------------------------------
NAMES_T = {1: "monomial", 2: "binomial", 3: "trinomial", 4: "polynomial with four terms"}


@retrying
def make_classify_terms(rng, difficulty):
    if difficulty == "hard":
        p, q = rng.sample(range(1, 6), 2)
        a, b, c = pick_nz(rng, -9, 9), pick_nz(rng, -9, 9), pick_nz(rng, -9, 9)
        terms = [(a, p), (b, p), (c, q)]
        if rng.random() < 0.5:
            d = pick_nz(rng, -9, 9)
            terms.append((d, q))
        rng.shuffle(terms)
    else:
        n = rng.randint(1, 3) if difficulty == "easy" else rng.randint(1, 4)
        powers = rng.sample(range(0, 6), n)
        terms = [(pick_nz(rng, -9, 9), p) for p in powers]
        terms.sort(key=lambda t: -t[1])
        if difficulty == "medium":
            rng.shuffle(terms)
    merged = {}
    for c, p in terms:
        merged[p] = merged.get(p, 0) + c
    s = len([c for c in merged.values() if c != 0])
    raw = len(terms)
    if s not in NAMES_T or s == 0:
        return None
    cands = []
    if raw != s:
        cands.append((NAMES_T[raw], "counted_like_terms_separately"))
    for near in (s + 1, s - 1):
        if near in NAMES_T:
            cands.append((NAMES_T[near], "miscounted_terms"))
    cands += [(name, "wrong_name") for name in NAMES_T.values()]
    return package(
        f"Which of these describes the polynomial {terms_to_str(terms)}?",
        NAMES_T[s],
        ["First combine like terms (terms with the same power of x).",
         "Then count the terms that are left. Terms are separated by + or -.",
         "1 term = monomial, 2 = binomial, 3 = trinomial."],
        f"After combining like terms there are {s} term(s), so it is a {NAMES_T[s]}.",
        cands, {"kind": "num_terms", "terms": [[c, p] for c, p in terms]})


# ---- c9.poly.classify_degree ----------------------------------------
NAMES_D = {0: "constant", 1: "linear", 2: "quadratic", 3: "cubic"}


@retrying
def make_classify_degree(rng, difficulty):
    if difficulty == "hard":
        d1, d2 = rng.choice([(1, 1), (1, 2), (2, 1)])
        f1 = rand_coeffs(rng, d1, -5, 5)
        f2 = rand_coeffs(rng, d2, -5, 5)
        deg = d1 + d2
        expr = f"({poly_to_str(f1)})({poly_to_str(f2)})"
        cands = [
            (NAMES_D[max(d1, d2)], "named_by_highest_factor"),
            (NAMES_D[d1], "named_by_first_factor"),
            (NAMES_D[(d1 * d2) % 4], "multiplied_degrees"),
            (NAMES_D[deg - 1], "off_by_one"),
        ] + [(nm, "wrong_name") for nm in NAMES_D.values()]
        return package(
            f"What type of polynomial is {expr}, by degree?",
            NAMES_D[deg],
            ["Find the degree of each bracket.",
             "The degree of a product is the sum of the degrees.",
             "1 = linear, 2 = quadratic, 3 = cubic."],
            f"The brackets have degrees {d1} and {d2}. The product has degree {deg}, so it is {NAMES_D[deg]}.",
            cands, {"kind": "degree_name", "polys": [f1, f2]})
    deg = rng.randint(1, 3) if difficulty == "easy" else rng.randint(0, 3)
    powers = list(range(deg, -1, -1))
    keep = [deg] + [p for p in powers[1:] if rng.random() < 0.6]
    terms = [(pick_nz(rng, -9, 9), p) for p in keep]
    if difficulty == "medium":
        rng.shuffle(terms)
    else:
        terms.sort(key=lambda t: -t[1])
    first_power = terms[0][1]
    cands = [
        (NAMES_D[first_power], "read_degree_from_first_term") if first_power != deg else None,
        (NAMES_D[len(terms)] if len(terms) in NAMES_D else None, "confused_terms_with_degree"),
        (NAMES_D.get(deg + 1), "off_by_one"),
        (NAMES_D.get(deg - 1), "off_by_one"),
    ]
    cands = [c for c in cands if c and c[0]] + [(nm, "wrong_name") for nm in NAMES_D.values()]
    return package(
        f"What type of polynomial is {terms_to_str(terms)}, by degree?",
        NAMES_D[deg],
        ["Find the highest power of x.",
         "Terms may be out of order. Check them all.",
         "0 = constant, 1 = linear, 2 = quadratic, 3 = cubic."],
        f"The highest power of x is {deg}, so it is {NAMES_D[deg]}.",
        cands, {"kind": "degree_name", "polys": [terms_to_coeffs(terms)]})


# ---- c9.poly.zero_of_poly -------------------------------------------
@retrying
def make_zero_of_poly(rng, difficulty):
    if difficulty == "easy":
        roots = rng.sample(range(1, 6), 2)
    elif difficulty == "medium":
        roots = rng.sample([v for v in range(-4, 5) if v != 0], 2)
    else:
        roots = rng.sample([v for v in range(-4, 5) if v != 0], 3)
    coeffs = [1]
    for r in roots:
        coeffs = pmul(coeffs, [1, -r])
    ans = rng.choice(roots)
    raw = [
        (-ans, "sign_flipped"),
        (coeffs[-1], "constant_term_as_zero"),
        (coeffs[-2], "coefficient_as_zero"),
        (ans + 1, "off_by_one"),
        (sum(roots), "sum_of_zeros_as_zero"),
    ]
    cands = [(v, t) for v, t in raw if evaluate(coeffs, v) != 0]
    return package(
        f"Which of the following is a zero of p(x) = {poly_to_str(coeffs)}?",
        ans,
        ["A zero of p(x) is a value of x that makes p(x) equal to 0.",
         "Put each option in place of x and see which one gives 0.",
         "Start with the smaller numbers."],
        f"p({ans}) = {evaluate(coeffs, ans)} = 0, so {ans} is a zero of p(x).",
        cands, {"kind": "is_zero", "coeffs": coeffs, "x": ans})


# ---- c9.poly.zero_linear --------------------------------------------
@retrying
def make_zero_linear(rng, difficulty):
    if difficulty == "easy":
        a = rng.randint(2, 5)
        a = a * rng.choice([1, -1])
        r = pick_nz(rng, -5, 5)
        b = -a * r
    elif difficulty == "medium":
        a = rng.randint(2, 5)
        b = pick_nz(rng, -9, 9)
        if b % a == 0:
            return None
    else:
        a = -rng.randint(2, 6)
        b = pick_nz(rng, -9, 9)
        if b % a == 0:
            return None
    ans = Fraction(-b, a)
    cands = [
        (Fraction(b, a), "forgot_to_change_sign"),
        (-b, "did_not_divide_by_a"),
        (Fraction(-a, b), "inverted_ratio"),
        (Fraction(a, b), "inverted_and_wrong_sign"),
        (b, "constant_term_as_zero"),
    ]
    return package(
        f"Find the zero of the linear polynomial p(x) = {poly_to_str([a, b])}.",
        ans,
        ["The zero is the value of x for which p(x) = 0.",
         "Write ax + b = 0 and move b to the other side.",
         "Then divide both sides by the coefficient of x."],
        f"{poly_to_str([a, b])} = 0 gives {a}x = {-b}, so x = {ans}.",
        cands, {"kind": "zero_linear", "a": a, "b": b})


# ---- c9.poly.add_sub -------------------------------------------------
@retrying
def make_add_sub(rng, difficulty):
    if difficulty == "easy":
        p = rand_coeffs(rng, 2, -9, 9, True)
        q = rand_coeffs(rng, 2, -9, 9, True)
    elif difficulty == "medium":
        p = rand_coeffs(rng, 3, -9, 9)
        q = rand_coeffs(rng, 3, -9, 9)
    else:
        p = rand_coeffs(rng, rng.choice([3, 4]), -9, 9)
        q = rand_coeffs(rng, 3, -9, 9)
    op = rng.choice(["add", "sub"])
    res = padd(p, q) if op == "add" else psub(p, q)
    if all(c == 0 for c in res):
        return None
    if op == "add":
        r2 = res[:]
        r2[-1] = -r2[-1]
        r3 = res[:]
        if len(r3) > 1:
            r3[1] = 0
        cands = [
            (psub(p, q), "subtracted_instead_of_added"),
            (r2, "sign_slip_on_last_term"),
            (r3, "dropped_a_term"),
            (padd(p, q[1:]) if len(q) > 1 else None, "ignored_leading_term_of_second"),
        ]
        text = "p(x) + q(x)"
        hint1 = "Add only like terms: same power of x with same power of x."
    else:
        n = max(len(p), len(q))
        P, Q = pad(p, n), pad(q, n)
        r3 = [a - b for a, b in zip(P, Q)]
        r3[-1] = P[-1] + Q[-1]
        cands = [
            (padd(p, q), "added_instead_of_subtracting"),
            (padd(p, [-q[0]] + q[1:]), "sign_not_distributed"),
            (r3, "sign_not_changed_on_last_term"),
            (psub(q, p), "subtracted_in_wrong_order"),
        ]
        text = "p(x) - q(x)"
        hint1 = "Subtracting means change the sign of every term of q(x), then add."
    cands = [(poly_to_str(trim(c)), t) for c, t in [x for x in cands if x] if any(c)]
    return package(
        f"Find {text}, where p(x) = {poly_to_str(p)} and q(x) = {poly_to_str(q)}.",
        poly_to_str(res),
        [hint1, "Line up the terms by their power of x.", "Check your signs on every term."],
        f"{text} = {poly_to_str(res)}.",
        cands, {"kind": "poly_op", "op": op, "p": p, "q": q, "answer_coeffs": res})


# ---- c9.poly.multiply ------------------------------------------------
@retrying
def make_multiply(rng, difficulty):
    if difficulty == "easy":
        m = pick_nz(rng, -5, 5)
        k = rng.randint(1, 2)
        a, b = pick_nz(rng, -6, 6), pick_nz(rng, -6, 6)
        p, q = [m] + [0] * k, [a, b]
        correct = pmul(p, q)
        cands = [
            (padd(pmul(p, [a, 0]), [b]), "distributed_to_first_term_only"),
            (pmul(p, [a, -b]), "sign_error"),
            ([m + a, m + b] + [0] * k, "coefficients_added_not_multiplied"),
            (padd(p, q), "added_instead_of_multiplied"),
        ]
    elif difficulty == "medium":
        a, c = rng.choice([1, 2, 3]), rng.choice([1, 2, 3])
        b, d = pick_nz(rng, -6, 6), pick_nz(rng, -6, 6)
        p, q = [a, b], [c, d]
        correct = pmul(p, q)
        cands = [
            ([a * c, 0, b * d], "forgot_cross_terms"),
            ([a * c, -(a * d + b * c), b * d], "sign_error_in_middle"),
            ([a * c, a * d, b * d], "missed_one_cross_term"),
            (padd(p, q), "added_instead_of_multiplied"),
        ]
    else:
        a, b = pick_nz(rng, -4, 4), pick_nz(rng, -5, 5)
        c, d, e = pick_nz(rng, -4, 4), pick_nz(rng, -5, 5), pick_nz(rng, -5, 5)
        p, q = [a, b], [c, d, e]
        correct = pmul(p, q)
        cands = [
            (psub(correct, [b * d, 0]), "missed_a_product"),
            (psub(correct, [2 * b * e]), "sign_slip_in_constant"),
            (padd(pmul([a, 0], q), [b]), "distributed_only_first_term"),
            (padd(p, q), "added_instead_of_multiplied"),
        ]
    cands = [(poly_to_str(trim(c)), t) for c, t in cands]
    return package(
        f"Expand: ({poly_to_str(p)})({poly_to_str(q)})" if difficulty != "easy"
        else f"Expand: {poly_to_str(p)}({poly_to_str(q)})",
        poly_to_str(correct),
        ["Multiply every term of the first bracket by every term of the second.",
         "Then add the like terms.",
         "Take care with minus signs."],
        f"Multiplying term by term and adding like terms gives {poly_to_str(correct)}.",
        cands, {"kind": "poly_op", "op": "mul", "p": p, "q": q, "answer_coeffs": correct})


# ---- c9.poly.identities_square --------------------------------------
@retrying
def make_identities_square(rng, difficulty):
    if difficulty == "hard":
        s, p = rng.randint(3, 12), rng.randint(-6, 12)
        ans = s * s - 2 * p
        cands = [
            (s * s - p, "forgot_to_double_xy"),
            (s * s + 2 * p, "sign_error"),
            (s * s, "ignored_xy"),
            (s - 2 * p, "forgot_to_square_the_sum"),
        ]
        return package(
            f"If x + y = {s} and xy = {p}, find the value of x^2 + y^2.",
            ans,
            ["Use (x + y)^2 = x^2 + 2xy + y^2.",
             "Rearrange to get x^2 + y^2.",
             "x^2 + y^2 = (x + y)^2 - 2xy."],
            f"x^2 + y^2 = (x + y)^2 - 2xy = {s}^2 - 2({p}) = {ans}.",
            cands, {"kind": "identity_value", "s": s, "p": p, "target": "x^2+y^2"})
    a = 1 if difficulty == "easy" else rng.randint(2, 4)
    b = rng.randint(1, 9)
    form = rng.choice(["sq", "diff"])
    if form == "sq":
        sgn = rng.choice([1, -1])
        base = [a, sgn * b]
        correct = [a * a, 2 * sgn * a * b, b * b]
        cands = [
            ([a * a, 0, b * b], "forgot_middle_term"),
            ([a * a, sgn * a * b, b * b], "middle_term_not_doubled"),
            ([a * a, -2 * sgn * a * b, b * b], "wrong_sign_of_middle_term"),
            ([a * a, 2 * sgn * a * b, -b * b], "sign_error_on_last_term"),
            ([a, 2 * sgn * a * b, b * b] if a > 1 else None, "a_not_squared"),
        ]
        question = f"Expand: ({poly_to_str(base)})^2"
        p, q = base, base
    else:
        p, q = [a, b], [a, -b]
        correct = [a * a, 0, -b * b]
        cands = [
            ([a * a, 0, b * b], "sign_error_difference"),
            ([a, 0, -b * b] if a > 1 else None, "a_not_squared"),
            ([a * a, 0, -b], "b_not_squared"),
            ([a * a, -2 * a * b, b * b], "used_square_identity"),
            ([a * a, 2 * a * b, b * b], "used_square_identity"),
        ]
        question = f"Expand: ({poly_to_str(p)})({poly_to_str(q)})"
    cands = [(poly_to_str(trim(c)), t) for c, t in [x for x in cands if x[0] is not None]]
    return package(
        question, poly_to_str(correct),
        ["Match it with an identity: (a + b)^2, (a - b)^2 or (a + b)(a - b).",
         "(a + b)^2 = a^2 + 2ab + b^2, (a - b)^2 = a^2 - 2ab + b^2, (a + b)(a - b) = a^2 - b^2.",
         "Square the first term and the last term. Do not forget the middle term in a square."],
        f"Using the identity, the result is {poly_to_str(correct)}.",
        cands, {"kind": "poly_op", "op": "mul", "p": p, "q": q, "answer_coeffs": correct})


# ---- c9.poly.identities_cubic ---------------------------------------
@retrying
def make_identities_cubic(rng, difficulty):
    if difficulty == "hard":
        s, p = rng.randint(2, 6), rng.randint(-5, 9)
        ans = s ** 3 - 3 * p * s
        cands = [
            (s ** 3 - 3 * p, "forgot_to_multiply_by_s"),
            (s ** 3 + 3 * p * s, "sign_error"),
            (s ** 3, "ignored_xy"),
            (s ** 3 - p * s, "forgot_the_3"),
        ]
        return package(
            f"If x + y = {s} and xy = {p}, find the value of x^3 + y^3.",
            ans,
            ["Start from (x + y)^3 = x^3 + y^3 + 3xy(x + y).",
             "Rearrange to get x^3 + y^3.",
             "x^3 + y^3 = (x + y)^3 - 3xy(x + y)."],
            f"x^3 + y^3 = (x + y)^3 - 3xy(x + y) = {s}^3 - 3({p})({s}) = {ans}.",
            cands, {"kind": "identity_value", "s": s, "p": p, "target": "x^3+y^3"})
    a = 1 if difficulty == "easy" else rng.randint(2, 3)
    b = rng.choice([v for v in range(-4, 5) if v != 0])
    base = [a, b]
    correct = pmul(pmul(base, base), base)
    cands = [
        ([a ** 3, 0, 0, b ** 3], "forgot_middle_terms"),
        ([a ** 3, a * a * b, a * b * b, b ** 3], "forgot_the_3"),
        ([a ** 3, 3 * a * a * b, 3 * a * b, b ** 3], "b_not_squared"),
        ([a ** 3, 3 * a * a * b, -3 * a * b * b, b ** 3], "wrong_sign_in_middle"),
        ([a, 3 * a * a * b, 3 * a * b * b, b ** 3] if a > 1 else None, "a_not_cubed"),
    ]
    cands = [(poly_to_str(trim(c)), t) for c, t in [x for x in cands if x[0] is not None]]
    return package(
        f"Expand: ({poly_to_str(base)})^3",
        poly_to_str(correct),
        ["Use (a + b)^3 = a^3 + 3a^2 b + 3ab^2 + b^3.",
         "Here a is the x-part and b is the number. Keep b's sign with b.",
         "Cube both parts, and do not forget the two middle terms."],
        f"Using the cube identity, the result is {poly_to_str(correct)}.",
        cands, {"kind": "expand_power", "base": base, "power": 3, "answer_coeffs": correct})


# ---- c9.poly.long_division ------------------------------------------
def synth(coeffs, a):
    q = [coeffs[0]]
    for c in coeffs[1:-1]:
        q.append(c + a * q[-1])
    r = coeffs[-1] + a * q[-1]
    return q, r


@retrying
def make_long_division(rng, difficulty):
    if difficulty == "easy":
        deg, a = 2, rng.randint(1, 3)
    elif difficulty == "medium":
        deg, a = 3, pick_nz(rng, -3, 3)
    else:
        deg, a = rng.choice([3, 4]), pick_nz(rng, -4, 4)
    coeffs = rand_coeffs(rng, deg, -5, 5)
    q, r = synth(coeffs, a)
    wrong_sign = synth(coeffs, -a)[0]
    no_mult = [coeffs[0]]
    for c in coeffs[1:-1]:
        no_mult.append(c + no_mult[-1])
    mixed = q[:-1] + [r]
    cands = [
        (poly_to_str(wrong_sign), "used_wrong_sign_of_a"),
        (poly_to_str(no_mult), "forgot_to_multiply_by_a"),
        (poly_to_str(mixed), "remainder_mixed_into_quotient"),
        (poly_to_str(coeffs[:-1]), "ignored_a"),
    ]
    return package(
        f"Divide p(x) = {poly_to_str(coeffs)} by ({poly_to_str([1, -a])}). What is the quotient?",
        poly_to_str(q),
        ["Divide the leading term of p(x) by x to get the first term of the quotient.",
         "Multiply the divisor by that term, subtract, and bring down the next term.",
         f"Using synthetic division with {a}: each new number = coefficient + {a} * (previous result)."],
        f"Dividing gives quotient {poly_to_str(q)} and remainder {r}.",
        cands, {"kind": "divide", "p": coeffs, "a": a, "quotient": q, "remainder": r})


# ---- c9.poly.remainder_theorem --------------------------------------
@retrying
def make_remainder_theorem(rng, difficulty):
    if difficulty == "easy":
        deg, root, divisor = 2, Fraction(rng.randint(1, 4)), None
    elif difficulty == "medium":
        deg, root = 3, Fraction(-rng.randint(1, 4))
    else:
        deg = 3
        bb = rng.randint(2, 3)
        aa = pick_nz(rng, -5, 5)
        if not coprime(aa, bb):
            return None
        root = Fraction(aa, bb)
    coeffs = rand_coeffs(rng, deg, -5, 5)
    ans = evaluate(coeffs, root)
    if difficulty == "hard":
        divisor = [bb, -aa]
        cands = [
            (evaluate(coeffs, -root), "wrong_sign_of_root"),
            (evaluate(coeffs, Fraction(bb, aa)), "inverted_root"),
            (evaluate(coeffs, Fraction(aa)), "forgot_to_divide_by_b"),
            (coeffs[-1], "constant_term_as_remainder"),
        ]
    else:
        divisor = [1, -int(root)]
        cands = [
            (evaluate(coeffs, -root), "used_wrong_sign_of_root"),
            (coeffs[-1], "constant_term_as_remainder"),
            (evaluate(coeffs, 1), "sum_of_coefficients_as_remainder"),
            (coeffs[0], "leading_coefficient_as_remainder"),
        ]
    return package(
        f"Find the remainder when p(x) = {poly_to_str(coeffs)} is divided by ({poly_to_str(divisor)}).",
        ans,
        ["Use the Remainder Theorem: the remainder is p at the value that makes the divisor zero.",
         "Set the divisor equal to 0 and find x.",
         "Put that value of x in p(x)."],
        f"Setting {poly_to_str(divisor)} = 0 gives x = {root}. The remainder is p({root}) = {ans}.",
        cands, {"kind": "remainder", "p": coeffs, "divisor": divisor})


# ---- c9.poly.factor_theorem -----------------------------------------
@retrying
def make_factor_theorem(rng, difficulty):
    if difficulty == "hard":
        a = pick_nz(rng, -3, 3)
        k = pick_nz(rng, -6, 6)
        m = rng.randint(-6, 6)
        n = -(a ** 3 + k * a * a + m * a)
        tail_terms = [t for t in [(m, 1), (n, 0)] if t[0] != 0]
        tail = signed(terms_to_str(tail_terms)) if tail_terms else ""
        poly = f"x^3 + kx^2{tail}"
        cands = [
            (-k, "sign_error"),
            (Fraction(a ** 3 + m * a - n, a * a), "used_x_plus_a"),
            (Fraction(-(a ** 3 + m * a + n), a), "forgot_to_square_a"),
            (Fraction(-(m * a + n), a * a), "dropped_cubic_term"),
        ]
        return package(
            f"If ({poly_to_str([1, -a])}) is a factor of p(x) = {poly}, find the value of k.",
            k,
            ["If (x - a) is a factor, then p(a) = 0.",
             f"Put x = {a} in p(x) and set it equal to 0.",
             "Solve the equation you get for k."],
            f"p({a}) = 0 gives {a ** 3} + k({a * a}) + ({m * a}) + ({n}) = 0, so k = {k}.",
            cands, {"kind": "find_k", "a": a, "m": m, "n": n, "answer_k": k})
    nroots = 2 if difficulty == "easy" else 3
    pool = [v for v in range(-4, 5) if v != 0]
    roots = rng.sample(pool, nroots)
    coeffs = [1]
    for r in roots:
        coeffs = pmul(coeffs, [1, -r])
    ans = rng.choice(roots)
    raw = [
        (-ans, "sign_flipped"),
        (coeffs[-1], "constant_term_as_root"),
        (coeffs[1], "coefficient_as_root"),
        (ans + 1, "off_by_one"),
        (sum(roots), "sum_of_roots_as_root"),
    ]
    cands = [(lin(v), t) for v, t in raw if v != 0 and evaluate(coeffs, v) != 0]
    return package(
        f"Which of the following is a factor of p(x) = {poly_to_str(coeffs)}?",
        lin(ans),
        ["By the Factor Theorem, (x - a) is a factor when p(a) = 0.",
         "For a factor (x - a) test p(a). For (x + a) test p(-a).",
         "Try the small values first."],
        f"p({ans}) = {evaluate(coeffs, ans)}, so {lin(ans)} is a factor.",
        cands, {"kind": "is_factor", "p": coeffs, "root": ans})


# ---- c9.poly.factor_common ------------------------------------------
def gcf_str(g, k):
    return ("" if g == 1 else str(g)) + ("" if k == 0 else ("x" if k == 1 else f"x^{k}"))


@retrying
def make_factor_common(rng, difficulty):
    if difficulty == "easy":
        k, g, n = 0, rng.randint(2, 9), 2
    elif difficulty == "medium":
        k = rng.choice([0, 1])
        g = rng.randint(2, 6) if k == 0 else rng.randint(1, 6)
        n = rng.choice([2, 3])
    else:
        k, g, n = rng.randint(1, 2), rng.randint(2, 9), 3
    inner = [pick_nz(rng, -6, 6) for _ in range(n)]
    if not coprime(*inner):
        return None
    if n == 3 and reducible_quadratic(inner):      # otherwise it is not factorised "completely"
        return None
    expr = pmul([g] + [0] * k, inner)
    answer = f"{gcf_str(g, k)}({poly_to_str(inner)})"
    small = next((p for p in range(2, g + 1) if g % p == 0), None)
    flipped = inner[:-1] + [-inner[-1]]
    cands = [
        (f"{gcf_str(g, 0)}({poly_to_str(inner + [0] * k)})", "took_out_only_the_number"),
        (f"{gcf_str(1, k)}({poly_to_str([g * c for c in inner])})" if k else None, "took_out_only_x"),
        (f"{gcf_str(small, k)}({poly_to_str([(g // small) * c for c in inner])})"
         if small and small != g else None, "did_not_take_out_greatest_number"),
        (f"{gcf_str(g, k)}({poly_to_str(flipped)})", "wrong_sign_inside_bracket"),
        (f"{gcf_str(g, k - 1)}({poly_to_str(inner + [0])})" if k else None, "took_out_smaller_power_of_x"),
        (f"{gcf_str(g, k)}({poly_to_str([inner[0]] + [g * c for c in inner[1:]])})", "divided_only_the_first_term"),
        (f"{gcf_str(g, k)}({poly_to_str(inner[:-1] + [g * inner[-1]])})", "forgot_to_divide_last_term"),
    ]
    cands = [c for c in cands if c and c[0]]
    return package(
        f"Factorise completely: {poly_to_str(expr)}",
        answer,
        ["Find the greatest common factor of the numbers.",
         "Also look for the lowest power of x that every term has.",
         "Write the common factor outside and divide each term by it."],
        f"The common factor is {gcf_str(g, k) or '1'}. Dividing each term by it gives {answer}.",
        cands, {"kind": "factorise", "expr": expr, "factors": [[g] + [0] * k, inner]})


# ---- c9.poly.factor_quadratic ---------------------------------------
def pairs_str(pairs):
    return "".join("(" + poly_to_str([a, b]) + ")" for a, b in pairs)


def expand_pairs(pairs):
    out = [1]
    for a, b in pairs:
        out = pmul(out, [a, b])
    return out


@retrying
def make_factor_quadratic(rng, difficulty):
    if difficulty in ("easy", "medium"):
        if difficulty == "easy":
            r, s = rng.randint(1, 6), rng.randint(1, 6)
        else:
            r, s = pick_nz(rng, -8, 8), pick_nz(rng, -8, 8)
        pairs = sorted([(1, r), (1, s)])
        expr = expand_pairs(pairs)
        c = expr[-1]
        raw = [
            ([(1, -r), (1, -s)], "sign_flipped"),
            ([(1, r + 1), (1, s - 1)], "right_sum_wrong_product"),
            ([(1, c), (1, 1)], "constant_and_one"),
            ([(1, r), (1, -s)], "one_sign_flipped"),
            ([(1, -r), (1, s)], "one_sign_flipped"),
        ]
    else:
        p, rr = rng.choice([1, 2, 3]), rng.choice([1, 2, 3])
        if p == 1 and rr == 1:
            return None
        q, s = pick_nz(rng, -6, 6), pick_nz(rng, -6, 6)
        if not (coprime(p, q) and coprime(rr, s)):
            return None
        pairs = sorted([(p, q), (rr, s)])
        expr = expand_pairs(pairs)
        raw = [
            ([(p, s), (rr, q)], "constants_swapped"),
            ([(p, -q), (rr, -s)], "signs_flipped"),
            ([(1, q), (1, s)], "dropped_leading_coefficients"),
            ([(p, -q), (rr, s)], "one_sign_flipped"),
            ([(p, q), (rr, -s)], "one_sign_flipped"),
        ]
    cands = []
    for pr, tag in raw:
        if expand_pairs(sorted(pr)) != expr:
            cands.append((pairs_str(sorted(pr)), tag))
    return package(
        f"Factorise: {poly_to_str(expr)}",
        pairs_str(pairs),
        ["Find two numbers whose product is the constant term (times the x^2 coefficient) and whose sum is the x coefficient.",
         "Split the middle term using those two numbers, then group.",
         "Expand your answer to check it."],
        f"{poly_to_str(expr)} = {pairs_str(pairs)}.",
        cands, {"kind": "factorise", "expr": expr, "factors": [[a, b] for a, b in pairs]})


# ---- c9.poly.factor_by_identities -----------------------------------
@retrying
def make_factor_by_identities(rng, difficulty):
    if difficulty == "hard":
        a, b = rng.choice([1, 2]), rng.randint(1, 3)
        if not coprime(a, b):
            return None
        expr = [a ** 4, 0, 0, 0, -b ** 4]
        A, Bq = poly_to_str([a * a, 0, b * b]), poly_to_str([a * a, 0, -b * b])
        answer = f"({poly_to_str([a, -b])})({poly_to_str([a, b])})({A})"
        cands = [
            (f"({Bq})({A})", "did_not_factor_fully"),
            (f"({poly_to_str([a, -b])})({poly_to_str([a, b])})({Bq})", "sign_slip_in_last_factor"),
            (f"({poly_to_str([a, -b])})^2({A})", "used_square_identity"),
            (f"({poly_to_str([a * a, 0, -b])})({poly_to_str([a * a, 0, b])})", "did_not_square_root_properly"),
        ]
        factors = [[a, -b], [a, b], [a * a, 0, b * b]]
    else:
        a = 1 if difficulty == "easy" else rng.randint(2, 4)
        b = rng.randint(1, 9)
        if not coprime(a, b):      # otherwise a number is still common and it is not fully factorised
            return None
        if rng.choice(["sq", "diff"]) == "sq":
            sgn = rng.choice([1, -1])
            expr = [a * a, 2 * sgn * a * b, b * b]
            answer = f"({poly_to_str([a, sgn * b])})^2"
            cands = [
                (f"({poly_to_str([a, -sgn * b])})^2", "sign_of_middle_term_ignored"),
                (f"({poly_to_str([a, -b])})({poly_to_str([a, b])})", "used_difference_of_squares"),
                (f"({poly_to_str([a, b * b * sgn])})^2", "did_not_root_the_constant"),
                (f"({poly_to_str([a * a, sgn * b])})^2", "did_not_root_the_coefficient"),
            ]
            factors = [[a, sgn * b], [a, sgn * b]]
        else:
            expr = [a * a, 0, -b * b]
            answer = f"({poly_to_str([a, -b])})({poly_to_str([a, b])})"
            cands = [
                (f"({poly_to_str([a, -b])})^2", "used_square_identity"),
                (f"({poly_to_str([a, b])})^2", "used_square_identity"),
                (f"({poly_to_str([a, -b * b])})({poly_to_str([a, b * b])})", "did_not_root_the_constant"),
                (f"({poly_to_str([a * a, -b])})({poly_to_str([a * a, b])})", "did_not_root_the_coefficient"),
            ]
            factors = [[a, -b], [a, b]]
    return package(
        f"Factorise completely: {poly_to_str(expr)}",
        answer,
        ["Check whether it matches a^2 + 2ab + b^2, a^2 - 2ab + b^2 or a^2 - b^2.",
         "Take the square root of the first and the last term to find a and b.",
         "For a difference of squares: a^2 - b^2 = (a - b)(a + b). Check that nothing can be factorised further."],
        f"Using the identity, {poly_to_str(expr)} = {answer}.",
        cands, {"kind": "factorise", "expr": expr, "factors": factors})


# ---- c9.poly.factor_cubic -------------------------------------------
@retrying
def make_factor_cubic(rng, difficulty):
    if difficulty == "easy":
        roots = rng.sample(range(1, 6), 3)
    elif difficulty == "medium":
        roots = rng.sample([v for v in range(-4, 5) if v != 0], 3)
    else:
        roots = [pick_nz(rng, -5, 5) for _ in range(3)]
        if len(set(roots)) == 3:
            return None
    roots = sorted(roots)
    expr = pmul(pmul([1, -roots[0]], [1, -roots[1]]), [1, -roots[2]])
    answer = "".join(lin(t) for t in roots)
    r, s, t = roots
    cands = [
        ("".join(lin(-x) for x in sorted(roots)), "signs_of_roots_flipped"),
        ("".join(lin(x) for x in sorted([-r, s, t])), "one_sign_flipped"),
        ("".join(lin(x) for x in sorted([r, s, t + 1])), "wrong_third_root"),
        (f"{lin(r)}({poly_to_str(pmul([1, -s], [1, -t]))})", "did_not_factor_fully"),
    ]
    return package(
        f"Factorise completely: {poly_to_str(expr)}",
        answer,
        ["Try small values x = 1, -1, 2, -2 ... until p(x) = 0.",
         "By the Factor Theorem, if p(a) = 0 then (x - a) is a factor. Divide to get a quadratic.",
         "Factorise the quadratic too, so that nothing can be factorised further."],
        f"{poly_to_str(expr)} = {answer}.",
        cands, {"kind": "factorise", "expr": expr, "factors": [[1, -x] for x in roots]})


# ---- c9.poly.value_at_point  (the one you already ran) --------------
@retrying
def make_value_at_point(rng, difficulty):
    settings = {
        "easy": {"degree": 2, "x_range": (1, 3)},
        "medium": {"degree": rng.choice([2, 3]), "x_range": (-3, 3)},
        "hard": {"degree": 3, "x_range": (-4, 4)},
    }[difficulty]
    degree = settings["degree"]
    lo, hi = settings["x_range"]
    lead = rng.choice([c for c in range(-5, 6) if c != 0])
    coeffs = [lead] + [rng.randint(-5, 5) for _ in range(degree)]
    x = rng.choice([v for v in range(lo, hi + 1) if v != 0])
    answer = evaluate(coeffs, x)
    n = degree
    forgot_x = sum(c * x ** (n - i) for i, c in enumerate(coeffs) if n - i != 1) + coeffs[n - 1]
    doubled = sum(c * ((n - i) * x if n - i >= 2 else x ** (n - i)) for i, c in enumerate(coeffs))
    wrong_sign = evaluate(coeffs, -x)
    return package(
        f"Find the value of p(x) = {poly_to_str(coeffs)} at x = {x}.",
        answer,
        [f"Replace every x in the polynomial with {x}.",
         "Put brackets around negative numbers and work out powers first.",
         f"The first term is {coeffs[0]} * ({x})^{degree} = {coeffs[0] * x ** degree}."],
        f"Put x = {x} in p(x) and simplify: p({x}) = {answer}.",
        [(forgot_x, "forgot_to_multiply_x"), (doubled, "power_treated_as_multiply"),
         (wrong_sign, "wrong_sign_of_x")],
        {"kind": "value", "coeffs": coeffs, "x": x})


# ======================================================================
# 4. Registry and main
# ======================================================================
TEMPLATES = [
    ("c9.poly.intro", make_intro),
    ("c9.poly.terms_coeff", make_terms_coeff),
    ("c9.poly.degree", make_degree),
    ("c9.poly.classify_terms", make_classify_terms),
    ("c9.poly.classify_degree", make_classify_degree),
    ("c9.poly.value_at_point", make_value_at_point),
    ("c9.poly.zero_of_poly", make_zero_of_poly),
    ("c9.poly.zero_linear", make_zero_linear),
    ("c9.poly.add_sub", make_add_sub),
    ("c9.poly.multiply", make_multiply),
    ("c9.poly.identities_square", make_identities_square),
    ("c9.poly.identities_cubic", make_identities_cubic),
    ("c9.poly.long_division", make_long_division),
    ("c9.poly.remainder_theorem", make_remainder_theorem),
    ("c9.poly.factor_theorem", make_factor_theorem),
    ("c9.poly.factor_common", make_factor_common),
    ("c9.poly.factor_quadratic", make_factor_quadratic),
    ("c9.poly.factor_by_identities", make_factor_by_identities),
    ("c9.poly.factor_cubic", make_factor_cubic),
]
PLAN = {"easy": 3, "medium": 4, "hard": 3}


def build_all(out_dir="content/question_pools", map_dir="content/concepts_maps", base_seed=1000):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    known = set()
    for f in Path(map_dir).glob("*.json"):
        known |= set(json.load(open(f)).keys())
    total = 0
    for i, (cid, maker) in enumerate(TEMPLATES):
        if known and cid not in known:
            print("WARNING: concept id not in concept map:", cid)
        pool = generate_pool(cid, maker, PLAN, seed=base_seed + i)
        with open(out / (cid.replace(".", "_") + ".json"), "w") as f:
            json.dump(pool, f, indent=2)
        total += len(pool)
        print(f"{cid}: {len(pool)} questions")
    if known:
        missing = known - {c for c, _ in TEMPLATES}
        print("concepts with no template yet:", sorted(missing) or "none")
    print("total:", total)


if __name__ == "__main__":
    build_all()
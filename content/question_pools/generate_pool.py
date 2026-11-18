import json
import random


def poly_to_str(coeffs):
    """coeffs[0] is the highest power. [2, -3, 1] -> '2x^2 - 3x + 1'"""
    n = len(coeffs) - 1
    parts = []
    for i, c in enumerate(coeffs):
        if c == 0:
            continue
        power = n - i
        a = abs(c)
        if power == 0:
            body = str(a)
        else:
            body = ("" if a == 1 else str(a)) + "x" + ("" if power == 1 else f"^{power}")
        if not parts:
            parts.append(("-" if c < 0 else "") + body)
        else:
            parts.append(("- " if c < 0 else "+ ") + body)
    return " ".join(parts)


def evaluate(coeffs, x):
    total = 0
    for c in coeffs:
        total = total * x + c
    return total


def make_value_at_point(rng, difficulty):
    settings = {
        "easy":   {"degree": 2, "x_range": (1, 3)},
        "medium": {"degree": rng.choice([2, 3]), "x_range": (-3, 3)},
        "hard":   {"degree": 3, "x_range": (-4, 4)},
    }[difficulty]
    degree = settings["degree"]
    lo, hi = settings["x_range"]

    for _ in range(100):
        lead = rng.choice([c for c in range(-5, 6) if c != 0])
        coeffs = [lead] + [rng.randint(-5, 5) for _ in range(degree)]
        x = rng.choice([v for v in range(lo, hi + 1) if v != 0])
        answer = evaluate(coeffs, x)

        n = degree
        # (a) forgot to multiply the x-term by x
        forgot_x = sum(c * x ** (n - i) for i, c in enumerate(coeffs) if n - i != 1) \
            + (coeffs[n - 1] if n >= 1 else 0)
        # (b) x^p treated as p*x
        doubled = sum(c * ((n - i) * x if n - i >= 2 else x ** (n - i)) for i, c in enumerate(coeffs))
        # (c) used -x instead of x
        wrong_sign = evaluate(coeffs, -x)

        candidates = [
            (forgot_x, "forgot_to_multiply_x"),
            (doubled, "power_treated_as_multiply"),
            (wrong_sign, "wrong_sign_of_x"),
        ]
        wrong, seen = [], {answer}
        for value, tag in candidates:
            if value not in seen:
                seen.add(value)
                wrong.append({"text": str(value), "misconception": tag})
        if len(wrong) == 3:
            break
    else:
        raise RuntimeError("could not make 3 distinct wrong options")

    return {
        "question": f"Find the value of p(x) = {poly_to_str(coeffs)} at x = {x}.",
        "answer": str(answer),
        "hints": [
            f"Replace every x in the polynomial with {x}.",
            "Put brackets around negative numbers and work out powers first.",
            f"The first term is {coeffs[0]} * ({x})^{degree} = {coeffs[0] * x ** degree}.",
        ],
        "solution": f"Put x = {x} in p(x) and simplify: p({x}) = {answer}.",
        "wrong_options": wrong,
        "check": {"kind": "value", "coeffs": coeffs, "x": x},
    }


def generate_pool(concept_id, maker, per_difficulty, seed):
    rng = random.Random(seed)
    records, seen_q, n = [], set(), 0
    for difficulty, count in per_difficulty.items():
        made, tries = 0, 0
        while made < count:
            tries += 1
            if tries > 1000:
                raise RuntimeError(f"not enough unique {difficulty} questions")
            rec = maker(rng, difficulty)
            if rec["question"] in seen_q:
                continue
            seen_q.add(rec["question"])
            n += 1
            made += 1
            rec["id"] = f"{concept_id}.{n:04d}"
            rec["concept_id"] = concept_id
            rec["difficulty"] = difficulty
            rec["is_probe"] = False
            rec["verified_by_code"] = False
            records.append(rec)
    return records


if __name__ == "__main__":
    pool = generate_pool("c9.poly.value_at_point", make_value_at_point,
                         {"easy": 3, "medium": 4, "hard": 3}, seed=7)
    with open("content/question_pools/c9_poly_value_at_point.json", "w") as f:
        json.dump(pool, f, indent=2)
    print(len(pool), "questions written")
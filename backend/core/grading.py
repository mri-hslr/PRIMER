
import re
import math
from decimal import Decimal, InvalidOperation
import ast
from fractions import Fraction

def normalize_answer(answer: str) -> str:
    """
    Normalize harmless formatting differences in a student's answer.
    """
    if not isinstance(answer, str):
        raise TypeError("Answer must be a string.")

    answer = answer.strip().lower()

    # Normalize common mathematical symbols.
    answer = answer.replace("−", "-")
    answer = answer.replace("×", "*")
    answer = answer.replace("÷", "/")
    answer = answer.replace("²", "^2")
    answer = answer.replace("³", "^3")

    # Remove whitespace.
    answer = re.sub(r"\s+", "", answer)

    return answer


def parse_numeric_answer(answer: str) -> Decimal | None:
    """
    Parse a simple numeric answer safely.

    Accepts:
        4
        -8
        2.5
        3/4

    Rejects:
        Python expressions
        Arbitrary code
        Unsupported mathematical expressions
    """
    normalized = normalize_answer(answer)

    # Integer or decimal.
    if re.fullmatch(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)", normalized):
        try:
            return Decimal(normalized)
        except InvalidOperation:
            return None

    # Simple fraction.
    match = re.fullmatch(
        r"([+-]?(?:\d+(?:\.\d*)?|\.\d+))/(\d+(?:\.\d*)?|\.\d+)",
        normalized
    )

    if match:
        try:
            numerator = Decimal(match.group(1))
            denominator = Decimal(match.group(2))

            if denominator == 0:
                return None

            return numerator / denominator
        except InvalidOperation:
            return None

    return None


def _parse_fraction_answer(answer: str) -> Fraction | None:
    """Parse a simple integer, decimal, or fraction exactly."""
    if not isinstance(answer, str) or len(answer) > 128:
        return None
    normalized = normalize_answer(answer)
    number = r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)"
    try:
        if re.fullmatch(number, normalized):
            return Fraction(normalized)
        match = re.fullmatch(rf"({number})/({number})", normalized)
        if match:
            denominator = Fraction(match.group(2))
            if denominator == 0:
                return None
            return Fraction(match.group(1)) / denominator
    except (ValueError, ZeroDivisionError, OverflowError):
        return None
    return None

def grade_numeric(student_answer: str, expected_answer) -> bool:
    """Compare numeric answers exactly, including rational remainders."""
    student_value = _parse_fraction_answer(student_answer)
    if student_value is None:
        return False
    try:
        return student_value == Fraction(str(expected_answer))
    except (ValueError, TypeError, ZeroDivisionError, OverflowError):
        return False

def evaluate_polynomial(coefficients: list, x: Decimal) -> Decimal:
    """
    Evaluate a polynomial using Horner's method.

    Coefficients must be in descending-power order.
    Example: [2, 3, 4] represents 2x² + 3x + 4.
    """

    result = Decimal("0")

    for coefficient in coefficients:
        result = result * x + Decimal(str(coefficient))

    return result

def grade_value(student_answer: str, check: dict) -> bool:
    """Grade a polynomial value question using exact rational arithmetic."""
    try:
        x = Fraction(str(check["x"]))
        result = Fraction(0)
        for coefficient in check["coeffs"]:
            result = result * x + Fraction(str(coefficient))
        return grade_numeric(student_answer, result)
    except (KeyError, TypeError, ValueError, ZeroDivisionError, OverflowError):
        return False

def grade_remainder(student_answer: str, check: dict) -> bool:
    """Grade a remainder question exactly using the Remainder Theorem."""
    try:
        divisor = check["divisor"]
        if len(divisor) != 2:
            return False
        a, b = Fraction(str(divisor[0])), Fraction(str(divisor[1]))
        if a == 0:
            return False
        root = -b / a
        result = Fraction(0)
        for coefficient in check["p"]:
            result = result * root + Fraction(str(coefficient))
        return grade_numeric(student_answer, result)
    except (KeyError, TypeError, ValueError, ZeroDivisionError, OverflowError):
        return False

def grade_is_zero(student_answer: str, check: dict) -> bool:
    """Check that the submitted value is the specified zero of a polynomial."""
    try:
        student_value = _parse_fraction_answer(student_answer)
        if student_value is None or student_value != Fraction(str(check["x"])):
            return False
        result = Fraction(0)
        for coefficient in check["coeffs"]:
            result = result * student_value + Fraction(str(coefficient))
        return result == 0
    except (KeyError, TypeError, ValueError, ZeroDivisionError, OverflowError):
        return False

def polynomial_degree(coefficients: list) -> int:
    """
    Find the degree of a polynomial.

    Coefficients are stored in descending-power order.
    """
    for index, coefficient in enumerate(coefficients):
        if Decimal(str(coefficient)) != 0:
            return len(coefficients) - index - 1

    raise ValueError("Zero polynomial has undefined degree.")


def grade_degree(student_answer: str, check: dict) -> bool:
    """
    Grade polynomial degree questions.

    Supports both individual polynomials and products
    of multiple polynomials.
    """
    polynomials = check["polys"]

    try:
        expected_degree = sum(
            polynomial_degree(poly)
            for poly in polynomials
        )
    except ValueError:
        return False

    return grade_numeric(student_answer, expected_degree)
def grade_coefficient(student_answer: str, check: dict) -> bool:
    """
    Grade a question asking for a specific polynomial coefficient.
    """

    coeffs = check["coeffs"]
    power = check["power"]

    if not isinstance(power, int) or power < 0:
        return False

    if power >= len(coeffs):
        expected = 0
    else:
        index = len(coeffs) - power - 1
        expected = coeffs[index]

    return grade_numeric(student_answer, expected)
def grade_zero_linear(student_answer: str, check: dict) -> bool:
    """Grade a zero of ax + b using exact rational arithmetic."""
    try:
        a = Fraction(str(check["a"]))
        b = Fraction(str(check["b"]))
        if a == 0:
            return False
        expected = -b / a
        return grade_numeric(student_answer, expected)
    except (KeyError, TypeError, ValueError, ZeroDivisionError, OverflowError):
        return False

# ============================================================
# SAFE POLYNOMIAL EXPRESSION PARSER
# ============================================================

def _clean_poly(poly):
    """Remove zero coefficients from a polynomial dictionary."""
    return {
        power: coefficient
        for power, coefficient in poly.items()
        if coefficient != 0
    }


def _add_poly(a, b):
    result = dict(a)

    for power, coefficient in b.items():
        result[power] = result.get(power, Fraction(0)) + coefficient

    return _clean_poly(result)


def _negate_poly(poly):
    return {power: -coefficient for power, coefficient in poly.items()}


def _subtract_poly(a, b):
    return _add_poly(a, _negate_poly(b))


def _multiply_poly(a, b):
    result = {}

    for power_a, coefficient_a in a.items():
        for power_b, coefficient_b in b.items():
            power = power_a + power_b

            if power > 20:
                raise ValueError("Polynomial degree limit exceeded.")

            result[power] = (
                result.get(power, Fraction(0))
                + coefficient_a * coefficient_b
            )

    return _clean_poly(result)


def _power_poly(poly, exponent):
    if not isinstance(exponent, int) or not 0 <= exponent <= 12:
        raise ValueError("Unsupported polynomial exponent.")

    result = {0: Fraction(1)}

    for _ in range(exponent):
        result = _multiply_poly(result, poly)

    return result


def _evaluate_ast(node):
    """
    Convert a restricted Python AST into a polynomial dictionary.

    Dictionary format:
        {power: coefficient}

    Example:
        2x^2 + 3x + 4
        becomes {2: 2, 1: 3, 0: 4}
    """

    if isinstance(node, ast.Constant):
        if isinstance(node.value, bool):
            raise ValueError("Boolean values are not allowed.")

        if isinstance(node.value, (int, float)):
            return {0: Fraction(str(node.value))}

        raise ValueError("Unsupported constant.")

    if isinstance(node, ast.Name):
        if node.id != "x":
            raise ValueError("Only variable x is supported.")

        return {1: Fraction(1)}

    if isinstance(node, ast.UnaryOp):
        value = _evaluate_ast(node.operand)

        if isinstance(node.op, ast.UAdd):
            return value

        if isinstance(node.op, ast.USub):
            return _negate_poly(value)

        raise ValueError("Unsupported unary operator.")

    if isinstance(node, ast.BinOp):
        left = _evaluate_ast(node.left)
        right = _evaluate_ast(node.right)

        if isinstance(node.op, ast.Add):
            return _add_poly(left, right)

        if isinstance(node.op, ast.Sub):
            return _subtract_poly(left, right)

        if isinstance(node.op, ast.Mult):
            return _multiply_poly(left, right)

        if isinstance(node.op, ast.Div):
            if len(right) > 1 or right.get(0, Fraction(0)) == 0:
                raise ValueError("Division by non-constant is not supported.")

            divisor = right[0]
            return {
                power: coefficient / divisor
                for power, coefficient in left.items()
            }

        if isinstance(node.op, ast.Pow):
            if len(right) != 1 or 0 not in right:
                raise ValueError("Exponent must be a constant integer.")

            exponent = right[0]

            if exponent.denominator != 1:
                raise ValueError("Exponent must be an integer.")

            return _power_poly(left, int(exponent))

        raise ValueError("Unsupported mathematical operator.")

    raise ValueError("Unsupported expression syntax.")


def _parse_polynomial(answer):
    """
    Safely parse a polynomial expression.

    Supports:
        2x^2 + 3x + 4
        x**2 - 6
        (x - 8)(x + 8)
        2(x + 3)
        x^2 / 2

    Returns:
        (polynomial_dictionary, AST)
        or None if invalid.
    """

    if not isinstance(answer, str):
        return None

    if not answer.strip() or len(answer) > 256:
        return None

    expression = normalize_answer(answer)

    # Convert caret notation to Python power notation.
    expression = expression.replace("^", "**")

    # Insert multiplication where students commonly omit it.
    expression = re.sub(r"(?<=\d)(?=x)", "*", expression)
    expression = re.sub(r"(?<=\d)(?=\()", "*", expression)
    expression = re.sub(r"(?<=x)(?=\()", "*", expression)
    expression = re.sub(r"(?<=\))(?=[x\d(])", "*", expression)

    try:
        tree = ast.parse(expression, mode="eval")
        if sum(1 for _ in ast.walk(tree)) > 100:
            return None
        polynomial = _clean_poly(_evaluate_ast(tree.body))

        return polynomial, tree

    except (SyntaxError, ValueError, TypeError, ZeroDivisionError, OverflowError, RecursionError):
        return None


def _coefficients_to_poly(coefficients):
    """Convert descending-order coefficients into a polynomial dictionary."""

    result = {}

    for index, coefficient in enumerate(coefficients):
        power = len(coefficients) - index - 1
        value = Fraction(str(coefficient))

        if value != 0:
            result[power] = value

    return result


def _same_polynomial(a, b):
    return _clean_poly(a) == _clean_poly(b)


def polynomial_answers_equal(left: str, right: str) -> bool:
    """Compare two supported polynomial expressions without grading either."""
    parsed_left = _parse_polynomial(left)
    parsed_right = _parse_polynomial(right)
    return bool(
        parsed_left is not None
        and parsed_right is not None
        and _same_polynomial(parsed_left[0], parsed_right[0])
    )


def _polynomial_degree(poly):
    nonzero_powers = [
        power for power, coefficient in poly.items()
        if coefficient != 0
    ]

    if not nonzero_powers:
        return -1

    return max(nonzero_powers)


def _count_nonconstant_factors(node):
    """
    Count non-constant factors in a multiplication expression.

    Used to reject an expanded polynomial when the question
    specifically asks for factorisation.
    """

    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mult):
        return (
            _count_nonconstant_factors(node.left)
            + _count_nonconstant_factors(node.right)
        )

    poly = _evaluate_ast(node)

    return 1 if _polynomial_degree(poly) > 0 else 0


# ============================================================
# 1. POLYNOMIAL OPERATIONS
# ============================================================

def grade_poly_op(student_answer: str, check: dict) -> bool:
    """Grade polynomial addition/subtraction questions."""

    parsed = _parse_polynomial(student_answer)

    if parsed is None:
        return False

    try:
        expected = _coefficients_to_poly(check["answer_coeffs"])
        return _same_polynomial(parsed[0], expected)

    except (KeyError, TypeError, ValueError, ZeroDivisionError):
        return False


# ============================================================
# 2. DEGREE CLASSIFICATION
# ============================================================

def grade_degree_name(student_answer: str, check: dict) -> bool:
    """Grade questions asking for the name of a polynomial degree."""

    degree_names = {
        0: "constant",
        1: "linear",
        2: "quadratic",
        3: "cubic",
        4: "quartic",
        5: "quintic",
    }

    try:
        degree = sum(
            polynomial_degree(poly)
            for poly in check["polys"]
        )

        expected = degree_names.get(degree, f"degree {degree}")

        return normalize_answer(student_answer) == expected

    except (KeyError, TypeError, ValueError):
        return False


# ============================================================
# 3. NUMBER OF TERMS
# ============================================================

def grade_num_terms(student_answer: str, check: dict) -> bool:
    """Combine like powers before classifying the polynomial's term count."""
    names = {1: "monomial", 2: "binomial", 3: "trinomial"}
    try:
        combined = {}
        for coefficient, power in check["terms"]:
            if not isinstance(power, int) or isinstance(power, bool) or power < 0:
                return False
            combined[power] = combined.get(power, Fraction(0)) + Fraction(str(coefficient))
        count = sum(1 for coefficient in combined.values() if coefficient != 0)
        expected = names.get(count)
        return expected is not None and normalize_answer(student_answer) == expected
    except (KeyError, TypeError, ValueError, ZeroDivisionError):
        return False

def _factor_nodes(node):
    """Flatten multiplication and integer powers into individual factors."""
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mult):
        return _factor_nodes(node.left) + _factor_nodes(node.right)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Pow):
        if not isinstance(node.right, ast.Constant):
            raise ValueError("Factor exponent must be constant.")
        exponent = node.right.value
        if not isinstance(exponent, int) or isinstance(exponent, bool) or not 1 <= exponent <= 12:
            raise ValueError("Invalid factor exponent.")
        return _factor_nodes(node.left) * exponent
    return [node]


def _poly_key(poly):
    """Return a stable, hashable representation of a polynomial."""
    return tuple(sorted(_clean_poly(poly).items()))


# ============================================================
# 4. FACTORISATION
# ============================================================

def _normalise_factor_multiset(factors):
    """Canonicalise factors while allowing non-zero scalar redistribution.

    Examples treated as equivalent:
        3*x*(x - 4)
        (3*x)*(x - 4)
        (-x + 4)*(-x - 4)  # the two negative units cancel

    Each non-monomial factor is made monic. Its leading coefficient is moved
    into one accumulated scalar/monomial factor. This preserves the product
    while making factor comparisons independent of where non-zero constants
    or signs were distributed.
    """
    scalar_monomial = {0: Fraction(1)}
    canonical_factors = []

    for factor in factors:
        cleaned = _clean_poly(factor)
        if not cleaned:
            return []

        # A single-term polynomial is a monomial (including a constant).
        if len(cleaned) == 1:
            scalar_monomial = _multiply_poly(scalar_monomial, cleaned)
            continue

        # Make each non-monomial factor monic and move its leading
        # coefficient into the accumulated scalar/monomial factor.
        leading_power = max(cleaned)
        leading_coefficient = cleaned[leading_power]
        scalar_monomial = _multiply_poly(
            scalar_monomial,
            {0: leading_coefficient},
        )
        monic_factor = {
            power: coefficient / leading_coefficient
            for power, coefficient in cleaned.items()
        }
        canonical_factors.append(monic_factor)

    if scalar_monomial != {0: Fraction(1)} or not canonical_factors:
        canonical_factors.append(scalar_monomial)

    return sorted(map(_poly_key, canonical_factors))


def grade_factorise(student_answer: str, check: dict) -> bool:
    """Require polynomial equivalence and the expected factor multiset."""
    parsed = _parse_polynomial(student_answer)
    if parsed is None:
        return False
    try:
        expected_poly = _coefficients_to_poly(check["expr"])
        if not _same_polynomial(parsed[0], expected_poly):
            return False

        expected_factors = [
            _coefficients_to_poly(factor) for factor in check["factors"]
        ]
        submitted_factors = [
            _evaluate_ast(node) for node in _factor_nodes(parsed[1].body)
        ]

        # A non-monomial factor with integer content greater than one is not
        # completely factorised (for example, 3x - 12 still has a common 3).
        # Keep scalar redistribution available as a separate scalar factor.
        for factor in submitted_factors:
            cleaned = _clean_poly(factor)
            if len(cleaned) > 1:
                denominator = 1
                for coefficient in cleaned.values():
                    denominator = math.lcm(denominator, coefficient.denominator)
                integer_coefficients = [abs(int(value * denominator)) for value in cleaned.values()]
                content = math.gcd(*integer_coefficients) if integer_coefficients else 1
                if content != 1:
                    return False

        return (
            _normalise_factor_multiset(submitted_factors)
            == _normalise_factor_multiset(expected_factors)
        )
    except (KeyError, TypeError, ValueError, ZeroDivisionError):
        return False

# ============================================================
# 5. FACTOR THEOREM
# ============================================================

def grade_is_factor(student_answer: str, check: dict) -> bool:
    """Check whether the submitted linear expression is the required factor."""

    parsed = _parse_polynomial(student_answer)

    if parsed is None:
        return False

    try:
        root = Fraction(str(check["root"]))

        expected = {
            1: Fraction(1),
            0: -root,
        }

        return _same_polynomial(parsed[0], expected)

    except (KeyError, TypeError, ValueError, ZeroDivisionError):
        return False


# ============================================================
# 6. FIND K
# ============================================================

def grade_find_k(student_answer: str, check: dict) -> bool:
    """Grade questions asking for an unknown polynomial coefficient k."""

    try:
        return grade_numeric(
            student_answer,
            check["answer_k"]
        )

    except (KeyError, TypeError, ValueError):
        return False


# ============================================================
# 7. EXPANSION OF POWERS
# ============================================================

def grade_expand_power(student_answer: str, check: dict) -> bool:
    """Grade expansion questions using expected coefficients."""

    parsed = _parse_polynomial(student_answer)

    if parsed is None:
        return False

    try:
        expected = _coefficients_to_poly(check["answer_coeffs"])
        return _same_polynomial(parsed[0], expected)

    except (KeyError, TypeError, ValueError):
        return False


# ============================================================
# 8. ALGEBRAIC IDENTITY VALUE
# ============================================================

def grade_identity_value(student_answer: str, check: dict) -> bool:
    """Grade identities derivable from s=x+y and p=xy."""
    try:
        s_value = Fraction(str(check["s"]))
        p_value = Fraction(str(check["p"]))
        target = check["target"]
        if target == "x^2+y^2":
            expected = s_value**2 - 2 * p_value
        elif target == "x^3+y^3":
            expected = s_value**3 - 3 * p_value * s_value
        else:
            # x^3-y^3 is not determined by s and p alone.
            return False
        return grade_numeric(student_answer, expected)
    except (KeyError, TypeError, ValueError, ZeroDivisionError):
        return False

# ============================================================
# 9. POLYNOMIAL CLASSIFICATION
# ============================================================

def grade_is_polynomial(student_answer: str, check: dict) -> bool:
    """
    Grade selection of a valid polynomial expression.

    Compare against the correct option stored in check_payload.
    """

    try:
        submitted = normalize_answer(student_answer)
        correct = normalize_answer(check["correct"])

        return submitted == correct

    except (KeyError, TypeError, ValueError):
        return False


# ============================================================
# 10. POLYNOMIAL DIVISION
# ============================================================

def grade_divide(student_answer: str, check: dict) -> bool:
    """Grade polynomial division by comparing quotient expressions."""

    parsed = _parse_polynomial(student_answer)

    if parsed is None:
        return False

    try:
        expected = _coefficients_to_poly(check["quotient"])
        return _same_polynomial(parsed[0], expected)

    except (KeyError, TypeError, ValueError):
        return False
def grade_answer(student_answer: str, check: dict) -> bool:
    """Dispatch to the appropriate deterministic grader; fail closed on bad input."""
    if not isinstance(student_answer, str) or not isinstance(check, dict):
        return False
    kind = check.get("kind")
    graders = {
        "poly_op": grade_poly_op,
        "degree_name": grade_degree_name,
        "num_terms": grade_num_terms,
        "degree": grade_degree,
        "factorise": grade_factorise,
        "is_factor": grade_is_factor,
        "find_k": grade_find_k,
        "expand_power": grade_expand_power,
        "identity_value": grade_identity_value,
        "is_polynomial": grade_is_polynomial,
        "divide": grade_divide,
        "remainder": grade_remainder,
        "coefficient": grade_coefficient,
        "value": grade_value,
        "zero_linear": grade_zero_linear,
        "is_zero": grade_is_zero,
    }
    grader = graders.get(kind)
    if grader is None:
        return False
    try:
        return bool(grader(student_answer, check))
    except Exception:
        return False


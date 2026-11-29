import { IntroductionToPolynomials } from "./introduction-to-polynomials"
import { TermsAndCoefficients } from "./terms-and-coefficients"
import { DegreeOfAPolynomial } from "./degree-of-a-polynomial"
import { ClassificationByNumberOfTerms } from "./classification-by-number-of-terms"
import { ClassificationByDegree } from "./classification-by-degree"
import { ValueAtAPoint } from "./value-at-a-point"
import { ZeroOfAPolynomial } from "./zero-of-a-polynomial"
import { ZeroOfALinearPolynomial } from "./zero-of-a-linear-polynomial"
import { PolynomialAdditionAndSubtraction } from "./polynomial-addition-and-subtraction"
import { PolynomialMultiplication } from "./polynomial-multiplication"
import { AlgebraicIdentitiesSquares } from "./algebraic-identities-squares"
import { AlgebraicIdentitiesCubes } from "./algebraic-identities-cubes"
import { PolynomialLongDivision } from "./polynomial-long-division"
import { RemainderTheorem } from "./remainder-theorem"
import { FactorTheorem } from "./factor-theorem"
import { CommonFactorisation } from "./common-factorisation"
import { QuadraticFactorisation } from "./quadratic-factorisation"
import { FactorisationUsingIdentities } from "./factorisation-using-identities"
import { CubicFactorisation } from "./cubic-factorisation"

export const LANDMARKS = {
  "c9.poly.intro": IntroductionToPolynomials,
  "c9.poly.terms_coeff": TermsAndCoefficients,
  "c9.poly.degree": DegreeOfAPolynomial,
  "c9.poly.classify_terms": ClassificationByNumberOfTerms,
  "c9.poly.classify_degree": ClassificationByDegree,
  "c9.poly.value_at_point": ValueAtAPoint,
  "c9.poly.zero_of_poly": ZeroOfAPolynomial,
  "c9.poly.zero_linear": ZeroOfALinearPolynomial,
  "c9.poly.add_sub": PolynomialAdditionAndSubtraction,
  "c9.poly.multiply": PolynomialMultiplication,
  "c9.poly.identities_square": AlgebraicIdentitiesSquares,
  "c9.poly.identities_cubic": AlgebraicIdentitiesCubes,
  "c9.poly.long_division": PolynomialLongDivision,
  "c9.poly.remainder_theorem": RemainderTheorem,
  "c9.poly.factor_theorem": FactorTheorem,
  "c9.poly.factor_common": CommonFactorisation,
  "c9.poly.factor_quadratic": QuadraticFactorisation,
  "c9.poly.factor_by_identities": FactorisationUsingIdentities,
  "c9.poly.factor_cubic": CubicFactorisation,
} as const

import { Fragment, useMemo } from "react"
import katex from "katex"

const expressionPattern = /(\$\$[\s\S]+?\$\$|\$[^$\n]+\$|\\\[[\s\S]+?\\\]|\\\([\s\S]+?\\\))/g
const plainPolynomialPattern = /(?<![\p{L}\w])(?:[+-]?\s*\d*\s*[a-z](?:\s*\^\s*\(?-?\d+\)?)?)(?:\s*[+-]\s*(?:\d*\s*)?[a-z]?(?:\s*\^\s*\(?-?\d+\)?)?)+(?![\p{L}\w])/giu
const plainPolynomialSplitPattern = new RegExp(`(${plainPolynomialPattern.source})`, plainPolynomialPattern.flags)

function toRenderParts(text: string) {
  return text.split(expressionPattern).flatMap((part) => {
    if (isMathExpression(part)) return [part]
    return part.split(plainPolynomialSplitPattern).map((piece) => {
      plainPolynomialPattern.lastIndex = 0
      if (!plainPolynomialPattern.test(piece)) return piece
      return `$${piece.replace(/([a-z])\^\(?(-?\d+)\)?/gi, "$1^{$2}")}$`
    })
  })
}

function isMathExpression(value: string) {
  return (value.startsWith("$$") && value.endsWith("$$"))
    || (value.startsWith("$") && value.endsWith("$") && value.length > 2)
    || (value.startsWith("\\[") && value.endsWith("\\]"))
    || (value.startsWith("\\(") && value.endsWith("\\)"))
}

function getExpression(value: string) {
  if (value.startsWith("$$")) return { expression: value.slice(2, -2), displayMode: true }
  if (value.startsWith("\\[")) return { expression: value.slice(2, -2), displayMode: true }
  if (value.startsWith("\\(")) return { expression: value.slice(2, -2), displayMode: false }
  return { expression: value.slice(1, -1), displayMode: false }
}

/** Render only explicit TeX delimiters; plain API text remains ordinary React text. */
export function RichMath({ children, className }: { children: string; className?: string }) {
  const parts = useMemo(() => toRenderParts(children), [children])
  return (
    <span className={className}>
      {parts.map((part, index) => {
        if (!isMathExpression(part)) return <Fragment key={`${index}-${part}`}>{part}</Fragment>
        const { expression, displayMode } = getExpression(part)
        const html = katex.renderToString(expression, {
          displayMode,
          throwOnError: false,
          trust: false,
          strict: "ignore",
        })
        return <span key={`${index}-${part}`} className={displayMode ? "rich-math-display" : "rich-math-inline"} dangerouslySetInnerHTML={{ __html: html }} />
      })}
    </span>
  )
}

import { useMemo, useRef, useState, type PointerEvent, type WheelEvent } from "react"
import { motion, useReducedMotion } from "motion/react"
import {
  ArrowDownRight,
  ArrowRight,
  Check,
  Compass,
  LockKeyhole,
  Minus,
  Plus,
  RotateCcw,
  Sparkles,
  Waypoints,
} from "lucide-react"
import type { LearningConcept } from "@/lib/types"

type RegionId = "foundations" | "evaluation" | "operations" | "identities" | "theorems" | "factorisation" | "other"
type Region = { id: RegionId; title: string; subtitle: string; tone: string; cx: number; cy: number }
type Point = { x: number; y: number; concept: LearningConcept }
type Camera = { x: number; y: number; width: number; height: number }

const WORLD = { width: 1500, height: 900 }
const INITIAL_CAMERA: Camera = { x: 0, y: 0, ...WORLD }
const MIN_CAMERA_WIDTH = 620

const regions: Region[] = [
  { id: "foundations", title: "Foundations of form", subtitle: "Terms · coefficients · degree", tone: "moss", cx: 255, cy: 227 },
  { id: "evaluation", title: "Values & zeros", subtitle: "Evaluate · investigate", tone: "blue", cx: 750, cy: 227 },
  { id: "theorems", title: "Remainders & theorems", subtitle: "Follow what a value reveals", tone: "ochre", cx: 1245, cy: 227 },
  { id: "operations", title: "Polynomial operations", subtitle: "Combine · multiply · divide", tone: "coral", cx: 255, cy: 665 },
  { id: "identities", title: "Patterns & identities", subtitle: "Recognise a useful form", tone: "lilac", cx: 750, cy: 665 },
  { id: "factorisation", title: "Factor landscapes", subtitle: "Find the structure inside", tone: "rose", cx: 1245, cy: 665 },
  { id: "other", title: "More to explore", subtitle: "Another connected idea", tone: "moss", cx: 750, cy: 445 },
]

// Region assignment is presentation metadata for the seeded polynomial atlas.
// It never changes concept IDs, statuses, availability, or prerequisite data.
const regionByConcept: Partial<Record<string, RegionId>> = {
  "c9.poly.intro": "foundations",
  "c9.poly.terms_coeff": "foundations",
  "c9.poly.degree": "foundations",
  "c9.poly.classify_terms": "foundations",
  "c9.poly.classify_degree": "foundations",
  "c9.poly.value_at_point": "evaluation",
  "c9.poly.zero_of_poly": "evaluation",
  "c9.poly.zero_linear": "evaluation",
  "c9.poly.add_sub": "operations",
  "c9.poly.multiply": "operations",
  "c9.poly.long_division": "operations",
  "c9.poly.identities_square": "identities",
  "c9.poly.identities_cubic": "identities",
  "c9.poly.remainder_theorem": "theorems",
  "c9.poly.factor_theorem": "theorems",
  "c9.poly.factor_common": "factorisation",
  "c9.poly.factor_quadratic": "factorisation",
  "c9.poly.factor_by_identities": "factorisation",
  "c9.poly.factor_cubic": "factorisation",
}

const regionById = new Map(regions.map((region) => [region.id, region]))

const statusCopy: Record<LearningConcept["status"], string> = {
  available: "Ready to explore",
  not_explored: "Prerequisites first",
  learning: "In progress",
  needs_reinforcement: "Worth revisiting",
  estimated_strong: "Estimated strong",
}

function wrapName(name: string, maxLength = 21) {
  const words = name.split(/\s+/)
  const lines: string[] = []
  let line = ""
  words.forEach((word) => {
    if (line && `${line} ${word}`.length > maxLength) {
      lines.push(line)
      line = word
    } else {
      line = line ? `${line} ${word}` : word
    }
  })
  if (line) lines.push(line)
  return lines.slice(0, 2)
}

function pointsForConcepts(concepts: LearningConcept[]): { points: Point[]; grouped: Map<RegionId, LearningConcept[]> } {
  const grouped = new Map<RegionId, LearningConcept[]>()
  concepts.forEach((concept) => {
    const regionId = regionByConcept[concept.concept_id] ?? "other"
    grouped.set(regionId, [...(grouped.get(regionId) ?? []), concept])
  })

  const positions = [
    { x: -106, y: -40 }, { x: 54, y: -40 },
    { x: -106, y: 43 }, { x: 54, y: 43 },
    { x: -26, y: 98 },
  ]
  const points = [...grouped.entries()].flatMap(([regionId, items]) => {
    const region = regionById.get(regionId)!
    return items.map((concept, index) => {
      const local = positions[index] ?? { x: ((index % 2) ? 54 : -106), y: 126 + Math.floor(index / 2) * 90 }
      return { concept, x: region.cx + local.x, y: region.cy + local.y }
    })
  })
  return { points, grouped }
}

function territoryPath(region: Region) {
  const variations: Record<RegionId, string> = {
    foundations: "M -198 -80 C -176 -144 -105 -162 -48 -140 C 2 -166 82 -154 137 -124 C 194 -94 206 -32 184 19 C 209 81 165 141 101 150 C 46 174 -25 151 -73 159 C -137 177 -194 129 -206 76 C -229 21 -219 -34 -198 -80 Z",
    evaluation: "M -205 -65 C -184 -131 -109 -160 -50 -137 C 17 -158 91 -148 151 -115 C 198 -84 204 -14 184 31 C 202 88 156 145 94 153 C 36 166 -37 150 -91 160 C -148 160 -201 120 -211 63 C -228 13 -220 -31 -205 -65 Z",
    operations: "M -201 -75 C -168 -139 -103 -147 -43 -136 C 14 -161 84 -147 143 -119 C 193 -89 202 -28 186 20 C 211 78 168 137 103 151 C 43 173 -25 154 -79 160 C -142 174 -190 130 -205 76 C -223 22 -220 -34 -201 -75 Z",
    identities: "M -198 -70 C -177 -133 -104 -159 -46 -138 C 13 -153 88 -146 145 -115 C 195 -81 206 -21 185 25 C 202 84 159 143 98 151 C 38 169 -31 147 -85 160 C -145 165 -199 123 -209 68 C -225 16 -215 -34 -198 -70 Z",
    theorems: "M -202 -72 C -176 -138 -110 -153 -47 -137 C 12 -165 89 -147 144 -117 C 196 -88 207 -26 184 21 C 208 77 165 139 103 150 C 42 169 -28 152 -80 159 C -141 174 -195 128 -207 74 C -226 20 -219 -31 -202 -72 Z",
    factorisation: "M -200 -75 C -174 -137 -108 -154 -48 -138 C 11 -161 85 -147 141 -118 C 195 -87 205 -26 185 23 C 207 81 161 139 98 152 C 38 170 -31 150 -83 160 C -145 170 -194 127 -207 73 C -226 22 -218 -32 -200 -75 Z",
    other: "M -200 -75 C -174 -137 -108 -154 -48 -138 C 11 -161 85 -147 141 -118 C 195 -87 205 -26 185 23 C 207 81 161 139 98 152 C 38 170 -31 150 -83 160 C -145 170 -194 127 -207 73 C -226 22 -218 -32 -200 -75 Z",
  }
  return variations[region.id]
}

function connectionPath(from: Point, to: Point) {
  const bend = Math.max(-42, Math.min(42, (to.x - from.x) * 0.12))
  const middleX = (from.x + to.x) / 2 + bend
  const middleY = (from.y + to.y) / 2 + (to.x > from.x ? -24 : 24)
  return `M ${from.x} ${from.y} Q ${middleX} ${middleY} ${to.x} ${to.y}`
}

function StatusGlyph({ status }: { status: LearningConcept["status"] }) {
  if (status === "estimated_strong") return <path d="m-6 0 4 4 8-9" className="atlas-glyph-check" />
  if (status === "needs_reinforcement") return <path d="M-6 0h12M0-6v12" className="atlas-glyph-revisit" />
  if (status === "not_explored") return <><rect x="-5" y="-1" width="10" height="8" rx="2" className="atlas-glyph-lock" /><path d="M-3-1v-3a3 3 0 0 1 6 0v3" className="atlas-glyph-lock" /></>
  if (status === "learning") return <><circle r="7" className="atlas-glyph-learning" /><circle r="2" className="atlas-glyph-core" /></>
  return <><circle r="7" className="atlas-glyph-available" /><circle r="2" className="atlas-glyph-core" /></>
}

function ConceptLandmark({ point, selected, onSelect }: { point: Point; selected: boolean; onSelect: (concept: LearningConcept) => void }) {
  const lines = wrapName(point.concept.name)
  return (
    <g
      className={`atlas-landmark atlas-landmark-${point.concept.status}${selected ? " is-selected" : ""}`}
      transform={`translate(${point.x} ${point.y})`}
      role="button"
      tabIndex={0}
      aria-label={`${point.concept.name}. ${statusCopy[point.concept.status]}.${point.concept.available ? " Available to explore." : " Prerequisites first."}`}
      aria-pressed={selected}
      onClick={(event) => { event.stopPropagation(); onSelect(point.concept) }}
      onPointerDown={(event) => event.stopPropagation()}
      onKeyDown={(event) => {
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault()
          onSelect(point.concept)
        }
      }}
    >
      <circle className="atlas-landmark-halo" r="20" />
      <circle className="atlas-landmark-body" r="14" />
      <g className="atlas-status-glyph"><StatusGlyph status={point.concept.status} /></g>
      {point.concept.estimated_understanding !== null && <circle className="atlas-estimate-orbit" r="18" pathLength="100" strokeDasharray={`${Math.round(point.concept.estimated_understanding * 100)} 100`} transform="rotate(-90)" />}
      <text className="atlas-concept-name" textAnchor="middle" y="39">
        {lines.map((line, index) => <tspan key={`${point.concept.concept_id}-${index}`} x="0" dy={index === 0 ? 0 : 14}>{line}</tspan>)}
      </text>
      <text className="atlas-concept-state" textAnchor="middle" y={39 + lines.length * 14 + 2}>{statusCopy[point.concept.status]}</text>
    </g>
  )
}

function RegionShape({ region, count }: { region: Region; count: number }) {
  return (
    <g className={`atlas-region atlas-region-${region.tone}`} transform={`translate(${region.cx} ${region.cy})`} aria-hidden="true">
      <path className="atlas-island-shadow" d={territoryPath(region)} transform="translate(0 9)" />
      <path className="atlas-island" d={territoryPath(region)} />
      <path className="atlas-contour contour-a" d="M-167-61 C-124-117-58-122-11-107 50-125 120-99 153-66 177-34 167 2 148 26 170 70 132 112 83 120 35 137-15 117-64 128-113 135-159 104-171 64-187 21-183-17-167-61Z" />
      <path className="atlas-contour contour-b" d="M-137-48 C-102-91-50-98-8-84 44-102 102-82 131-53 148-25 143 4 126 27 145 59 115 92 76 100 33 113-12 97-52 105-91 111-130 88-142 54-154 18-151-14-137-48Z" />
      <path className="atlas-contour contour-c" d="M-103-35 C-75-65-40-71-5-60 35-73 79-61 104-38 119-16 115 8 101 28 114 49 91 73 63 79 30 90-4 77-34 83-64 87-95 70-106 43-115 16-114-10-103-35Z" />
      <path className="atlas-region-mark" d="M-164-95c11-15 20-17 28-6-8 12-17 15-28 6Zm10 13c8-12 16-15 23-9" />
      <text className="atlas-region-title" x="0" y="-117" textAnchor="middle">{region.title}</text>
      <text className="atlas-region-subtitle" x="0" y="-99" textAnchor="middle">{region.subtitle}</text>
      <text className="atlas-region-count" x="158" y="-94" textAnchor="end">{String(count).padStart(2, "0")} PLACES</text>
    </g>
  )
}

function ConceptSketch({ tone, conceptId, conceptName }: { tone: string; conceptId: string; conceptName: string }) {
  const isFactor = tone === "rose"
  const isPattern = tone === "lilac"
  return (
    <svg className={`concept-sketch sketch-${tone}`} viewBox="0 0 230 145" role="img" aria-label={`Illustration for ${conceptName}`}>
      <path className="sketch-contour" d="M22 89c18-42 54-59 86-42 27-34 73-22 96 6 20 25 1 64-32 68-33 12-63-14-91-1-28 12-73 6-59-31Z" />
      <path className="sketch-route" d={isFactor ? "M34 104c43-2 45-51 83-48s38 35 78 25" : isPattern ? "M34 96c25-52 56-52 81 0s56 52 80 0" : "M31 87c36 0 36-40 73-40s37 50 74 50"} />
      <circle className="sketch-point point-one" cx="34" cy={isPattern ? "96" : "87"} r="6" />
      <circle className="sketch-point point-two" cx="115" cy={isPattern ? "96" : "47"} r="7" />
      <circle className="sketch-point point-three" cx="194" cy={isFactor ? "81" : isPattern ? "96" : "97"} r="5" />
      <text x="30" y="30">Field sketch</text>
      <text className="sketch-coordinate" x="166" y="125">{conceptId.split(".").at(-1)?.replaceAll("_", " ")}</text>
    </svg>
  )
}

export function LearningMap({ concepts, onPractice }: { concepts: LearningConcept[]; onPractice: (conceptId: string) => void }) {
  const reduceMotion = useReducedMotion()
  const svgRef = useRef<SVGSVGElement>(null)
  const fieldNoteRef = useRef<HTMLElement>(null)
  const dragRef = useRef<{ pointerId: number; clientX: number; clientY: number; camera: Camera } | null>(null)
  const [camera, setCamera] = useState<Camera>(INITIAL_CAMERA)
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const { points, grouped } = useMemo(() => pointsForConcepts(concepts), [concepts])
  const pointById = useMemo(() => new Map(points.map((point) => [point.concept.concept_id, point])), [points])
  const selected = concepts.find((concept) => concept.concept_id === selectedId) ?? null
  const selectedRegion = regions.find((region) => region.id === (selected ? regionByConcept[selected.concept_id] ?? "other" : "other"))!
  const prerequisites = selected?.prerequisites.map((id) => concepts.find((concept) => concept.concept_id === id) ?? { concept_id: id, name: id, missing: true }) ?? []
  const connectedIds = selected
    ? new Set([selected.concept_id, ...selected.prerequisites, ...concepts.filter((concept) => concept.prerequisites.includes(selected.concept_id)).map((concept) => concept.concept_id)])
    : new Set<string>()

  const setCameraAround = (factor: number, anchorX?: number, anchorY?: number) => {
    const svg = svgRef.current
    if (!svg) return
    const rect = svg.getBoundingClientRect()
    const px = anchorX === undefined ? 0.5 : (anchorX - rect.left) / rect.width
    const py = anchorY === undefined ? 0.5 : (anchorY - rect.top) / rect.height
    setCamera((current) => {
      const width = Math.max(MIN_CAMERA_WIDTH, Math.min(WORLD.width, current.width * factor))
      const height = width * (WORLD.height / WORLD.width)
      const x = current.x + (current.width - width) * px
      const y = current.y + (current.height - height) * py
      return { x: Math.max(0, Math.min(WORLD.width - width, x)), y: Math.max(0, Math.min(WORLD.height - height, y)), width, height }
    })
  }

  const panStart = (event: PointerEvent<SVGSVGElement>) => {
    if ((event.target as SVGElement).closest?.("[role=button]")) return
    dragRef.current = { pointerId: event.pointerId, clientX: event.clientX, clientY: event.clientY, camera }
    event.currentTarget.setPointerCapture(event.pointerId)
  }

  const panMove = (event: PointerEvent<SVGSVGElement>) => {
    const drag = dragRef.current
    const svg = svgRef.current
    if (!drag || !svg || drag.pointerId !== event.pointerId) return
    const rect = svg.getBoundingClientRect()
    const dx = (event.clientX - drag.clientX) * drag.camera.width / rect.width
    const dy = (event.clientY - drag.clientY) * drag.camera.height / rect.height
    setCamera({ ...drag.camera, x: Math.max(0, Math.min(WORLD.width - drag.camera.width, drag.camera.x - dx)), y: Math.max(0, Math.min(WORLD.height - drag.camera.height, drag.camera.y - dy)) })
  }

  const zoom = (event: WheelEvent<SVGSVGElement>) => {
    event.preventDefault()
    setCameraAround(event.deltaY < 0 ? 0.88 : 1.14, event.clientX, event.clientY)
  }

  const focusPoint = (conceptId: string) => {
    const point = pointById.get(conceptId)
    if (!point) return
    setSelectedId(conceptId)
    const width = 850
    const height = width * (WORLD.height / WORLD.width)
    setCamera({ x: Math.max(0, Math.min(WORLD.width - width, point.x - width / 2)), y: Math.max(0, Math.min(WORLD.height - height, point.y - height / 2)), width, height })
  }

  const selectConcept = (concept: LearningConcept) => {
    setSelectedId(concept.concept_id)
    if (window.matchMedia("(max-width: 1050px)").matches) {
      window.requestAnimationFrame(() => fieldNoteRef.current?.scrollIntoView({ behavior: reduceMotion ? "auto" : "smooth", block: "start" }))
    } else {
      focusPoint(concept.concept_id)
    }
  }

  const edges = concepts.flatMap((concept) => concept.prerequisites.flatMap((prerequisiteId) => {
    const source = pointById.get(prerequisiteId)
    const target = pointById.get(concept.concept_id)
    return source && target ? [{ id: `${prerequisiteId}-${concept.concept_id}`, source, target }] : []
  }))

  return (
    <section className={`atlas-experience${selected ? " has-selection" : ""}`} aria-label="Atlas of ideas and concept details">
      <div className="atlas-panel">
        <div className="atlas-topline">
          <div><span className="atlas-kicker"><Compass size={14} /> The atlas of ideas</span><h2>Where ideas meet</h2><p>Every route follows a real prerequisite. Explore a place to see what it connects to.</p></div>
          <div className="atlas-index"><span>Field index</span><strong>{String(concepts.length).padStart(2, "0")}</strong><small>concept places</small></div>
        </div>
        <div className="atlas-legend" aria-label="Map status key">
          <span className="legend-available"><i />Ready to explore</span><span className="legend-learning"><i />In progress</span><span className="legend-revisit"><i />Revisit</span><span className="legend-strong"><i />Estimated strong</span><span className="legend-locked"><i />Prerequisites first</span>
        </div>

        {concepts.length ? <>
          <div className="atlas-canvas-shell">
            <svg
              ref={svgRef}
              className="atlas-canvas"
              viewBox={`${camera.x} ${camera.y} ${camera.width} ${camera.height}`}
              preserveAspectRatio="xMidYMid meet"
              aria-label="Interactive mathematical atlas. Each route connects a concept to one of its backend-provided prerequisites. Use the concept list below on touch devices."
              onPointerDown={panStart}
              onPointerMove={panMove}
              onPointerUp={() => { dragRef.current = null }}
              onPointerCancel={() => { dragRef.current = null }}
              onWheel={zoom}
              onDoubleClick={() => setCamera(INITIAL_CAMERA)}
            >
              <defs>
                <pattern id="atlas-grid" width="28" height="28" patternUnits="userSpaceOnUse"><circle cx="2" cy="2" r="1" className="atlas-grid-dot" /></pattern>
                <marker id="atlas-route-arrow" markerWidth="7" markerHeight="7" refX="5" refY="3.5" orient="auto"><path d="M0 0 7 3.5 0 7Z" className="atlas-route-arrow" /></marker>
                <filter id="atlas-paper-shadow" x="-20%" y="-20%" width="140%" height="150%"><feGaussianBlur in="SourceAlpha" stdDeviation="6" /><feOffset dy="6" /><feComponentTransfer><feFuncA type="linear" slope="0.10" /></feComponentTransfer><feMerge><feMergeNode /><feMergeNode in="SourceGraphic" /></feMerge></filter>
              </defs>
              <rect x="0" y="0" width={WORLD.width} height={WORLD.height} fill="url(#atlas-grid)" aria-hidden="true" />
              <g className="atlas-distance-lines" aria-hidden="true"><path d="M48 445c210-66 326-47 497-13 202 39 389 8 564-53 134-47 226-48 328-13" /><path d="M-14 485c203-55 337-49 530-9 205 42 416 13 594-50 119-43 230-47 366-10" /></g>
              <g className="atlas-territories" aria-hidden="true">
                {[...grouped.entries()].map(([id, conceptsInRegion]) => {
                  const region = regionById.get(id)!
                  return <RegionShape key={id} region={region} count={conceptsInRegion.length} />
                })}
              </g>
              <g className="atlas-routes" aria-label="Prerequisite routes">
                {edges.map((edge, index) => {
                  const related = connectedIds.has(edge.source.concept.concept_id) && connectedIds.has(edge.target.concept.concept_id)
                  return <motion.path key={edge.id} d={connectionPath(edge.source, edge.target)} className={`atlas-route${related ? " is-related" : ""}`} markerEnd="url(#atlas-route-arrow)" initial={reduceMotion ? false : { pathLength: 0, opacity: 0.3 }} animate={{ pathLength: 1, opacity: selected ? (related ? 1 : 0.24) : 0.68 }} transition={{ duration: reduceMotion ? 0 : 0.48, delay: reduceMotion ? 0 : Math.min(index * 0.012, 0.28) }} />
                })}
              </g>
              <g className="atlas-places">
                {points.map((point) => <ConceptLandmark key={point.concept.concept_id} point={point} selected={selectedId === point.concept.concept_id} onSelect={selectConcept} />)}
              </g>
              <g className="atlas-compass-rose" transform="translate(1405 803)" aria-hidden="true"><circle r="26" /><path d="M0-20 5 0 0 20-5 0Z" /><path d="M-20 0 0-5 20 0 0 5Z" /><text x="0" y="-34" textAnchor="middle">N</text></g>
              <text className="atlas-scale-note" x="38" y="862" aria-hidden="true">PRIMER field notes · Polynomials</text>
            </svg>
            <div className="atlas-map-controls" aria-label="Atlas controls">
              <button type="button" onClick={() => setCameraAround(0.82)} aria-label="Zoom in on atlas"><Plus size={16} /></button>
              <button type="button" onClick={() => setCameraAround(1.22)} aria-label="Zoom out on atlas"><Minus size={16} /></button>
              <button type="button" onClick={() => setCamera(INITIAL_CAMERA)} aria-label="Reset atlas view"><RotateCcw size={15} /></button>
            </div>
            <span className="atlas-map-note"><ArrowDownRight size={13} /> Drag to wander · scroll to zoom</span>
          </div>

          <div className="atlas-mobile-index" aria-label="Concept places by region">
            {[...grouped.entries()].map(([id, items]) => {
              const region = regionById.get(id)!
              return <section className={`atlas-list-region tone-${region.tone}`} key={id}>
                <div className="atlas-list-heading"><span className="atlas-list-symbol"><Waypoints size={15} /></span><span><strong>{region.title}</strong><small>{region.subtitle}</small></span><span className="atlas-list-count">{String(items.length).padStart(2, "0")}</span></div>
                <div className="atlas-list-places">{items.map((concept) => <button type="button" className={`atlas-list-place status-${concept.status}${selectedId === concept.concept_id ? " is-selected" : ""}`} key={concept.concept_id} onClick={() => selectConcept(concept)} aria-pressed={selectedId === concept.concept_id}><span className="atlas-list-marker"><StatusIcon status={concept.status} /></span><span className="atlas-list-copy"><strong>{concept.name}</strong><small>{statusCopy[concept.status]}</small></span><ArrowRight size={14} /></button>)}</div>
              </section>
            })}
          </div>
        </> : <div className="atlas-empty"><AtlasCompass /><span className="atlas-kicker">No places mapped yet</span><h3>Your atlas is being prepared.</h3><p>Learning destinations will appear here when they’re available from your learning map.</p></div>}
      </div>

      <motion.aside ref={fieldNoteRef} className="atlas-field-note" aria-live="polite" key={selected?.concept_id ?? "atlas-note"} initial={reduceMotion ? false : { opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: reduceMotion ? 0 : 0.22 }}>
        {selected ? <>
          <div className="field-note-heading"><span className="atlas-kicker"><Compass size={13} /> FIELD NOTE · {String(points.findIndex((point) => point.concept.concept_id === selected.concept_id) + 1).padStart(2, "0")}</span><span className={`atlas-status status-${selected.status}`}>{statusCopy[selected.status]}</span></div>
          <ConceptSketch tone={selectedRegion.tone} conceptId={selected.concept_id} conceptName={selected.name} />
          <div className="field-note-title"><span className="atlas-region-caption">{selectedRegion.title}</span><h3>{selected.name}</h3><p>{selected.description || "A connected idea in your learning map."}</p></div>
          <div className="field-note-facts">
            <span><small>Places visited</small><strong>{selected.interaction_count}</strong></span>
            {selected.estimated_understanding !== null && <span><small>Estimated understanding</small><strong>{Math.round(selected.estimated_understanding * 100)}%</strong></span>}
            <span><small>Learning signal</small><strong>{selected.status === "estimated_strong" ? "Strong estimate" : selected.status === "needs_reinforcement" ? "Revisit suggested" : selected.status === "learning" ? "In progress" : selected.available ? "Available" : "Locked"}</strong></span>
          </div>
          {prerequisites.length > 0 && <div className="field-note-connections"><span className="atlas-kicker">Builds on these ideas</span><ul>{prerequisites.map((item) => <li key={item.concept_id}><span className={`connection-mark${"missing" in item ? " is-missing" : ""}`} /><span>{item.name}</span><small>{"missing" in item ? "not in current map" : statusCopy[item.status]}</small></li>)}</ul></div>}
          <div className="field-note-actions">
            {!selected.available && <p><LockKeyhole size={15} /> Explore the prerequisite places first. The map will show when this destination becomes available.</p>}
            {selected.available && <button type="button" className="atlas-primary-action" onClick={() => onPractice(selected.concept_id)}>Begin an expedition <ArrowRight size={16} /></button>}
            <button type="button" className="atlas-secondary-action" onClick={() => focusPoint(selected.concept_id)}>Locate on the atlas <Compass size={14} /></button>
          </div>
        </> : <div className="atlas-note-empty"><AtlasCompass /><span className="atlas-kicker">Open a field note</span><h3>Every place connects to another idea.</h3><p>Select a landmark to see its description, learning signals, and the concepts it builds on.</p></div>}
      </motion.aside>
    </section>
  )
}

function StatusIcon({ status }: { status: LearningConcept["status"] }) {
  if (status === "estimated_strong") return <Check size={15} />
  if (status === "needs_reinforcement") return <RotateCcw size={14} />
  if (status === "not_explored") return <LockKeyhole size={14} />
  if (status === "learning") return <Sparkles size={14} />
  return <Compass size={14} />
}

function AtlasCompass() {
  return <span className="atlas-compass-illustration" aria-hidden="true"><svg viewBox="0 0 80 80"><circle cx="40" cy="40" r="30" /><circle cx="40" cy="40" r="22" /><path d="m40 15 7 25-7 25-7-25Z" /><path d="m15 40 25-7 25 7-25 7Z" /><circle cx="40" cy="40" r="4" /></svg></span>
}

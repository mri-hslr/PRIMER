export function AtlasPlate({ className = "" }: { className?: string }) {
  return (
    <svg className={`atlas-plate ${className}`} viewBox="0 0 620 420" role="img" aria-label="A hand-drawn atlas showing routes between connected ideas">
      <defs>
        <pattern id="plate-grain" width="8" height="8" patternUnits="userSpaceOnUse"><circle cx="1" cy="2" r=".6" /><circle cx="6" cy="6" r=".45" /></pattern>
      </defs>
      <path className="plate-shadow" d="M87 77c45-50 137-55 205-34 56-43 148-27 191 13 61 5 93 70 70 125 40 69-12 145-80 155-58 62-153 54-205 20-81 37-162 2-172-59-64-22-79-101-36-149-20-28-5-58 27-71Z" />
      <path className="plate-land" d="M80 71c45-50 137-55 205-34 56-43 148-27 191 13 61 5 93 70 70 125 40 69-12 145-80 155-58 62-153 54-205 20-81 37-162 2-172-59-64-22-79-101-36-149-20-28-5-58 27-71Z" />
      <path className="plate-contour" d="M106 83c40-37 111-43 170-23 56-35 127-22 167 15 48 9 69 56 52 99 28 53-12 112-65 119-46 47-117 42-164 15-64 27-126 0-137-47-49-17-61-76-29-112-15-23-6-51 6-66Z" />
      <path className="plate-contour" d="M138 105c35-27 86-31 130-15 44-25 99-17 129 14 37 6 51 42 39 73 20 40-9 81-50 89-33 32-87 31-121 11-47 21-94 1-103-35-37-14-45-56-20-82-12-18-9-41-4-55Z" />
      <path className="plate-route plate-route-one" d="M134 257c72-3 76-101 153-100 68 0 68 69 141 67" />
      <path className="plate-route plate-route-two" d="M284 157c-7 60 42 73 38 117" />
      <path className="plate-route plate-route-three" d="M325 274c41-19 60-39 103-50" />
      <g className="plate-pin pin-one"><circle r="22" /><circle r="5" /><text x="0" y="43" textAnchor="middle">Explore</text></g>
      <g className="plate-pin pin-two"><circle r="25" /><path d="m-7 0 5 5 10-12" /><text x="0" y="48" textAnchor="middle">Practice</text></g>
      <g className="plate-pin pin-three"><circle r="22" /><path d="m-8 5 8-15 8 15-8 10Z" /><text x="0" y="43" textAnchor="middle">Reflect</text></g>
      <path className="plate-north" d="m518 82 7 24-7 24-7-24Z" /><text className="plate-north-label" x="518" y="69" textAnchor="middle">N</text>
      <text className="plate-coordinate" x="55" y="372">PRIMER · FIELD ATLAS 01</text>
      <rect x="45" y="30" width="530" height="350" fill="url(#plate-grain)" opacity=".12" />
    </svg>
  )
}

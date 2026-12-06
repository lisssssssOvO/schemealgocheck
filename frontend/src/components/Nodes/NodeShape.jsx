const COMMON = {
  fill: '#ffffff',
  stroke: '#334155',
  strokeWidth: 1.5,
  vectorEffect: 'non-scaling-stroke',
}

// рисует фигуру ГОСТ по типу блока
function ShapeGeometry({ nodeType }) {
  switch (nodeType) {

    case 'start':
    case 'end':
      return null

    case 'data':
    case 'io':
      return <polygon points="22,2 99,2 78,98 1,98" {...COMMON} />

    case 'decision':
    case 'decision_multi':
      return <polygon points="50,1 99,50 50,99 1,50" {...COMMON} />

    case 'loop_start':
      return <polygon points="20,2 80,2 99,26 99,98 1,98 1,26" {...COMMON} />

    case 'loop_end':
      return <polygon points="1,2 99,2 99,74 80,98 20,98 1,74" {...COMMON} />

    case 'predefined':
      return (
        <>
          <rect x="0.75" y="0.75" width="98.5" height="98.5" {...COMMON} />
          <line x1="12" y1="0.75" x2="12" y2="99.25" {...COMMON} />
          <line x1="88" y1="0.75" x2="88" y2="99.25" {...COMMON} />
        </>
      )

    case 'connector':
      return <circle cx="50" cy="50" r="48" {...COMMON} />

    case 'comment':
      // П-образная скобка: вертикаль на 30% ширины и две короткие
      // горизонтали (примерно вдвое короче прежних). Пунктирной выноски
      // здесь нет — соединение с блоком рисуется отдельно (CommentNode).
      return (
        <>
          <line x1="30" y1="2" x2="30" y2="98" {...COMMON} />
          <line x1="30" y1="2" x2="60" y2="2" {...COMMON} />
          <line x1="30" y1="98" x2="60" y2="98" {...COMMON} />
        </>
      )

    default:
      return <rect x="0.75" y="0.75" width="98.5" height="98.5" {...COMMON} />
  }
}

// обёртка svg вокруг фигуры
export default function ShapeSvg({
  nodeType,
  className = 'gost-node-shape',
  mirrored = false,
}) {
  const geometry = ShapeGeometry({ nodeType })

  if (geometry === null) {
    return null
  }

  return (
    <svg
      className={className}
      viewBox="0 0 100 100"
      preserveAspectRatio="none"
      aria-hidden="true"
    >
      {mirrored ? (
        <g transform="translate(100 0) scale(-1 1)">{geometry}</g>
      ) : (
        geometry
      )}
    </svg>
  )
}

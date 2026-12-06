const OFFSET_LIMIT = 400

const CORNER_RADIUS = 5

// держит смещение в пределах
export const clamp = (value) =>
  Math.max(-OFFSET_LIMIT, Math.min(OFFSET_LIMIT, value))

// расстояние между точками
export const distance = (a, b) => Math.hypot(a.x - b.x, a.y - b.y)

// вытаскивает углы из готовой линии, нарисованной библиотекой
export function parsePathPoints(path) {
  const commands = [...path.matchAll(/([MLQ])([^MLQ]*)/g)]
  const points = []

  for (let i = 0; i < commands.length; i++) {
    const command = commands[i][1]
    const numbers = commands[i][2].match(/-?[\d.]+/g)?.map(Number) ?? []
    if (numbers.length < 2) continue

    if (command === 'M') {
      points.push({ x: numbers[0], y: numbers[1] })
    } else if (command === 'Q') {
      points.push({ x: numbers[0], y: numbers[1] })
    } else if (command === 'L') {
      const next = commands[i + 1]
      if (next && next[1] === 'Q') continue
      points.push({ x: numbers[0], y: numbers[1] })
    }
  }

  return points
}

// скругляет один угол
function bendSegment(a, b, c, size) {
  const bendSize = Math.min(distance(a, b) / 2, distance(b, c) / 2, size)
  const { x, y } = b

  if ((a.x === x && x === c.x) || (a.y === y && y === c.y)) {
    return `L${x} ${y}`
  }

  if (a.y === y) {
    const xDir = a.x < c.x ? -1 : 1
    const yDir = a.y < c.y ? 1 : -1
    return `L ${x + bendSize * xDir},${y}Q ${x},${y} ${x},${y + bendSize * yDir}`
  }

  const xDir = a.x < c.x ? 1 : -1
  const yDir = a.y < c.y ? -1 : 1
  return `L ${x},${y + bendSize * yDir}Q ${x},${y} ${x + bendSize * xDir},${y}`
}

// собирает линию со скруглёнными углами
export function buildRoundedPath(points, radius = CORNER_RADIUS) {
  if (points.length < 2) return ''

  let path = `M${points[0].x} ${points[0].y}`
  for (let i = 1; i < points.length - 1; i++) {
    path += bendSegment(points[i - 1], points[i], points[i + 1], radius)
  }
  const last = points[points.length - 1]
  return `${path}L${last.x} ${last.y}`
}

// лежит ли точка на линии
function isOnLine(point, line) {
  return line.vertical
    ? Math.abs(point.x - line.x) < 0.01
    : Math.abs(point.y - line.y) < 0.01
}

// кидает точку на линию
function projectOnLine(point, line) {
  return line.vertical
    ? { x: line.x, y: point.y }
    : { x: point.x, y: line.y }
}

// считает углы между сдвинутыми участками линии
function cornerPoints(first, second, sharedBasePoint) {
  if (first.vertical && !second.vertical) {
    return [{ x: first.x, y: second.y }]
  }
  if (!first.vertical && second.vertical) {
    return [{ x: second.x, y: first.y }]
  }

  const level = sharedBasePoint.x
  const height = sharedBasePoint.y
  return first.vertical
    ? [
        { x: first.x, y: height },
        { x: second.x, y: height },
      ]
    : [
        { x: level, y: first.y },
        { x: level, y: second.y },
      ]
}

// строит линию с учётом сдвигов участков
export function buildLayout(basePoints, offsetFor) {
  const count = basePoints.length - 1
  if (count < 1) return { points: basePoints, segments: [] }

  const lines = []
  for (let i = 0; i < count; i++) {
    const a = basePoints[i]
    const b = basePoints[i + 1]
    const delta = offsetFor(i) ?? { x: 0, y: 0 }
    lines.push(
      a.x === b.x
        ? { vertical: true, x: a.x + delta.x }
        : { vertical: false, y: a.y + delta.y },
    )
  }

  const points = [basePoints[0]]
  const segments = []

  // добавляет участок в ломаную
  const addSegment = (a, b, baseIndex) => {
    if (a.x === b.x && a.y === b.y) return
    segments.push({ a, b, baseIndex })
    points.push(b)
  }

  let cursor = basePoints[0]

  if (!isOnLine(cursor, lines[0])) {
    const next = projectOnLine(cursor, lines[0])
    addSegment(cursor, next, -1)
    cursor = next
  }

  for (let i = 0; i < count - 1; i++) {
    const corners = cornerPoints(lines[i], lines[i + 1], basePoints[i + 1])
    corners.forEach((corner) => {
      addSegment(cursor, corner, i)
      cursor = corner
    })
  }

  const lastPoint = basePoints[count]
  const lastLine = lines[count - 1]
  if (isOnLine(lastPoint, lastLine)) {
    addSegment(cursor, lastPoint, count - 1)
  } else {
    const beforeLast = projectOnLine(lastPoint, lastLine)
    addSegment(cursor, beforeLast, count - 1)
    addSegment(beforeLast, lastPoint, -1)
  }

  return { points, segments }
}

// читает сдвиги участков, сохранённые вместе с линией
export function readOffsets(raw) {
  const map = {}
  if (!Array.isArray(raw)) return map

  for (const item of raw) {
    const index = Number(item?.segmentIndex)
    if (!Number.isInteger(index) || index < 0) continue
    map[index] = {
      x: Number(item.offsetX) || 0,
      y: Number(item.offsetY) || 0,
    }
  }
  return map
}

// превращает сдвиги участков в вид, удобный для сохранения
export function offsetsToList(map) {
  return Object.entries(map)
    .map(([key, value]) => ({
      segmentIndex: Number(key),
      offsetX: Math.round(value.x),
      offsetY: Math.round(value.y),
    }))
    .filter(
      (item) =>
        Number.isInteger(item.segmentIndex) &&
        item.segmentIndex >= 0 &&
        (item.offsetX !== 0 || item.offsetY !== 0),
    )
    .sort((a, b) => a.segmentIndex - b.segmentIndex)
}

// даёт точку на ломаной по доле длины
export function pointAlongLayout(layout, fraction = 0.5) {
  const { segments } = layout
  if (!segments.length) return layout.points[0] ?? { x: 0, y: 0 }

  const lengths = segments.map((segment) => distance(segment.a, segment.b))
  const total = lengths.reduce((sum, value) => sum + value, 0)
  if (total === 0) return segments[0].a

  let target = total * fraction
  for (let i = 0; i < segments.length; i++) {
    if (target <= lengths[i]) {
      const ratio = lengths[i] === 0 ? 0 : target / lengths[i]
      const { a, b } = segments[i]
      return {
        x: a.x + (b.x - a.x) * ratio,
        y: a.y + (b.y - a.y) * ratio,
      }
    }
    target -= lengths[i]
  }

  return segments[segments.length - 1].b
}

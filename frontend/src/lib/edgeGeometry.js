/**
 * Геометрия рёбер схемы: разбор пути smoothstep, смещение отдельных
 * участков ломаной и построение итогового SVG-пути.
 *
 * Здесь нет React — только чистые функции. Модуль используется и
 * компонентом ребра (отрисовка), и расчётом маркеров-развилок,
 * чтобы маркер всегда стоял ровно на нарисованной линии.
 */

/** Предел смещения сегмента, чтобы линию не утащили далеко. */
export const OFFSET_LIMIT = 400

/** Радиус скругления углов — как у штатного smoothstep. */
export const CORNER_RADIUS = 5

export const clamp = (value) =>
  Math.max(-OFFSET_LIMIT, Math.min(OFFSET_LIMIT, value))

export const distance = (a, b) => Math.hypot(a.x - b.x, a.y - b.y)

// --- Разбор пути ------------------------------------------------------

/**
 * Достаёт опорные точки ломаной из строки пути smoothstep.
 *
 * getSmoothStepPath возвращает готовый SVG-путь, а не массив точек.
 * Формат предсказуем: M — начало, L — прямой участок или подход
 * к скруглению, Q — само скругление, где контрольная точка и есть
 * угол ломаной. Поэтому точки собираются так:
 *
 * - M — первая вершина;
 * - Q — контрольная точка (это угол);
 * - L — вершина, только если за ним не идёт Q: иначе это начало
 *   скругления, а не угол.
 */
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
      // Контрольная точка квадратичной кривой — это угол ломаной.
      points.push({ x: numbers[0], y: numbers[1] })
    } else if (command === 'L') {
      const next = commands[i + 1]
      if (next && next[1] === 'Q') continue
      points.push({ x: numbers[0], y: numbers[1] })
    }
  }

  return points
}

// --- Построение пути --------------------------------------------------

/** Скругление в одной вершине. Повторяет логику getSmoothStepPath. */
function bendSegment(a, b, c, size) {
  const bendSize = Math.min(distance(a, b) / 2, distance(b, c) / 2, size)
  const { x, y } = b

  // Угол не нужен: вершины лежат на одной прямой.
  if ((a.x === x && x === c.x) || (a.y === y && y === c.y)) {
    return `L${x} ${y}`
  }

  // Первый участок горизонтальный.
  if (a.y === y) {
    const xDir = a.x < c.x ? -1 : 1
    const yDir = a.y < c.y ? 1 : -1
    return `L ${x + bendSize * xDir},${y}Q ${x},${y} ${x},${y + bendSize * yDir}`
  }

  const xDir = a.x < c.x ? 1 : -1
  const yDir = a.y < c.y ? -1 : 1
  return `L ${x},${y + bendSize * yDir}Q ${x},${y} ${x + bendSize * xDir},${y}`
}

/** Строит SVG-путь по точкам со скруглениями, как у smoothstep. */
export function buildRoundedPath(points, radius = CORNER_RADIUS) {
  if (points.length < 2) return ''

  let path = `M${points[0].x} ${points[0].y}`
  for (let i = 1; i < points.length - 1; i++) {
    path += bendSegment(points[i - 1], points[i], points[i + 1], radius)
  }
  const last = points[points.length - 1]
  return `${path}L${last.x} ${last.y}`
}

// --- Геометрия смещённых сегментов ------------------------------------

/** Лежит ли точка на линии сегмента. */
function isOnLine(point, line) {
  return line.vertical
    ? Math.abs(point.x - line.x) < 0.01
    : Math.abs(point.y - line.y) < 0.01
}

/** Проекция точки на линию — кратчайший путь к смещённой линии. */
function projectOnLine(point, line) {
  return line.vertical
    ? { x: line.x, y: point.y }
    : { x: point.x, y: line.y }
}

/**
 * Углы между двумя соседними смещёнными прямыми.
 *
 * Обычно прямые перпендикулярны, и угол один — их пересечение.
 * Но у smoothstep встречаются и коллинеарные соседние участки
 * (например, когда соединение идёт снизу вверх и линия делает
 * петлю). Тогда пересечения нет, и чтобы линия не «сломалась»,
 * между прямыми вставляется короткая ступенька из двух углов.
 */
function cornerPoints(first, second, sharedBasePoint) {
  if (first.vertical && !second.vertical) {
    return [{ x: first.x, y: second.y }]
  }
  if (!first.vertical && second.vertical) {
    return [{ x: second.x, y: first.y }]
  }

  // Параллельные прямые: ступенька на уровне исходного общего угла.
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

/**
 * Строит отрисованную ломаную с учётом смещений.
 *
 * Каждый базовый сегмент после смещения лежит на прямой: вертикальный
 * на x = исходный x + offsetX, горизонтальный на y = исходный y +
 * offsetY. Углы — это пересечения соседних прямых, поэтому линия
 * остаётся ортогональной при любых смещениях. Если смещённая прямая
 * не проходит через точку соединения с блоком, добавляется короткий
 * перпендикулярный «отвод»: линия по-прежнему начинается на блоке.
 *
 * @returns {{ points: Array<{x:number,y:number}>, segments: Array }}
 *   segments — нарисованные участки; baseIndex указывает, какому
 *   базовому сегменту соответствует участок (-1 — служебный отвод).
 */
export function buildLayout(basePoints, offsetFor) {
  const count = basePoints.length - 1
  if (count < 1) return { points: basePoints, segments: [] }

  // Прямые, на которых лежат смещённые сегменты.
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

  /** Добавляет участок; совпавшие точки пропускает. */
  const addSegment = (a, b, baseIndex) => {
    if (a.x === b.x && a.y === b.y) return
    segments.push({ a, b, baseIndex })
    points.push(b)
  }

  let cursor = basePoints[0]

  // Начало закреплено на блоке: если прямая ушла в сторону,
  // отводим короткий перпендикуляр от точки соединения.
  if (!isOnLine(cursor, lines[0])) {
    const next = projectOnLine(cursor, lines[0])
    addSegment(cursor, next, -1)
    cursor = next
  }

  // Углы между соседними сегментами.
  for (let i = 0; i < count - 1; i++) {
    const corners = cornerPoints(lines[i], lines[i + 1], basePoints[i + 1])
    corners.forEach((corner) => {
      addSegment(cursor, corner, i)
      cursor = corner
    })
  }

  // Конец тоже закреплён на блоке — симметрично началу.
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

// --- Данные ребра -----------------------------------------------------

/** Читает смещения из data.segmentOffsets в карту по индексу сегмента. */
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

/** Превращает карту смещений в список для сохранения в data ребра. */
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

/**
 * Точка на ломаной по доле её длины.
 *
 * Нужна маркеру-развилке: он должен стоять на нарисованной линии
 * даже после смещения участков.
 */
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

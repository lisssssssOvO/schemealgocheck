import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import {
  EdgeLabelRenderer,
  getSmoothStepPath,
  useNodesData,
  useReactFlow,
} from '@xyflow/react'

import {
  buildLayout,
  buildRoundedPath,
  clamp,
  distance,
  offsetsToList,
  parsePathPoints,
  pointAlongLayout,
  readOffsets,
} from '../../lib/edgeGeometry.js'

/**
 * Ребро схемы с редактируемой подписью и перетаскиванием сегментов.
 *
 * Линия всегда привязана к блокам: начало и конец берутся из
 * sourceX/sourceY и targetX/targetY, которые React Flow вычисляет по
 * точкам соединения узлов. Пользователь может потянуть за любой
 * участок ломаной и отодвинуть его от блоков, но концы линии при
 * этом остаются на месте — связь не разрывается.
 *
 * Подпись показывается только у ветвей блока «решение»: по ГОСТ
 * 4.3.1.2 условный переход помечается значением условия, а обычные
 * связи между блоками не подписываются.
 *
 * Смещения хранятся в data.segmentOffsets как список
 * { segmentIndex, offsetX, offsetY }, поэтому форма линии
 * восстанавливается после сохранения и повторной загрузки схемы.
 * Схемы без этого поля рисуются обычной ломаной.
 */

/** Толщина невидимой полосы захвата сегмента, px. */
const HIT_WIDTH = 18

/** Радиус видимой ручки сегмента, px. */
const HANDLE_RADIUS = 5

/**
 * Минимальное расстояние от ручки до подписи: подпись не должна
 * оказаться под ручкой, иначе за сегмент не взяться.
 */
const LABEL_CLEAR = 30

/**
 * Доля длины пути, на которой стоит подпись.
 *
 * Подпись относится к ветви условного перехода, поэтому её место —
 * рядом с блоком-источником, а не в середине линии: на длинной
 * ветви текст в центре теряет связь с ромбом.
 */
const LABEL_POSITION = 0.14

/**
 * Точка для видимой ручки сегмента.
 *
 * Обычно это середина участка. Если середина слишком близко к
 * подписи, ручка сдвигается вдоль сегмента — подпись остаётся
 * читаемой, а сегмент по-прежнему можно тянуть.
 */
function handlePointFor(segment, avoid) {
  const { a, b } = segment
  const at = (t) => ({
    x: a.x + (b.x - a.x) * t,
    y: a.y + (b.y - a.y) * t,
  })

  const middle = at(0.5)
  if (!avoid || distance(middle, avoid) >= LABEL_CLEAR) return middle

  const nearerStart = at(0.22)
  const nearerEnd = at(0.78)
  return distance(nearerStart, avoid) >= distance(nearerEnd, avoid)
    ? nearerStart
    : nearerEnd
}

export default function CustomEdge({
  id,
  source,
  sourceX,
  sourceY,
  targetX,
  targetY,
  sourcePosition,
  targetPosition,
  label,
  markerEnd,
  data,
}) {
  const { setEdges, getZoom } = useReactFlow()

  // Тип узла-источника: подпись нужна только у ветвей «решения».
  const sourceNode = useNodesData(source)
  const isDecisionSource = sourceNode?.type === 'decision'

  const [editing, setEditing] = useState(false)
  const [value, setValue] = useState(label ?? '')

  // Сегмент под курсором и сегмент, который сейчас тянут.
  const [hovered, setHovered] = useState(null)
  const [dragging, setDragging] = useState(null)

  // Смещения во время перетаскивания живут локально: состояние всего
  // холста не нужно дёргать на каждый пиксель движения.
  const [draft, setDraft] = useState(null)

  const inputRef = useRef(null)
  const dragRef = useRef(null)

  useEffect(() => {
    setValue(label ?? '')
  }, [label])

  useEffect(() => {
    if (editing) {
      inputRef.current?.focus()
      inputRef.current?.select()
    }
  }, [editing])

  // Базовый путь без смещений: из него берутся опорные точки ломаной.
  const [basePath] = getSmoothStepPath({
    sourceX,
    sourceY,
    sourcePosition,
    targetX,
    targetY,
    targetPosition,
  })

  const basePoints = useMemo(() => parsePathPoints(basePath), [basePath])
  const stored = useMemo(
    () => readOffsets(data?.segmentOffsets),
    [data?.segmentOffsets],
  )

  const offsets = draft ?? stored

  const layout = useMemo(
    () => buildLayout(basePoints, (index) => offsets[index]),
    [basePoints, offsets],
  )

  // Без смещений отдаём штатный путь — он гарантированно совпадает
  // с прежним видом линии.
  const hasOffsets = Object.keys(offsets).length > 0
  const edgePath = hasOffsets ? buildRoundedPath(layout.points) : basePath

  // Подпись стоит у начала линии, рядом с блоком-источником, и
  // переезжает вместе с сегментами: позиция считается по смещённой
  // ломаной. В центре её ставить нельзя — на длинной ветви текст
  // отрывается от ромба, которому принадлежит условие.
  const labelPoint = useMemo(
    () => pointAlongLayout(layout, LABEL_POSITION),
    [layout],
  )

  // Участки, которые можно тянуть: служебные отводы пропускаем.
  const hitSegments = useMemo(
    () => layout.segments.filter((segment) => segment.baseIndex >= 0),
    [layout.segments],
  )

  const activeIndex = dragging ?? hovered
  const activeSegment =
    activeIndex === null
      ? null
      : hitSegments.find((segment) => segment.baseIndex === activeIndex) ??
        null

  /** Сохраняет смещения в data ребра — без изменения source/target. */
  const commitOffsets = useCallback(
    (map) => {
      const list = offsetsToList(map)

      setEdges((current) =>
        current.map((edge) => {
          if (edge.id !== id) return edge
          // Пустой список не храним: у схемы без изгибов не должно
          // появляться лишних полей.
          const { segmentOffsets, ...rest } = edge.data ?? {}
          return {
            ...edge,
            data: list.length ? { ...rest, segmentOffsets: list } : rest,
          }
        }),
      )
    },
    [id, setEdges],
  )

  /**
   * Начало перетаскивания сегмента.
   *
   * Сегмент двигается только поперёк себя: горизонтальный — вверх-вниз,
   * вертикальный — влево-вправо. Так линия остаётся ортогональной,
   * а соседние участки подстраиваются и не дают ей разорваться.
   */
  const onSegmentMouseDown = useCallback(
    (event, segment) => {
      if (event.button !== 0) return
      event.stopPropagation()
      event.preventDefault()

      const index = segment.baseIndex
      const vertical = segment.a.x === segment.b.x
      const start = stored[index] ?? { x: 0, y: 0 }

      dragRef.current = {
        index,
        vertical,
        startX: event.clientX,
        startY: event.clientY,
        base: start,
      }

      setDragging(index)
      setHovered(index)
      setDraft({ ...stored })

      function onMouseMove(moveEvent) {
        const drag = dragRef.current
        if (!drag) return

        // Движение мыши приходит в экранных пикселях, а координаты
        // ребра — в координатах холста. Делим на масштаб, иначе при
        // зуме линия убегала бы быстрее курсора.
        const zoom = getZoom() || 1
        const deltaX = (moveEvent.clientX - drag.startX) / zoom
        const deltaY = (moveEvent.clientY - drag.startY) / zoom

        // Направление перетаскивания не должно менять тип участка:
        // горизонтальный сдвигаем только по Y, вертикальный — по X.
        const next = { ...stored }
        next[drag.index] = drag.vertical
          ? { x: clamp(drag.base.x + deltaX), y: 0 }
          : { x: 0, y: clamp(drag.base.y + deltaY) }
        setDraft(next)
      }

      function onMouseUp() {
        window.removeEventListener('mousemove', onMouseMove)
        window.removeEventListener('mouseup', onMouseUp)
        dragRef.current = null
        setDragging(null)

        // Фиксируем результат и сразу убираем черновик: состояние
        // ребра обновится в том же рендере, поэтому линия не мигнёт.
        setDraft((current) => {
          if (current) commitOffsets(current)
          return null
        })
      }

      window.addEventListener('mousemove', onMouseMove)
      window.addEventListener('mouseup', onMouseUp)
    },
    [stored, commitOffsets, getZoom],
  )

  function commitLabel() {
    setEditing(false)
    const trimmed = value.trim()
    const text = typeof label === 'string' ? label.trim() : ''
    if (trimmed !== text) {
      data?.onLabelChange?.(id, trimmed)
    }
  }

  function handleKeyDown(event) {
    if (event.key === 'Enter') {
      event.preventDefault()
      commitLabel()
    } else if (event.key === 'Escape') {
      event.preventDefault()
      setValue(label ?? '')
      setEditing(false)
    }
  }

  const text = typeof label === 'string' ? label.trim() : ''

  // Подпись — это значение условия у ветви «решения». У остальных
  // связей её не показываем, даже если текст сохранён в данных:
  // старые схемы могли иметь подписи на обычных линиях.
  const showLabel = isDecisionSource && Boolean(text)

  const handlePoint = activeSegment
    ? handlePointFor(activeSegment, labelPoint)
    : null

  // Цвет линии задаётся атрибутом, а не только через CSS: при экспорте
  // в SVG/PNG внешние стили не попадают в файл, и линия осталась бы
  // невидимой. Подсветка выделенного ребра добавляется поверх через
  // CSS — в картинку она не попадёт.
  const edgeStyle = {
    stroke: '#64748b',
    strokeWidth: 1.5,
  }

  return (
    <>
      <g
        className="custom-edge"
        onDoubleClick={(event) => {
          event.stopPropagation()
          // Подпись есть только у ветвей «решения»: у остальных связей
          // ввод текста привёл бы к молчаливой потере данных.
          if (isDecisionSource) setEditing(true)
        }}
        onMouseLeave={() => {
          if (dragging === null) setHovered(null)
        }}
      >
        {/* Широкая невидимая линия по всей длине: по тонкой линии
            трудно попасть двойным кликом, да и наведение работает
            чуть шире самих сегментов. */}
        <path
          d={edgePath}
          fill="none"
          stroke="transparent"
          strokeWidth={26}
          className="custom-edge-hit"
        />

        {/* Линия рисуется своим path, а не через BaseEdge: BaseEdge
            берёт цвет только из CSS, и при экспорте в SVG/PNG обводка
            терялась. Здесь цвет и толщина заданы атрибутами, поэтому
            линия видна и в файле. */}
        <path
          id={id}
          d={edgePath}
          fill="none"
          style={edgeStyle}
          markerEnd={markerEnd}
          className="react-flow__edge-path custom-edge-line"
        />

        {/* Подсветка сегмента под курсором. */}
        {activeSegment && (
          <path
            d={`M${activeSegment.a.x} ${activeSegment.a.y}L${activeSegment.b.x} ${activeSegment.b.y}`}
            className="edge-segment-highlight"
          />
        )}

        {/* Полосы захвата: по одной на каждый участок ломаной.
            Идут после BaseEdge: его невидимая полоса перехвата
            событий иначе закрывала бы сегменты снизу. */}
        {hitSegments.map((segment) => (
          <path
            key={`${segment.baseIndex}-${segment.a.x}-${segment.a.y}`}
            d={`M${segment.a.x} ${segment.a.y}L${segment.b.x} ${segment.b.y}`}
            fill="none"
            className={`edge-segment-hit${
              dragging === segment.baseIndex ? ' is-dragging' : ''
            }`}
            strokeWidth={HIT_WIDTH}
            onMouseEnter={() => setHovered(segment.baseIndex)}
            onMouseLeave={() => {
              if (dragging === null) setHovered(null)
            }}
            onMouseDown={(event) => onSegmentMouseDown(event, segment)}
          >
            <title>Потяните, чтобы отодвинуть участок линии</title>
          </path>
        ))}

        {/* Видимая ручка активного сегмента. */}
        {handlePoint && (
          <circle
            cx={handlePoint.x}
            cy={handlePoint.y}
            r={HANDLE_RADIUS}
            className="edge-segment-handle"
          />
        )}
      </g>

      {/* Подпись рисуется в HTML-слое: так она остаётся горизонтальной
          и читаемой независимо от формы линии. Показывается только
          у ветвей блока «решение» — там она обозначает условие. */}
      {showLabel && !editing && (
        <EdgeLabelRenderer>
          <div
            className="edge-text-label nodrag nopan"
            style={{
              transform: `translate(-50%, -50%) translate(${labelPoint.x}px, ${labelPoint.y}px)`,
            }}
          >
            {text}
          </div>
        </EdgeLabelRenderer>
      )}

      {editing && isDecisionSource && (
        <EdgeLabelRenderer>
          <div
            className="edge-label-wrapper nodrag nopan"
            style={{
              transform: `translate(-50%, -50%) translate(${labelPoint.x}px, ${labelPoint.y}px)`,
            }}
          >
            <input
              ref={inputRef}
              className="edge-label-input"
              value={value}
              placeholder="условие"
              onChange={(event) => setValue(event.target.value)}
              onBlur={commitLabel}
              onKeyDown={handleKeyDown}
              onDoubleClick={(event) => event.stopPropagation()}
            />
          </div>
        </EdgeLabelRenderer>
      )}
    </>
  )
}

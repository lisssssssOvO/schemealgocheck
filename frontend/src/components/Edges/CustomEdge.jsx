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

const HIT_WIDTH = 18

const HANDLE_RADIUS = 5

const LABEL_CLEAR = 30

const LABEL_POSITION = 0.14

// ищет место для ручки сегмента
function handlePointFor(segment, avoid) {
  const { a, b } = segment
  // точка на отрезке по доле длины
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

// ребро с подписью и перетаскиванием сегментов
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

  const sourceNode = useNodesData(source)
  const sourceType = sourceNode?.type ?? sourceNode?.data?.nodeType
  // Подпись ветви есть только у блоков решения.
  const isDecisionSource =
    sourceType === 'decision' || sourceType === 'decision_multi'

  const [editing, setEditing] = useState(false)
  const [value, setValue] = useState(label ?? '')

  const [hovered, setHovered] = useState(null)
  const [dragging, setDragging] = useState(null)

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

  const hasOffsets = Object.keys(offsets).length > 0
  const edgePath = hasOffsets ? buildRoundedPath(layout.points) : basePath

  const labelPoint = useMemo(
    () => pointAlongLayout(layout, LABEL_POSITION),
    [layout],
  )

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

  // записывает смещения сегментов в data ребра
  const commitOffsets = useCallback(
    (map) => {
      const list = offsetsToList(map)

      setEdges((current) =>
        current.map((edge) => {
          if (edge.id !== id) return edge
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

  // начинает тянуть сегмент за собой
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

      // двигает сегмент поперёк себя
      function onMouseMove(moveEvent) {
        const drag = dragRef.current
        if (!drag) return

        // Экранные пиксели делим на масштаб: иначе при зуме линия бежит за курсором.
        const zoom = getZoom() || 1
        const deltaX = (moveEvent.clientX - drag.startX) / zoom
        const deltaY = (moveEvent.clientY - drag.startY) / zoom

        const next = { ...stored }
        next[drag.index] = drag.vertical
          ? { x: clamp(drag.base.x + deltaX), y: 0 }
          : { x: 0, y: clamp(drag.base.y + deltaY) }
        setDraft(next)
      }

      // фиксирует смещение после жеста
      function onMouseUp() {
        window.removeEventListener('mousemove', onMouseMove)
        window.removeEventListener('mouseup', onMouseUp)
        dragRef.current = null
        setDragging(null)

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

  // сохраняет подпись ребра
  function commitLabel() {
    setEditing(false)
    const trimmed = value.trim()
    const text = typeof label === 'string' ? label.trim() : ''
    if (trimmed !== text) {
      data?.onLabelChange?.(id, trimmed)
    }
  }

  // Enter сохраняет подпись, Escape отменяет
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

  const showLabel = isDecisionSource && Boolean(text)

  const handlePoint = activeSegment
    ? handlePointFor(activeSegment, labelPoint)
    : null

  // Цвет атрибутом, а не через CSS: при экспорте в SVG/PNG внешние стили не попадают.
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
          if (isDecisionSource) setEditing(true)
        }}
        onMouseLeave={() => {
          if (dragging === null) setHovered(null)
        }}
      >
        <path
          d={edgePath}
          fill="none"
          stroke="transparent"
          strokeWidth={26}
          className="custom-edge-hit"
        />

        <path
          id={id}
          d={edgePath}
          fill="none"
          style={edgeStyle}
          markerEnd={markerEnd}
          className="react-flow__edge-path custom-edge-line"
        />

        {activeSegment && (
          <path
            d={`M${activeSegment.a.x} ${activeSegment.a.y}L${activeSegment.b.x} ${activeSegment.b.y}`}
            className="edge-segment-highlight"
          />
        )}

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

        {handlePoint && (
          <circle
            cx={handlePoint.x}
            cy={handlePoint.y}
            r={HANDLE_RADIUS}
            className="edge-segment-handle"
          />
        )}
      </g>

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

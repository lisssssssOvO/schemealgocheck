import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import {
  Background,
  BackgroundVariant,
  BaseEdge,
  Controls,
  EdgeLabelRenderer,
  EdgeText,
  Handle,
  MarkerType,
  NodeResizer,
  Position,
  ReactFlow,
  addEdge,
  getNodesBounds,
  getSmoothStepPath,
  getStraightPath,
  getViewportForBounds,
  useEdgesState,
  useNodesState,
} from '@xyflow/react'
import '@xyflow/react/dist/style.css'
import { toPng, toSvg } from 'html-to-image'

import api from '../api/client.js'

// --- Общие настройки рёбер ------------------------------------------
// Стрелка на конце обязательна: по ГОСТ направление потока показывают
// именно стрелки-указатели.
// label намеренно не задаётся: условие ветви вводит пользователь.
const EDGE_OPTIONS = {
  type: 'editable',
  markerEnd: { type: MarkerType.ArrowClosed, width: 18, height: 18 },
}

// --- Кастомный узел с редактированием по двойному клику -------------

/**
 * Фигура ГОСТ отдельным SVG-слоем под текстом.
 *
 * Через CSS rotate/skew не годится: вместе с формой повернулся бы
 * и текст внутри блока. Поэтому рисуем фигуру фоном, а подпись
 * остаётся ровной сверху.
 *
 * viewBox задан в процентах, preserveAspectRatio="none" растягивает
 * фигуру под любой размер блока, а non-scaling-stroke сохраняет
 * толщину обводки постоянной.
 */
function GostShape({ nodeType, className = 'gost-node-shape' }) {
  const common = {
    fill: '#ffffff',
    stroke: '#334155',
    strokeWidth: 1.5,
    vectorEffect: 'non-scaling-stroke',
  }

  let shape

  switch (nodeType) {
    // --- Специальные символы (раздел 6) ---

    case 'start':
    case 'end':
      // Терминатор рисуется не в SVG: у него важны круговые углы,
      // а preserveAspectRatio="none" растянул бы радиус в эллипс.
      // Здесь форма задаётся CSS-классом .gost-node--start/--end.
      shape = null
      break

    case 'connector':
      // Соединитель — окружность.
      shape = <ellipse cx="50" cy="50" rx="49" ry="49" {...common} />
      break

    case 'comment':
      // Комментарий по ГОСТ — открывающая квадратная скобка:
      // вертикальная сплошная линия слева и две короткие
      // горизонтальные полки вправо от её концов.
      // Влево от центра спинки идёт пунктирная выноска.
      shape = (
        <>
          {/* П-образная скобка: спинка + верхняя и нижняя полки. */}
          <path
            d="M28 8 H64 M28 8 V92 M28 92 H64"
            fill="none"
            stroke="#334155"
            strokeWidth={2.5}
            strokeLinecap="round"
            vectorEffect="non-scaling-stroke"
          />
          {/* Пунктирная выноска влево от центра вертикальной линии. */}
          <line
            x1="28"
            y1="50"
            x2="2"
            y2="50"
            stroke="#334155"
            strokeWidth={1.5}
            strokeDasharray="5 4"
            vectorEffect="non-scaling-stroke"
          />
        </>
      )
      break

    // --- Символы данных (раздел 3) ---

    case 'data':
    case 'io':
      // Данные — параллелограмм.
      shape = <polygon points="22,2 99,2 78,98 1,98" {...common} />
      break

    // --- Символы процесса (раздел 4) ---

    case 'decision':
      // Решение — ромб.
      shape = <polygon points="50,1 99,50 50,99 1,50" {...common} />
      break

    case 'loop_start':
      // Начало цикла — прямоугольник со срезанными ВЕРХНИМИ углами:
      // верхняя кромка короче нижней, фигура «направлена вверх».
      shape = <polygon points="20,2 80,2 99,26 99,98 1,98 1,26" {...common} />
      break

    case 'loop_end':
      // Конец цикла — прямоугольник со срезанными НИЖНИМИ углами:
      // нижняя кромка короче верхней, фигура «направлена вниз».
      shape = <polygon points="1,2 99,2 99,74 80,98 20,98 1,74" {...common} />
      break

    case 'predefined':
      // Предопределённый процесс — прямоугольник с двумя
      // вертикальными линиями по бокам.
      shape = (
        <>
          <rect x="0.75" y="0.75" width="98.5" height="98.5" {...common} />
          <line x1="12" y1="0.75" x2="12" y2="99.25" {...common} />
          <line x1="88" y1="0.75" x2="88" y2="99.25" {...common} />
        </>
      )
      break

    default:
      // Процесс — обычный прямоугольник.
      shape = <rect x="0.75" y="0.75" width="98.5" height="98.5" {...common} />
  }

  // Для терминатора SVG не нужен: форма задаётся CSS-классом.
  if (shape === null) {
    return null
  }

  return (
    <svg
      className={className}
      viewBox="0 0 100 100"
      preserveAspectRatio="none"
      aria-hidden="true"
    >
      {shape}
    </svg>
  )
}
function GostNode({ id, data, selected }) {
  const [editing, setEditing] = useState(false)
  const [value, setValue] = useState(data.label ?? '')
  const inputRef = useRef(null)

  // Когда текст меняется извне (загрузка схемы), подхватываем его.
  useEffect(() => {
    setValue(data.label ?? '')
  }, [data.label])

  useEffect(() => {
    if (editing) {
      inputRef.current?.focus()
      inputRef.current?.select()
    }
  }, [editing])

  function commit() {
    setEditing(false)
    const trimmed = value.trim()
    if (trimmed && trimmed !== data.label) {
      data.onLabelChange?.(id, trimmed)
    } else {
      // Пустой текст не сохраняем: блок без подписи непонятен.
      setValue(data.label ?? '')
    }
  }

  function handleKeyDown(event) {
    if (event.key === 'Enter') {
      event.preventDefault()
      commit()
    } else if (event.key === 'Escape') {
      event.preventDefault()
      setValue(data.label ?? '')
      setEditing(false)
    }
  }

  return (
    <>
      {/* Изменение размера блока: рамка с маркерами появляется
          при выделении узла. */}
      <NodeResizer
        isVisible={selected}
        minWidth={80}
        minHeight={40}
        lineClassName="gost-resize-line"
        handleClassName="gost-resize-handle"
      />

      <div
        className={`gost-node gost-node--${data.nodeType}${selected ? ' is-selected' : ''}`}
        onDoubleClick={() => setEditing(true)}
        title="Двойной клик — изменить текст"
      >
        <GostShape nodeType={data.nodeType} />

        {/* Правило 4.2.4 ГОСТ 19.701-90: линии подходят к символу
            слева или сверху, а исходят справа или снизу.
            Поэтому вход (target) продублирован сверху и слева,
            выход (source) — снизу и справа. Линии направлены
            к центру символа: Handle стоит ровно на стороне. */}
        <Handle type="target" position={Position.Top} id="in-top" />
        <Handle type="target" position={Position.Left} id="in-left" />

        {editing ? (
          <input
            ref={inputRef}
            className="gost-node-input nodrag"
            value={value}
            onChange={(event) => setValue(event.target.value)}
            onBlur={commit}
            onKeyDown={handleKeyDown}
          />
        ) : (
          <span className="gost-node-text">{data.label}</span>
        )}

        <Handle type="source" position={Position.Bottom} id="out-bottom" />
        <Handle type="source" position={Position.Right} id="out-right" />
      </div>
    </>
  )
}

// Диаметр маркера-развилки на линии, px.
const JUNCTION_SIZE = 12

/**
 * Узел-маркер на стрелке.
 *
 * Это маленькая полупрозрачная точка: сама по себе она не видна,
 * пока пользователь не наведёт курсор на линию. За маркер можно
 * потянуть новую стрелку — так делается разветвление (ГОСТ 4.3.1.1).
 *
 * У маркера один вход и один выход: он стоит на линии и пропускает
 * поток насквозь, а боковых точек нет — иначе линия «ломалась» бы.
 */
function JunctionNode({ data, selected }) {
  return (
    <div
      className={`flow-junction${data?.visible || selected ? ' is-visible' : ''}`}
      title="Потяните, чтобы провести новую ветвь"
    >
      <Handle type="target" position={Position.Top} id="j-in" />
      <Handle type="source" position={Position.Bottom} id="j-out" />
    </div>
  )
}

// Один компонент на все типы: вид задаётся классом по data.nodeType.
// Так React не пересоздаёт узлы при смене типа и не теряет состояние.
const nodeTypes = { gost: GostNode, junction: JunctionNode }
// --- Кастомное ребро с подписью -------------------------------------

/**
 * Ребро с подписью условия и выбором формы линии.
 *
 * Подпись рисуется через EdgeText — это SVG-текст внутри холста,
 * поэтому он попадает в экспорт SVG/PNG. Поле ввода при правке
 * выводится через EdgeLabelRenderer отдельным HTML-слоем.
 */
function EditableEdge({
  id,
  sourceX,
  sourceY,
  targetX,
  targetY,
  sourcePosition,
  targetPosition,
  label,
  markerEnd,
  selected,
  data,
}) {
  const [editing, setEditing] = useState(false)
  const [value, setValue] = useState(label ?? '')
  const inputRef = useRef(null)

  useEffect(() => {
    setValue(label ?? '')
  }, [label])

  useEffect(() => {
    if (editing) {
      inputRef.current?.focus()
      inputRef.current?.select()
    }
  }, [editing])

  // Форма линии: пользователь выбирает прямую или ломаную.
  // По умолчанию ломаная — она читается лучше по ГОСТ 4.2.1.
  const edgeKind = data?.edgeKind === 'straight' ? 'straight' : 'smoothstep'

  const [edgePath, labelX, labelY] =
    edgeKind === 'straight'
      ? getStraightPath({ sourceX, sourceY, targetX, targetY })
      : getSmoothStepPath({
          sourceX,
          sourceY,
          sourcePosition,
          targetX,
          targetY,
          targetPosition,
        })

  const text = typeof label === 'string' ? label.trim() : ''

  function commit() {
    setEditing(false)
    const trimmed = value.trim()
    // Пустую подпись разрешаем: у ребра не из decision условия может
    // и не быть. Валидатор отдельно проверит ветви decision.
    if (trimmed !== text) {
      data?.onLabelChange?.(id, trimmed)
    }
  }

  function handleKeyDown(event) {
    if (event.key === 'Enter') {
      event.preventDefault()
      commit()
    } else if (event.key === 'Escape') {
      event.preventDefault()
      setValue(label ?? '')
      setEditing(false)
    }
  }

  // Точка, из которой можно провести ещё одну ветвь.
  // По ГОСТ 4.3.1.1 несколько выходов показывают несколькими линиями
  // от одного символа — то есть из разных source-Handle блока.
  return (
    <>
      <g
        className="editable-edge"
        onDoubleClick={(event) => {
          event.stopPropagation()
          setEditing(true)
        }}
      >
        {/* Невидимая широкая линия: по тонкой линии сложно попасть
            двойным кликом. */}
        <path
          d={edgePath}
          fill="none"
          stroke="transparent"
          strokeWidth={26}
          className="editable-edge-hit"
        />
        <BaseEdge
          id={id}
          path={edgePath}
          markerEnd={markerEnd}
          interactionWidth={26}
        />
        {text && (
          <EdgeText
            x={labelX}
            y={labelY}
            label={text}
            labelShowBg
            labelBgPadding={[4, 2]}
            labelBgBorderRadius={3}
            labelBgStyle={{ fill: '#ffffff', fillOpacity: 0.95 }}
            labelStyle={{ fill: '#1f2933', fontSize: 12 }}
          />
        )}
      </g>

      {editing && (
        <EdgeLabelRenderer>
          <div
            className="edge-label-wrapper nodrag nopan"
            style={{
              transform: `translate(-50%, -50%) translate(${labelX}px, ${labelY}px)`,
            }}
          >
            <input
              ref={inputRef}
              className="edge-label-input"
              value={value}
              placeholder="условие"
              onChange={(event) => setValue(event.target.value)}
              onBlur={commit}
              onKeyDown={handleKeyDown}
              onDoubleClick={(event) => event.stopPropagation()}
            />
          </div>
        </EdgeLabelRenderer>
      )}
    </>
  )
}

const edgeTypes = { editable: EditableEdge }

/**
 * Миниатюра фигуры для панели инструментов.
 *
 * Кнопка выглядит как сам символ ГОСТ, а название написано внутри
 * миниатюры. Форма рисуется тем же GostShape, что и на холсте,
 * поэтому панель всегда соответствует реальному виду блока.
 */
function ToolThumb({ type, label, onAdd }) {
  const isTerminator = type === 'start' || type === 'end'

  return (
    <button
      className={`tool-thumb tool-thumb--${type}`}
      type="button"
      onClick={() => onAdd(type)}
      title={label}
    >
      {isTerminator ? (
        <span className="tool-thumb-terminator" aria-hidden="true" />
      ) : (
        <GostShape nodeType={type} className="tool-thumb-shape" />
      )}
      <span className="tool-thumb-label">{label}</span>
    </button>
  )
}

// --- Инструменты панели --------------------------------------------
// Состав строго по docs/gost_19_701_90.md: символы данных (раздел 3),
// символы процесса (раздел 4) и специальные символы (раздел 6).

const TOOL_GROUPS = [
  {
    title: 'Символы данных',
    tools: [{ type: 'data', label: 'Данные' }],
  },
  {
    title: 'Символы процесса',
    tools: [
      { type: 'process', label: 'Процесс' },
      { type: 'predefined', label: 'Предопределённый процесс' },
      { type: 'decision', label: 'Решение' },
      { type: 'loop_start', label: 'Начало цикла' },
      { type: 'loop_end', label: 'Конец цикла' },
    ],
  },
  {
    title: 'Специальные символы',
    tools: [
      { type: 'start', label: 'Старт' },
      { type: 'end', label: 'Конец' },
      { type: 'connector', label: 'Соединитель' },
      { type: 'comment', label: 'Комментарий' },
    ],
  },
]

// По ГОСТ фигура сама по себе обозначает функцию, поэтому при
// добавлении на холст блок остаётся пустым — текст вписывает
// пользователь. Исключение только для терминаторов: у них сразу
// проставлено «Начало» и «Конец».
const DEFAULT_LABELS = {
  start: 'Начало',
  end: 'Конец',
}

let nodeCounter = 0

function createNode(type, position, onLabelChange) {
  nodeCounter += 1
  return {
    id: `node_${Date.now()}_${nodeCounter}`,
    type: 'gost',
    position,
    data: {
      // Для большинства фигур подпись пустая: контур сам по себе
      // обозначает функцию по ГОСТ.
      label: DEFAULT_LABELS[type] ?? '',
      nodeType: type,
      onLabelChange,
    },
  }
}

// Функции в data не сериализуются в JSON. Убираем их перед сохранением
// и перед отправкой на проверку, чтобы данные были предсказуемы.
function stripHandlers(nodes, edges) {
  return {
    nodes: nodes
      // Маркеры-развилки — служебные элементы холста, в файл и базу
      // они не попадают: при загрузке создаются заново по рёбрам.
      .filter((node) => node.type !== 'junction')
      .map(({ data, ...rest }) => {
        const { onLabelChange, ...cleanData } = data ?? {}
        return { ...rest, data: cleanData }
      }),
    edges: edges.map(({ data, ...rest }) => {
      const { onLabelChange, ...cleanData } = data ?? {}
      return Object.keys(cleanData).length > 0
        ? { ...rest, data: cleanData }
        : rest
    }),
  }
}

/**
 * Приводит массив узлов к формату холста.
 *
 * Используется и при загрузке с сервера, и при импорте JSON: в файле
 * тип блока может лежать в data.nodeType, в data.type или в node.type.
 * Колбэк правки текста нельзя хранить в файле, поэтому он добавляется
 * заново — иначе правка подписей перестанет работать.
 */
function normalizeNodes(rawNodes, onLabelChange) {
  return rawNodes.map((node) => {
    // Маркер-развилка — служебный узел, его вид и поведение
    // задаются отдельным компонентом.
    if (node.type === 'junction' || node.data?.nodeType === 'junction') {
      return {
        ...node,
        type: 'junction',
        draggable: false,
        selectable: false,
        data: {
          edgeId: node.data?.edgeId ?? null,
          slot: node.data?.slot ?? 'middle',
          visible: false,
        },
      }
    }

    const nodeType = node.data?.nodeType ?? node.data?.type ?? node.type
    return {
      ...node,
      // type — имя компонента рендера, а не тип по ГОСТ.
      type: 'gost',
      data: {
        ...(node.data ?? {}),
        label: node.data?.label ?? node.label ?? '',
        nodeType: nodeType === 'gost' || !nodeType ? 'process' : nodeType,
        onLabelChange,
      },
    }
  })
}

/** Приводит массив рёбер к формату холста и подключает правку подписи. */
function normalizeEdges(rawEdges, onLabelChange) {
  return rawEdges.map((edge) => {
    // Схемы, сохранённые до появления четырёх точек соединения,
    // ссылались на старые handle id ("in"/"out"). Таких точек
    // больше нет, и ребро потеряло бы привязку, поэтому сбрасываем
    // устаревшие id — React Flow сам выберет ближайшую точку.
    const { sourceHandle, targetHandle, ...rest } = edge
    const isLegacy =
      (sourceHandle && !sourceHandle.includes('-')) ||
      (targetHandle && !targetHandle.includes('-'))

    return {
      ...EDGE_OPTIONS,
      ...rest,
      ...(isLegacy
        ? {}
        : { sourceHandle, targetHandle }),
      data: { ...(edge.data ?? {}), onLabelChange },
    }
  })
}

/**
 * Вычисляет положение маркеров на ребре.
 *
 * Узел-маркер не знает геометрию ребра, поэтому координаты считаются
 * по позициям блоков. При перемещении блока они пересчитываются —
 * маркеры «едут» вместе с линией.
 *
 * По ГОСТ 4.2.4 линия выходит из правого или нижнего края источника
 * и входит в левый или верхний край приёмника.
 */
function junctionPositions(edge, nodeById) {
  const source = nodeById.get(edge.source)
  const target = nodeById.get(edge.target)
  if (!source || !target) return null

  const sourceW = source.measured?.width ?? source.width ?? 150
  const sourceH = source.measured?.height ?? source.height ?? 60
  const targetW = target.measured?.width ?? target.width ?? 150

  const sx = source.position.x + sourceW / 2
  const sy = source.position.y + sourceH
  const tx = target.position.x + targetW / 2
  const ty = target.position.y

  return {
    start: { x: sx, y: sy + 3 },
    middle: { x: (sx + tx) / 2, y: (sy + ty) / 2 },
    end: { x: tx, y: ty - 3 },
  }
}


/**
 * Проверяет, что содержимое JSON-файла похоже на схему.
 * Возвращает текст ошибки или null, если всё в порядке.
 */
function validateImportedData(value) {
  if (value === null || typeof value !== 'object' || Array.isArray(value)) {
    return 'Файл должен содержать объект с ключами nodes и edges.'
  }
  if (!Array.isArray(value.nodes)) {
    return 'В файле отсутствует массив nodes.'
  }
  if (!Array.isArray(value.edges)) {
    return 'В файле отсутствует массив edges.'
  }
  return null
}

/** Скачивает содержимое data URL под указанным именем файла. */
async function downloadDataUrl(dataUrl, filename) {
  // Превращаем data URL в Blob: так браузер сохранит файл с верным
  // типом, а не попытается открыть его как страницу.
  const response = await fetch(dataUrl)
  const blob = await response.blob()
  saveBlob(blob, filename)
}

/** Сохраняет Blob на устройство под указанным именем. */
function saveBlob(blob, filename) {
  const url = URL.createObjectURL(blob)

  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  link.remove()

  // Даём браузеру время начать скачивание, затем освобождаем память.
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

/** Скачивает текстовый файл (используется для JSON). */
function downloadText(content, filename, mimeType) {
  // BOM не нужен: схема читается как UTF-8 всеми современными парсерами.
  saveBlob(new Blob([content], { type: `${mimeType};charset=utf-8` }), filename)
}

export default function EditorPage() {
  const navigate = useNavigate()
  const { id } = useParams()

  const [nodes, setNodes, onNodesChange] = useNodesState([])
  const [edges, setEdges, onEdgesChange] = useEdgesState([])

  const [name, setName] = useState('Новая схема')
  const [loading, setLoading] = useState(Boolean(id))
  const [loadError, setLoadError] = useState('')
  const [saving, setSaving] = useState(false)
  const [message, setMessage] = useState(null)

  const [checking, setChecking] = useState(false)
  const [checkResult, setCheckResult] = useState(null)

  const [exporting, setExporting] = useState(null)

  // Тип линии для новых рёбер: ломаная (по ГОСТ) или прямая.
  const [defaultEdgeKind, setDefaultEdgeKind] = useState('smoothstep')

  // Выделенное ребро — для переключателя формы линии.
  const selectedEdge = edges.find((edge) => edge.selected) ?? null

  const setEdgeKind = useCallback(
    (edgeId, kind) => {
      setEdges((current) =>
        current.map((edge) =>
          edge.id === edgeId
            ? { ...edge, data: { ...(edge.data ?? {}), edgeKind: kind } }
            : edge,
        ),
      )
    },
    [setEdges],
  )

  // Скрытый input для выбора JSON-файла.
  const fileInputRef = useRef(null)

  // Ребро под курсором — для показа маркеров на этой линии.
  const [hoveredEdgeId, setHoveredEdgeId] = useState(null)

  // Маркеры на линиях живут в общем состоянии узлов, а не вычисляются
  // на лету: иначе React Flow пересоздаёт их на каждом рендере,
  // теряет их измерения и не даёт начать с них соединение.
  useEffect(() => {
    setNodes((current) => {
      const gostNodes = current.filter((node) => node.type !== 'junction')
      const oldJunctions = new Map(
        current
          .filter((node) => node.type === 'junction')
          .map((node) => [node.id, node]),
      )
      const nodeById = new Map(gostNodes.map((node) => [node.id, node]))

      const junctions = []
      for (const edge of edges) {
        const pos = junctionPositions(edge, nodeById)
        if (!pos) continue

        const visible = hoveredEdgeId === edge.id || Boolean(edge.selected)

        for (const slot of ['start', 'middle', 'end']) {
          const id = `junction_${edge.id}_${slot}`
          const old = oldJunctions.get(id)

          // Если позиция не изменилась — переиспользуем прежний объект,
          // чтобы React Flow не перемерял узел без нужды.
          if (
            old &&
            old.position.x === pos[slot].x &&
            old.position.y === pos[slot].y &&
            old.data.visible === visible
          ) {
            junctions.push(old)
            continue
          }

          junctions.push({
            id,
            type: 'junction',
            position: pos[slot],
            width: JUNCTION_SIZE,
            height: JUNCTION_SIZE,
            draggable: false,
            selectable: false,
            data: { edgeId: edge.id, slot, visible },
          })
        }
      }

      // Ничего не поменялось — не трогаем состояние.
      const sameCount = current.length === gostNodes.length + junctions.length
      if (
        sameCount &&
        junctions.every((node) => oldJunctions.get(node.id) === node) &&
        gostNodes.length === current.filter((n) => n.type !== 'junction').length
      ) {
        return current
      }

      return [...gostNodes, ...junctions]
    })
  }, [nodes, edges, hoveredEdgeId, setNodes])


  // Колбэк правки текста должен быть стабильным между рендерами,
  // иначе каждый рендер создавал бы новые data и узлы дёргались.
  const handleLabelChange = useCallback(
    (nodeId, label) => {
      setNodes((current) =>
        current.map((node) =>
          node.id === nodeId
            ? { ...node, data: { ...node.data, label } }
            : node,
        ),
      )
      // После правки результата проверки уже нет — он устарел.
      setCheckResult(null)
    },
    [setNodes],
  )

  const handleEdgeLabelChange = useCallback(
    (edgeId, label) => {
      setEdges((current) =>
        current.map((edge) =>
          edge.id === edgeId ? { ...edge, label } : edge,
        ),
      )
      setCheckResult(null)
    },
    [setEdges],
  )

  // --- Загрузка схемы по id ---------------------------------------
  useEffect(() => {
    if (!id) {
      setLoading(false)
      return
    }

    let cancelled = false
    setLoading(true)
    setLoadError('')

    api
      .get(`/schemas/${id}`)
      .then((response) => {
        if (cancelled) return
        const schema = response.data
        const data = schema.data ?? {}

        setName(schema.name ?? 'Без названия')

        setNodes(normalizeNodes(data.nodes ?? [], handleLabelChange))
        setEdges(normalizeEdges(data.edges ?? [], handleEdgeLabelChange))
      })
      .catch((err) => {
        if (cancelled) return
        setLoadError(
          err.response?.status === 404
            ? 'Схема не найдена или недоступна.'
            : err.response?.data?.detail ?? 'Не удалось загрузить схему.',
        )
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })

    return () => {
      cancelled = true
    }
  }, [id, handleLabelChange, handleEdgeLabelChange, setNodes, setEdges])

  // --- Соединения --------------------------------------------------
  // Новое ребро создаётся без подписи: условие вводит пользователь.
  const onConnect = useCallback(
    (connection) => {
      setEdges((current) =>
        addEdge(
          {
            ...connection,
            ...EDGE_OPTIONS,
            data: {
              onLabelChange: handleEdgeLabelChange,
              edgeKind: defaultEdgeKind,
            },
          },
          current,
        ),
      )
      setCheckResult(null)
    },
    [setEdges, handleEdgeLabelChange, defaultEdgeKind],
  )

  /**
   * Правила допустимых соединений.
   *
   * Разрешаем тянуть ветвь от маркера: он служебный узел на линии,
   * и по ГОСТ 4.3.1.1 от него можно показать дополнительный выход.
   * Остальные правила остаются по умолчанию: соединение не с самим
   * собой и без дублей.
   */
  const isValidConnection = useCallback(
    (connection) => {
      if (connection.source === connection.target) return false

      const exists = edges.some(
        (edge) =>
          edge.source === connection.source &&
          edge.target === connection.target &&
          edge.sourceHandle === connection.sourceHandle &&
          edge.targetHandle === connection.targetHandle,
      )
      return !exists
    },
    [edges],
  )

  const addNode = useCallback(
    (type) => {
      setNodes((current) => {
        const offset = (current.length % 6) * 40
        const position = { x: 120 + offset, y: 80 + offset }
        return [...current, createNode(type, position, handleLabelChange)]
      })
      setCheckResult(null)
      setMessage(null)
    },
    [setNodes, handleLabelChange],
  )

  // --- Сохранение --------------------------------------------------
  async function handleSave() {
    setSaving(true)
    setMessage(null)

    const clean = stripHandlers(nodes, edges)
    const payload = {
      name: name.trim() || 'Без названия',
      data: clean,
    }

    try {
      if (id) {
        await api.put(`/schemas/${id}`, payload)
        setMessage({ type: 'success', text: 'Схема сохранена.' })
      } else {
        const response = await api.post('/schemas', payload)
        setMessage({ type: 'success', text: 'Схема создана.' })
        navigate(`/editor/${response.data.id}`, { replace: true })
      }
    } catch (err) {
      const detail = err.response?.data?.detail
      setMessage({
        type: 'error',
        text:
          typeof detail === 'string' ? detail : 'Не удалось сохранить схему.',
      })
    } finally {
      setSaving(false)
    }
  }

  // --- Проверка по ГОСТ --------------------------------------------
  async function handleValidate() {
    setChecking(true)
    setCheckResult(null)
    setMessage(null)

    try {
      const clean = stripHandlers(nodes, edges)
      const response = await api.post('/schemas/validate', clean)
      setCheckResult(response.data)
    } catch (err) {
      const detail = err.response?.data?.detail
      setMessage({
        type: 'error',
        text:
          typeof detail === 'string'
            ? detail
            : 'Не удалось проверить схему.',
      })
    } finally {
      setChecking(false)
    }
  }

  // --- Экспорт в SVG и PNG -----------------------------------------
  async function handleExport(format) {    if (nodes.length === 0) {
      setMessage({ type: 'error', text: 'На холсте пока нет блоков.' })
      return
    }

    const viewport = document.querySelector('.react-flow__viewport')
    if (!viewport) {
      setMessage({ type: 'error', text: 'Холст ещё не готов.' })
      return
    }

    setExporting(format)
    setMessage(null)

    try {
      const bounds = getNodesBounds(nodes)
      const padding = 48
      const width = Math.max(Math.ceil(bounds.width + padding * 2), 240)
      const height = Math.max(Math.ceil(bounds.height + padding * 2), 240)

      // Подбираем масштаб так, чтобы все блоки поместились в кадр.
      const viewportTransform = getViewportForBounds(
        bounds,
        width,
        height,
        0.5,
        2,
      )

      const options = {
        backgroundColor: '#ffffff',
        width,
        height,
        style: {
          width: `${width}px`,
          height: `${height}px`,
          transform: `translate(${viewportTransform.x}px, ${viewportTransform.y}px) scale(${viewportTransform.zoom})`,
        },
        // Служебные элементы редактора не должны попадать в картинку.
        // Класс на body здесь не работает: html-to-image клонирует
        // поддерево холста, а не всю страницу, поэтому отбираем узлы
        // явно через filter.
        filter: (node) => {
          const cls = node?.classList
          if (!cls) return true
          return (
            !cls.contains('react-flow__handle') &&
            !cls.contains('react-flow__controls') &&
            !cls.contains('react-flow__panel') &&
            !cls.contains('react-flow__attribution')
          )
        },
      }

      if (format === 'svg') {
        const dataUrl = await toSvg(viewport, options)
        await downloadDataUrl(dataUrl, 'schema.svg')
      } else {
        const dataUrl = await toPng(viewport, { ...options, pixelRatio: 2 })
        await downloadDataUrl(dataUrl, 'schema.png')
      }

      setMessage({
        type: 'success',
        text: format === 'svg' ? 'Файл schema.svg скачан.' : 'Файл schema.png скачан.',
      })
    } catch (err) {
      setMessage({
        type: 'error',
        text: `Не удалось экспортировать: ${err?.message ?? 'неизвестная ошибка'}`,
      })
    } finally {
      setExporting(null)
    }
  }

  // --- Работа с JSON-файлами ---------------------------------------
  function handleDownloadJson() {
    const clean = stripHandlers(nodes, edges)
    const json = JSON.stringify(clean, null, 2)
    downloadText(json, 'schema.json', 'application/json')
    setMessage({ type: 'success', text: 'Файл schema.json скачан.' })
  }

  function handlePickJson() {
    // Сбрасываем значение, чтобы повторный выбор того же файла
    // тоже вызывал onChange.
    if (fileInputRef.current) {
      fileInputRef.current.value = ''
      fileInputRef.current.click()
    }
  }

  async function handleJsonFile(event) {
    const file = event.target.files?.[0]
    if (!file) return

    setMessage(null)
    setCheckResult(null)

    let parsed
    try {
      const text = await file.text()
      parsed = JSON.parse(text)
    } catch {
      window.alert('Не удалось прочитать файл: это не корректный JSON.')
      return
    }

    const error = validateImportedData(parsed)
    if (error) {
      window.alert(`Файл не похож на схему. ${error}`)
      return
    }

    // Заменяем содержимое холста целиком.
    setNodes(normalizeNodes(parsed.nodes, handleLabelChange))
    setEdges(normalizeEdges(parsed.edges, handleEdgeLabelChange))
    setMessage({
      type: 'success',
      text: `Загружено из файла: блоков ${parsed.nodes.length}, связей ${parsed.edges.length}.`,
    })
  }

  if (loading) {
    return (
      <div className="page">
        <p className="muted">Загрузка схемы…</p>
      </div>
    )
  }

  if (loadError) {
    return (
      <div className="page">
        <div className="alert alert-error">{loadError}</div>
        <button
          className="button button-secondary"
          type="button"
          onClick={() => navigate('/dashboard')}
        >
          ← Вернуться к списку
        </button>
      </div>
    )
  }

  return (
    <div className="editor-page">
      <header className="editor-header">
        <button
          className="button button-secondary"
          type="button"
          onClick={() => navigate('/dashboard')}
        >
          ← Назад
        </button>

        <input
          className="input editor-name"
          type="text"
          value={name}
          onChange={(event) => setName(event.target.value)}
          placeholder="Название схемы"
          maxLength={255}
          aria-label="Название схемы"
        />

        {message && (
          <span
            className={`editor-message editor-message--${message.type}`}
            role="status"
          >
            {message.text}
          </span>
        )}

        <button
          className="button button-secondary button-auto"
          type="button"
          onClick={handleValidate}
          disabled={checking}
        >
          {checking ? 'Проверка…' : 'Проверить схему'}
        </button>

        <button
          className="button button-primary button-auto"
          type="button"
          onClick={handleSave}
          disabled={saving}
        >
          {saving ? 'Сохранение…' : 'Сохранить'}
        </button>

        {/* Работа с файлами и экспорт — в шапке, чтобы левая панель
            осталась только списком фигур. */}
        <div className="header-divider" aria-hidden="true" />

        <div className="header-group">
          <button
            className="button button-secondary button-auto"
            type="button"
            onClick={handleDownloadJson}
            title="Скачать схему в файл JSON"
          >
            Скачать JSON
          </button>
          <button
            className="button button-secondary button-auto"
            type="button"
            onClick={handlePickJson}
            title="Загрузить схему из файла JSON"
          >
            Загрузить JSON
          </button>
          <input
            ref={fileInputRef}
            className="visually-hidden"
            type="file"
            accept="application/json,.json"
            onChange={handleJsonFile}
            aria-label="Выбрать JSON-файл схемы"
          />
        </div>

        <div className="header-group">
          <button
            className="button button-secondary button-auto"
            type="button"
            onClick={() => handleExport('svg')}
            disabled={exporting !== null}
            title="Скачать схему как SVG"
          >
            {exporting === 'svg' ? 'Скачивание…' : 'SVG'}
          </button>
          <button
            className="button button-secondary button-auto"
            type="button"
            onClick={() => handleExport('png')}
            disabled={exporting !== null}
            title="Скачать схему как PNG"
          >
            {exporting === 'png' ? 'Скачивание…' : 'PNG'}
          </button>
        </div>
      </header>

      <div className="editor-body">
        <aside className="editor-toolbar">
          <h2 className="toolbar-title">Блоки</h2>
          {TOOL_GROUPS.map((group, index) => (
            <div
              className={`tool-group${index > 0 ? ' tool-group--spaced' : ''}`}
              key={group.title}
            >
              <h3 className="tool-group-title">{group.title}</h3>
              {group.tools.map((tool) => (
                <ToolThumb
                  key={tool.type}
                  type={tool.type}
                  label={tool.label}
                  onAdd={addNode}
                />
              ))}
            </div>
          ))}

          <p className="toolbar-hint muted">
            Двойной клик по блоку или по линии связи — изменить текст.
            Линию можно перетащить за конец, чтобы соединить с другим блоком.
          </p>
        </aside>

        <div className="editor-canvas">
          <ReactFlow
            nodes={nodes}
            edges={edges}
            onNodesChange={onNodesChange}
            onEdgesChange={onEdgesChange}
            onConnect={onConnect}
            isValidConnection={isValidConnection}
            // При наведении на линию показываем её маркеры-развилки.
            onEdgeMouseEnter={(_, edge) => setHoveredEdgeId(edge.id)}
            onEdgeMouseLeave={() => setHoveredEdgeId(null)}
            nodeTypes={nodeTypes}
            edgeTypes={edgeTypes}
            defaultEdgeOptions={EDGE_OPTIONS}
            // Панорамирование — средней и правой кнопкой мыши,
            // а левая отдана рамке выделения (иначе selectionOnDrag
            // не работает: конфликтует с перетаскиванием холста).
            panOnDrag={[1, 2]}
            selectionOnDrag
            // Shift/Ctrl добавляют элементы к уже выделенным.
            selectionKeyCode="Shift"
            multiSelectionKeyCode={['Shift', 'Control', 'Meta']}
            selectionMode="partial"
            zoomOnScroll
            // Привязка к сетке: блоки «прилипают» к узлам с шагом 20 px.
            snapToGrid
            snapGrid={[20, 20]}
            // Удаление выделенного по Delete или Backspace.
            deleteKeyCode={['Delete', 'Backspace']}
            proOptions={{ hideAttribution: true }}
          >
            <Background variant={BackgroundVariant.Lines} gap={20} size={1} color="#cbd5e1" />
            <Controls />
          </ReactFlow>
        </div>

        <aside className="editor-results">
          <h2 className="toolbar-title">Проверка</h2>

          {/* Тип линии: выбор для новых рёбер и для выделенного ребра. */}
          <div className="edge-kind-box">
            <h3 className="tool-group-title">Тип линии</h3>
            <div className="segmented">
              <button
                className={`segmented-button${(selectedEdge ? selectedEdge.data?.edgeKind !== 'straight' : defaultEdgeKind !== 'straight') ? ' is-active' : ''}`}
                type="button"
                onClick={() => {
                  if (selectedEdge) {
                    setEdgeKind(selectedEdge.id, 'smoothstep')
                  } else {
                    setDefaultEdgeKind('smoothstep')
                  }
                }}
              >
                Ломаная
              </button>
              <button
                className={`segmented-button${(selectedEdge ? selectedEdge.data?.edgeKind === 'straight' : defaultEdgeKind === 'straight') ? ' is-active' : ''}`}
                type="button"
                onClick={() => {
                  if (selectedEdge) {
                    setEdgeKind(selectedEdge.id, 'straight')
                  } else {
                    setDefaultEdgeKind('straight')
                  }
                }}
              >
                Прямая
              </button>
            </div>
            <p className="edge-kind-hint muted">
              {selectedEdge
                ? 'Применяется к выделенной линии.'
                : 'Применяется к новым линиям. Выделите линию, чтобы изменить её.'}
            </p>
          </div>

          {!checkResult && (
            <p className="muted results-hint">
              Нажмите «Проверить схему», чтобы найти ошибки построения
              по ГОСТ 19.701-90.
            </p>
          )}

          {checkResult?.valid && (
            <div className="alert alert-success">
              Ошибок не найдено — схема корректна.
            </div>
          )}

          {checkResult && !checkResult.valid && (
            <>
              <p className="muted results-count">
                Найдено ошибок: {checkResult.errors.length}
              </p>
              <ul className="error-list">
                {checkResult.errors.map((error, index) => (
                  <li
                    className="error-item"
                    key={`${error.code}-${error.element_id ?? 'none'}-${index}`}
                  >
                    <span className="error-code">{error.code}</span>
                    <span className="error-text">{error.message}</span>
                    {error.element_id && (
                      <span className="error-element">
                        Элемент: {error.element_id}
                      </span>
                    )}
                  </li>
                ))}
              </ul>
            </>
          )}
        </aside>
      </div>
    </div>
  )
}

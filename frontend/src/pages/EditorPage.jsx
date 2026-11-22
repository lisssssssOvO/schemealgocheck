import { useCallback, useEffect, useRef, useState } from 'react'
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
  Position,
  ReactFlow,
  addEdge,
  getNodesBounds,
  getSmoothStepPath,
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
function GostShape({ nodeType }) {
  const common = {
    fill: '#ffffff',
    stroke: '#334155',
    strokeWidth: 1.5,
    vectorEffect: 'non-scaling-stroke',
  }

  let shape

  switch (nodeType) {
    case 'start':
    case 'end':
      // Терминатор — прямоугольник со скруглёнными углами («стадион»).
      shape = <rect x="0.75" y="0.75" width="98.5" height="98.5" rx="20" {...common} />
      break

    case 'decision':
      // Решение — ромб.
      shape = <polygon points="50,1 99,50 50,99 1,50" {...common} />
      break

    case 'io':
      // Данные — параллелограмм.
      shape = <polygon points="22,2 99,2 78,98 1,98" {...common} />
      break

    case 'predefined':
      // Предопределённый процесс — прямоугольник с двумя вертикальными линиями.
      shape = (
        <>
          <rect x="0.75" y="0.75" width="98.5" height="98.5" {...common} />
          <line x1="12" y1="0.75" x2="12" y2="99.25" {...common} />
          <line x1="88" y1="0.75" x2="88" y2="99.25" {...common} />
        </>
      )
      break

    case 'connector':
      // Соединитель — окружность.
      shape = <ellipse cx="50" cy="50" rx="49" ry="49" {...common} />
      break

    default:
      // Процесс — обычный прямоугольник.
      shape = <rect x="0.75" y="0.75" width="98.5" height="98.5" {...common} />
  }

  return (
    <svg
      className="gost-node-shape"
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
    <div
      className={`gost-node gost-node--${data.nodeType}${selected ? ' is-selected' : ''}`}
      onDoubleClick={() => setEditing(true)}
      title="Двойной клик — изменить текст"
    >
      <GostShape nodeType={data.nodeType} />

      <Handle type="target" position={Position.Top} id="in" />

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

      <Handle type="source" position={Position.Bottom} id="out" />
    </div>
  )
}

// Один компонент на все типы: вид задаётся классом по data.nodeType.
// Так React не пересоздаёт узлы при смене типа и не теряет состояние.
const nodeTypes = { gost: GostNode }

// --- Кастомное ребро с подписью -------------------------------------

/**
 * Ребро с подписью условия.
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

  const [edgePath, labelX, labelY] = getSmoothStepPath({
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

// --- Инструменты панели --------------------------------------------

const TOOLS = [
  { type: 'start', label: 'Старт' },
  { type: 'end', label: 'Конец' },
  { type: 'process', label: 'Процесс' },
  { type: 'decision', label: 'Решение' },
  { type: 'io', label: 'Ввод/Вывод' },
  { type: 'predefined', label: 'Предопределённый' },
  { type: 'connector', label: 'Соединитель' },
]

const DEFAULT_LABELS = {
  start: 'Начало',
  end: 'Конец',
  process: 'Процесс',
  decision: 'Условие?',
  io: 'Ввод/вывод',
  predefined: 'Подпрограмма',
  connector: 'Соединитель',
}

let nodeCounter = 0

function createNode(type, position, onLabelChange) {
  nodeCounter += 1
  return {
    id: `node_${Date.now()}_${nodeCounter}`,
    type: 'gost',
    position,
    data: {
      label: DEFAULT_LABELS[type] ?? type,
      nodeType: type,
      onLabelChange,
    },
  }
}

// Функции в data не сериализуются в JSON. Убираем их перед сохранением
// и перед отправкой на проверку, чтобы данные были предсказуемы.
function stripHandlers(nodes, edges) {
  return {
    nodes: nodes.map(({ data, ...rest }) => {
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
  return rawEdges.map((edge) => ({
    ...EDGE_OPTIONS,
    ...edge,
    data: { ...(edge.data ?? {}), onLabelChange },
  }))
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

  // Скрытый input для выбора JSON-файла.
  const fileInputRef = useRef(null)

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
            data: { onLabelChange: handleEdgeLabelChange },
          },
          current,
        ),
      )
      setCheckResult(null)
    },
    [setEdges, handleEdgeLabelChange],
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
      </header>

      <div className="editor-body">
        <aside className="editor-toolbar">
          <h2 className="toolbar-title">Блоки</h2>
          {TOOLS.map((tool) => (
            <button
              key={tool.type}
              className={`tool-button tool-button--${tool.type}`}
              type="button"
              onClick={() => addNode(tool.type)}
            >
              {tool.label}
            </button>
          ))}

          <h2 className="toolbar-title toolbar-title--section">Файл</h2>
          <button
            className="tool-button"
            type="button"
            onClick={handleDownloadJson}
          >
            Скачать JSON
          </button>
          <button
            className="tool-button"
            type="button"
            onClick={handlePickJson}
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

          <h2 className="toolbar-title toolbar-title--section">Экспорт</h2>
          <button
            className="tool-button"
            type="button"
            onClick={() => handleExport('svg')}
            disabled={exporting !== null}
          >
            {exporting === 'svg' ? 'Скачивание…' : 'Скачать SVG'}
          </button>
          <button
            className="tool-button"
            type="button"
            onClick={() => handleExport('png')}
            disabled={exporting !== null}
          >
            {exporting === 'png' ? 'Скачивание…' : 'Скачать PNG'}
          </button>

          <p className="toolbar-hint muted">
            Двойной клик по блоку или по линии связи — изменить текст.
          </p>
        </aside>

        <div className="editor-canvas">
          <ReactFlow
            nodes={nodes}
            edges={edges}
            onNodesChange={onNodesChange}
            onEdgesChange={onEdgesChange}
            onConnect={onConnect}
            nodeTypes={nodeTypes}
            edgeTypes={edgeTypes}
            defaultEdgeOptions={EDGE_OPTIONS}
            panOnDrag
            zoomOnScroll
            proOptions={{ hideAttribution: true }}
          >
            <Background variant={BackgroundVariant.Dots} gap={16} size={1} />
            <Controls />
          </ReactFlow>
        </div>

        <aside className="editor-results">
          <h2 className="toolbar-title">Проверка</h2>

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

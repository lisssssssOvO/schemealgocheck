import { useCallback, useEffect, useRef, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import {
  Background,
  BackgroundVariant,
  Controls,
  Handle,
  MarkerType,
  Position,
  ReactFlow,
  addEdge,
  useEdgesState,
  useNodesState,
} from '@xyflow/react'
import '@xyflow/react/dist/style.css'

import api from '../api/client.js'

// --- Общие настройки рёбер ------------------------------------------
// Стрелка на конце обязательна: по ГОСТ направление потока показывают
// именно стрелки-указатели.
const EDGE_OPTIONS = {
  type: 'smoothstep',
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

// Функции в data не сериализуются в JSON — перед сохранением убираем их.
function stripHandlers(nodes) {
  return nodes.map(({ data, ...rest }) => {
    const { onLabelChange, ...cleanData } = data ?? {}
    return { ...rest, data: cleanData }
  })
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

        const loadedNodes = (data.nodes ?? []).map((node) => ({
          ...node,
          // Старые схемы могли сохранять тип как node.type,
          // а новый холст ждёт data.nodeType.
          type: 'gost',
          data: {
            ...(node.data ?? {}),
            label: node.data?.label ?? node.label ?? '',
            nodeType: node.data?.nodeType ?? node.type ?? 'process',
            onLabelChange: handleLabelChange,
          },
        }))

        setNodes(loadedNodes)
        setEdges(
          (data.edges ?? []).map((edge) => ({ ...EDGE_OPTIONS, ...edge })),
        )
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
  }, [id, handleLabelChange, setNodes, setEdges])

  // --- Соединения --------------------------------------------------
  const onConnect = useCallback(
    (connection) => {
      setEdges((current) => addEdge({ ...connection, ...EDGE_OPTIONS }, current))
      setCheckResult(null)
    },
    [setEdges],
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

    const payload = {
      name: name.trim() || 'Без названия',
      data: { nodes: stripHandlers(nodes), edges },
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
      const response = await api.post('/schemas/validate', {
        nodes: stripHandlers(nodes),
        edges,
      })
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
        </aside>

        <div className="editor-canvas">
          <ReactFlow
            nodes={nodes}
            edges={edges}
            onNodesChange={onNodesChange}
            onEdgesChange={onEdgesChange}
            onConnect={onConnect}
            nodeTypes={nodeTypes}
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

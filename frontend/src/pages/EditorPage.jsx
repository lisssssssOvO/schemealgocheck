import { useCallback, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import {
  Background,
  BackgroundVariant,
  Controls,
  Handle,
  Position,
  ReactFlow,
  addEdge,
  useEdgesState,
  useNodesState,
} from '@xyflow/react'
import '@xyflow/react/dist/style.css'

import api from '../api/client.js'

// --- Кастомные узлы -------------------------------------------------
// Пока это простые рамки с текстом; формы по ГОСТ добавим позже.
// Классы .gost-node и .gost-node--<тип> задают вид в styles/index.css.

function createNodeComponent(className) {
  return function GostNode({ data }) {
    return (
      <div className={`gost-node ${className}`}>
        {/* Вход сверху, выход снизу — стандартное направление потока. */}
        <Handle type="target" position={Position.Top} />
        <span className="gost-node-text">{data.label}</span>
        <Handle type="source" position={Position.Bottom} />
      </div>
    )
  }
}

const nodeTypes = {
  start: createNodeComponent('gost-node--start'),
  end: createNodeComponent('gost-node--end'),
  process: createNodeComponent('gost-node--process'),
  decision: createNodeComponent('gost-node--decision'),
  io: createNodeComponent('gost-node--io'),
  predefined: createNodeComponent('gost-node--predefined'),
  connector: createNodeComponent('gost-node--connector'),
}

// --- Инструменты панели --------------------------------------------
// Порядок соответствует логике построения схемы.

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

// Счётчик нужен, чтобы id узлов не повторялись в пределах сессии.
let nodeCounter = 0

function createNode(type, position) {
  nodeCounter += 1
  return {
    id: `node_${Date.now()}_${nodeCounter}`,
    type,
    position,
    data: { label: DEFAULT_LABELS[type] ?? type },
  }
}

export default function EditorPage() {
  const navigate = useNavigate()
  const { id } = useParams()

  const [nodes, setNodes, onNodesChange] = useNodesState([])
  const [edges, setEdges, onEdgesChange] = useEdgesState([])

  const [name, setName] = useState('Новая схема')
  const [saving, setSaving] = useState(false)
  const [message, setMessage] = useState(null)

  // Соединение блоков: новые рёбра получают стрелку на конце.
  const onConnect = useCallback(
    (connection) => {
      setEdges((current) =>
        addEdge({ ...connection, type: 'smoothstep' }, current),
      )
    },
    [setEdges],
  )

  // Новый блок ставится со сдвигом, чтобы не накладывался на предыдущий.
  const addNode = useCallback(
    (type) => {
      setNodes((current) => {
        const offset = (current.length % 6) * 40
        const position = { x: 120 + offset, y: 80 + offset }
        return [...current, createNode(type, position)]
      })
      setMessage(null)
    },
    [setNodes],
  )

  async function handleSave() {
    setSaving(true)
    setMessage(null)

    const payload = {
      name: name.trim() || 'Без названия',
      data: { nodes, edges },
    }

    try {
      if (id) {
        await api.put(`/schemas/${id}`, payload)
        setMessage({ type: 'success', text: 'Схема сохранена.' })
      } else {
        const response = await api.post('/schemas', payload)
        setMessage({ type: 'success', text: 'Схема создана.' })
        // Переходим на адрес с id, чтобы следующие сохранения обновляли
        // эту же схему, а не создавали новую.
        navigate(`/editor/${response.data.id}`, { replace: true })
      }
    } catch (err) {
      const detail = err.response?.data?.detail
      setMessage({
        type: 'error',
        text:
          typeof detail === 'string'
            ? detail
            : 'Не удалось сохранить схему.',
      })
    } finally {
      setSaving(false)
    }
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
              className="tool-button"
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
            // Панорамирование перетаскиванием и зум колесом.
            panOnDrag
            zoomOnScroll
            proOptions={{ hideAttribution: true }}
          >
            <Background variant={BackgroundVariant.Dots} gap={16} size={1} />
            <Controls />
          </ReactFlow>
        </div>
      </div>
    </div>
  )
}

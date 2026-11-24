import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import {
  addEdge,
  getNodesBounds,
  getViewportForBounds,
  useEdgesState,
  useNodesState,
} from '@xyflow/react'
import { toPng, toSvg } from 'html-to-image'

import api from '../api/client.js'
import {
  DEFAULT_NODE_HEIGHT,
  DEFAULT_NODE_WIDTH,
  EDGE_OPTIONS,
  createNode,
  nextNodeId,
  normalizeEdges,
  normalizeNodes,
  stripHandlers,
  validateImportedData,
} from '../lib/graph.js'
import { downloadDataUrl, downloadText } from '../lib/download.js'

/**
 * Вся логика редактора схемы.
 *
 * Хук держит состояние холста, историю изменений, загрузку и
 * сохранение, проверку по ГОСТ, экспорт и импорт файлов. Страница
 * остаётся тонкой: она только раскладывает разметку и передаёт
 * значения в Toolbar, ValidationPanel и ReactFlow.
 *
 * Поведение и порядок вызовов сохранены прежними — это перенос
 * кода, а не переработка алгоритмов.
 */
export default function useEditor() {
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

  // Выделенный блок — для панели форматирования текста.
  const selectedNode = nodes.find((node) => node.selected) ?? null

  // --- История изменений (undo / redo) -------------------------------
  // Храним снимки { nodes, edges } без функций.
  // Отдельный ref для «не записывать историю во время восстановления».
  const handleLabelChangeRef = useRef(null)
  const handleEdgeLabelChangeRef = useRef(null)
  const interactionHandlersRef = useRef({})
  const historyRef = useRef({ past: [], future: [] })
  const restoringRef = useRef(false)
  const lastSnapshotRef = useRef('')
  const [historyVersion, setHistoryVersion] = useState(0)

  // Актуальные узлы и связи для снимков: колбэки конца жеста
  // срабатывают вне рендера и не видят свежее состояние из замыкания.
  const nodesRef = useRef(nodes)
  const edgesRef = useRef(edges)

  useEffect(() => {
    nodesRef.current = nodes
    edgesRef.current = edges
  }, [nodes, edges])

  const snapshot = useCallback(
    (nodeList, edgeList) =>
      JSON.stringify({
        nodes: nodeList.map((node) => ({
          id: node.id,
          type: node.type,
          position: node.position,
          width: node.width,
          height: node.height,
          data: stripHandlers([node], []).nodes[0]?.data ?? {},
        })),
        edges: edgeList.map((edge) => ({
          id: edge.id,
          source: edge.source,
          target: edge.target,
          sourceHandle: edge.sourceHandle,
          targetHandle: edge.targetHandle,
          label: edge.label,
          type: edge.type,
          data: stripHandlers([], [edge]).edges[0]?.data ?? {},
        })),
      }),
    [],
  )

  /**
   * Записывает текущее состояние в историю как отдельный шаг.
   *
   * Вызывается ровно один раз в конце каждого действия: после
   * перетаскивания, ресайза, правки текста, добавления, удаления,
   * создания связи или вставки. Промежуточные состояния (каждый
   * пиксель движения) в историю не попадают, поэтому Undo
   * откатывает действие целиком, а не по частям.
   */
  const commitHistory = useCallback(() => {
    if (restoringRef.current) return

    const current = snapshot(nodesRef.current, edgesRef.current)
    if (current === lastSnapshotRef.current) return

    const history = historyRef.current
    if (lastSnapshotRef.current) {
      history.past.push(lastSnapshotRef.current)
      // Ограничиваем историю, чтобы не копить память бесконечно.
      if (history.past.length > 100) history.past.shift()
    }
    history.future = []
    lastSnapshotRef.current = current
    setHistoryVersion((v) => v + 1)
  }, [snapshot])

  // Первичный снимок: при открытии схемы история пуста, но точку
  // отсчёта запомнить нужно, иначе первый Undo нечего восстанавливать.
  useEffect(() => {
    if (restoringRef.current) return
    if (lastSnapshotRef.current) return
    if (nodes.length === 0 && edges.length === 0) return
    lastSnapshotRef.current = snapshot(nodes, edges)
    setHistoryVersion((v) => v + 1)
  }, [nodes, edges, snapshot])

  /**
   * Конец жеста (перетаскивание или ресайз).
   *
   * Снимок берётся здесь, когда состояние уже финальное.
   * Небольшая задержка нужна, чтобы React успел применить
   * последнее изменение позиции/размера перед снятием снимка.
   */
  const endInteraction = useCallback(() => {
    setTimeout(() => commitHistory(), 0)
  }, [commitHistory])

  const beginInteraction = useCallback(() => {
    // Ничего не делаем: снимок пишется только в конце действия.
  }, [])

  /**
   * Меняет оформление текста у выделенного блока.
   *
   * Настройки хранятся в data узла (fontSize, textAlign), поэтому
   * сохраняются вместе со схемой и переживают перезагрузку.
   */
  const setNodeTextStyle = useCallback(
    (patch) => {
      if (!selectedNode) return
      setNodes((current) =>
        current.map((node) =>
          node.id === selectedNode.id
            ? { ...node, data: { ...node.data, ...patch } }
            : node,
        ),
      )
      setTimeout(() => commitHistory(), 0)
    },
    [selectedNode, setNodes, commitHistory],
  )

  const restore = useCallback(
    (json) => {
      if (!json) return
      const parsed = JSON.parse(json)

      restoringRef.current = true
      setNodes(
        normalizeNodes(
          parsed.nodes,
          handleLabelChangeRef.current,
          interactionHandlersRef.current,
        ),
      )
      setEdges(normalizeEdges(parsed.edges, handleEdgeLabelChangeRef.current))
      lastSnapshotRef.current = json

      // Снимаем флаг после того, как эффект отработает.
      setTimeout(() => {
        restoringRef.current = false
      }, 0)
    },
    [setNodes, setEdges],
  )

  const undo = useCallback(() => {
    const history = historyRef.current
    if (history.past.length === 0) return

    const previous = history.past.pop()
    if (lastSnapshotRef.current) history.future.push(lastSnapshotRef.current)
    restore(previous)
    setHistoryVersion((v) => v + 1)
  }, [restore])

  const redo = useCallback(() => {
    const history = historyRef.current
    if (history.future.length === 0) return

    const next = history.future.pop()
    if (lastSnapshotRef.current) history.past.push(lastSnapshotRef.current)
    restore(next)
    setHistoryVersion((v) => v + 1)
  }, [restore])

  // historyVersion меняется при каждом шаге истории — от него
  // зависят доступность кнопок отмены и повтора.
  const canUndo = useMemo(
    () => historyRef.current.past.length > 0,
    [historyVersion],
  )
  const canRedo = useMemo(
    () => historyRef.current.future.length > 0,
    [historyVersion],
  )

  // Буфер обмена для узлов и рёбер.
  const clipboardRef = useRef(null)

  /** Копирует выделенные узлы и связи между ними. */
  const copySelection = useCallback(() => {
    const pickedNodes = nodes.filter((node) => node.selected)
    if (pickedNodes.length === 0) return

    const ids = new Set(pickedNodes.map((node) => node.id))
    // Копируем только связи, оба конца которых тоже выделены:
    // иначе ребро «повисло» бы на несуществующем узле.
    const pickedEdges = edges.filter(
      (edge) => ids.has(edge.source) && ids.has(edge.target),
    )

    clipboardRef.current = {
      nodes: JSON.parse(snapshot(pickedNodes, [])).nodes,
      edges: JSON.parse(snapshot([], pickedEdges)).edges,
    }
  }, [nodes, edges, snapshot])

  /** Вставляет скопированное со сдвигом, чтобы не наложить поверх. */
  const pasteSelection = useCallback(() => {
    const clip = clipboardRef.current
    if (!clip || clip.nodes.length === 0) return

    const suffix = `_copy${nextNodeId('')}`
    const idMap = new Map()

    const newNodes = clip.nodes.map((node) => {
      const newId = `${node.id}${suffix}`
      idMap.set(node.id, newId)
      return {
        ...node,
        id: newId,
        position: { x: node.position.x + 32, y: node.position.y + 32 },
        selected: true,
        data: {
          ...(node.data ?? {}),
          onLabelChange: handleLabelChangeRef.current,
        },
      }
    })

    const newEdges = clip.edges
      .filter((edge) => idMap.has(edge.source) && idMap.has(edge.target))
      .map((edge) => ({
        ...edge,
        id: `${edge.id}${suffix}`,
        source: idMap.get(edge.source),
        target: idMap.get(edge.target),
        selected: false,
        data: {
          ...(edge.data ?? {}),
          onLabelChange: handleEdgeLabelChangeRef.current,
        },
      }))

    setNodes((current) => [
      ...current.map((node) => ({ ...node, selected: false })),
      ...newNodes,
    ])
    setEdges((current) => [
      ...current.map((edge) => ({ ...edge, selected: false })),
      ...newEdges,
    ])
    setCheckResult(null)
    setTimeout(() => commitHistory(), 0)
  }, [setNodes, setEdges, commitHistory])

  // Горячие клавиши. Пропускаем события, когда пользователь печатает
  // в поле ввода: там Ctrl+C/V/Z должны работать по-своему.
  useEffect(() => {
    function onKeyDown(event) {
      const target = event.target
      const tag = target?.tagName
      const isTyping =
        tag === 'INPUT' || tag === 'TEXTAREA' || target?.isContentEditable

      const ctrl = event.ctrlKey || event.metaKey
      if (!ctrl) return

      const key = event.key.toLowerCase()

      if (isTyping) return

      if (key === 'z' && !event.shiftKey) {
        event.preventDefault()
        undo()
      } else if ((key === 'z' && event.shiftKey) || key === 'y') {
        event.preventDefault()
        redo()
      } else if (key === 'c') {
        event.preventDefault()
        copySelection()
      } else if (key === 'v') {
        event.preventDefault()
        pasteSelection()
      }
    }

    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [undo, redo, copySelection, pasteSelection])

  // Колбэк правки текста должен быть стабильным между рендерами,
  // иначе каждый рендер создавал бы новые data и узлы дёргались.
  // Снимок истории берётся здесь: колбэк вызывается один раз,
  // когда пользователь закончил ввод (Enter или клик мимо).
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
      setTimeout(() => commitHistory(), 0)
    },
    [setNodes, commitHistory],
  )

  /**
   * Правка произвольных полей узла.
   *
   * Используется границами цикла: имя (`loopName`) и условие
   * (`condition`) хранятся в data рядом с подписью.
   */
  const handleNodeDataChange = useCallback(
    (nodeId, patch) => {
      setNodes((current) =>
        current.map((node) =>
          node.id === nodeId
            ? { ...node, data: { ...node.data, ...patch } }
            : node,
        ),
      )
      setCheckResult(null)
      setTimeout(() => commitHistory(), 0)
    },
    [setNodes, commitHistory],
  )

  const handleEdgeLabelChange = useCallback(
    (edgeId, label) => {
      setEdges((current) =>
        current.map((edge) =>
          edge.id === edgeId ? { ...edge, label } : edge,
        ),
      )
      setCheckResult(null)
      setTimeout(() => commitHistory(), 0)
    },
    [setEdges, commitHistory],
  )

  // Колбэки жеста передаются в data узла: через них NodeResizer
  // сообщает о начале и конце изменения размера.
  // Объявлены здесь, потому что нужны уже при загрузке схемы.
  const interactionHandlers = useMemo(
    () => ({
      onInteractionStart: beginInteraction,
      onInteractionEnd: endInteraction,
      // Правка полей-реквизитов (имя цикла, условие).
      onDataChange: handleNodeDataChange,
    }),
    [beginInteraction, endInteraction, handleNodeDataChange],
  )

  // Ссылки нужны восстановлению истории: оно живёт выше по коду,
  // где эти обработчики ещё не объявлены.
  useEffect(() => {
    handleLabelChangeRef.current = handleLabelChange
    handleEdgeLabelChangeRef.current = handleEdgeLabelChange
    interactionHandlersRef.current = interactionHandlers
  }, [handleLabelChange, handleEdgeLabelChange, interactionHandlers])

  // --- Загрузка схемы по id -----------------------------------------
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

        setNodes(
          normalizeNodes(
            data.nodes ?? [],
            handleLabelChange,
            interactionHandlers,
          ),
        )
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

  // --- Соединения ---------------------------------------------------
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
      setTimeout(() => commitHistory(), 0)
    },
    [setEdges, handleEdgeLabelChange, commitHistory],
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
        return [
          ...current,
          createNode(type, position, handleLabelChange, interactionHandlers),
        ]
      })
      setCheckResult(null)
      setMessage(null)
      setTimeout(() => commitHistory(), 0)
    },
    [setNodes, handleLabelChange, interactionHandlers, commitHistory],
  )

  // --- Сохранение ---------------------------------------------------
  const handleSave = useCallback(async () => {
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
  }, [nodes, edges, name, id, navigate])

  // --- Проверка по ГОСТ ---------------------------------------------
  const handleValidate = useCallback(async () => {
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
  }, [nodes, edges])

  // --- Экспорт в SVG и PNG ------------------------------------------
  const handleExport = useCallback(
    async (format) => {
      if (nodes.length === 0) {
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
              !cls.contains('react-flow__attribution') &&
              // Служебные элементы редактора: полосы захвата сегментов,
              // их подсветка и ручки. В картинке они не нужны.
              !cls.contains('edge-segment-hit') &&
              !cls.contains('edge-segment-highlight') &&
              !cls.contains('edge-segment-handle')
            )
          },
        }

        // Служебные элементы перетаскивания скрываются на время снимка.
        // html-to-image клонирует SVG целиком (cloneNode(true)) и не
        // применяет к его детям CSS, поэтому фильтр и классы не
        // работают. display: none на SVG-элементах в клоне не скрывает
        // фигуру, поэтому дополнительно обнуляем видимость.
        const serviceNodes = viewport.querySelectorAll(
          '.edge-segment-hit, .edge-segment-highlight, .edge-segment-handle',
        )
        const restoreStyles = []
        serviceNodes.forEach((node) => {
          restoreStyles.push([node, node.getAttribute('style')])
          node.style.display = 'none'
          node.style.visibility = 'hidden'
          node.style.opacity = '0'
        })

        try {
          if (format === 'svg') {
            const dataUrl = await toSvg(viewport, options)
            await downloadDataUrl(dataUrl, 'schema.svg')
          } else {
            const dataUrl = await toPng(viewport, { ...options, pixelRatio: 2 })
            await downloadDataUrl(dataUrl, 'schema.png')
          }
        } finally {
          restoreStyles.forEach(([node, previous]) => {
            if (previous === null) node.removeAttribute('style')
            else node.setAttribute('style', previous)
          })
        }

        setMessage({
          type: 'success',
          text:
            format === 'svg'
              ? 'Файл schema.svg скачан.'
              : 'Файл schema.png скачан.',
        })
      } catch (err) {
        setMessage({
          type: 'error',
          text: `Не удалось экспортировать: ${err?.message ?? 'неизвестная ошибка'}`,
        })
      } finally {
        setExporting(null)
      }
    },
    [nodes],
  )

  const handleExportSvg = useCallback(() => handleExport('svg'), [handleExport])
  const handleExportPng = useCallback(() => handleExport('png'), [handleExport])

  // --- Работа с JSON-файлами ----------------------------------------
  const handleDownloadJson = useCallback(() => {
    const clean = stripHandlers(nodes, edges)
    const json = JSON.stringify(clean, null, 2)
    downloadText(json, 'schema.json', 'application/json')
    setMessage({ type: 'success', text: 'Файл schema.json скачан.' })
  }, [nodes, edges])

  /**
   * Выбор файла открывает сам Toolbar: скрытый input живёт в шапке.
   * Хук только сбрасывает прошлый результат, чтобы сообщение
   * о предыдущей операции не путало пользователя.
   */
  const handleLoad = useCallback(() => {
    setMessage(null)
  }, [])

  /** Разбирает выбранный JSON-файл и заменяет содержимое холста. */
  const handleUploadJson = useCallback(
    async (file) => {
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
      setNodes(
        normalizeNodes(parsed.nodes, handleLabelChange, interactionHandlers),
      )
      setEdges(normalizeEdges(parsed.edges, handleEdgeLabelChange))
      setMessage({
        type: 'success',
        text: `Загружено из файла: блоков ${parsed.nodes.length}, связей ${parsed.edges.length}.`,
      })
    },
    [
      handleLabelChange,
      handleEdgeLabelChange,
      interactionHandlers,
      setNodes,
      setEdges,
    ],
  )

  /** Возврат к списку схем. */
  const goBack = useCallback(() => navigate('/dashboard'), [navigate])

  // Экземпляр React Flow нужен, чтобы навести камеру на проблемный
  // элемент при клике по ошибке проверки.
  const flowRef = useRef(null)
  const onInit = useCallback((instance) => {
    flowRef.current = instance
  }, [])

  /** Центр узла в координатах холста. */
  const nodeCenter = useCallback((node) => {
    const width = node.measured?.width ?? node.width ?? DEFAULT_NODE_WIDTH
    const height = node.measured?.height ?? node.height ?? DEFAULT_NODE_HEIGHT
    return {
      x: node.position.x + width / 2,
      y: node.position.y + height / 2,
    }
  }, [])

  /**
   * Временно подсвечивает элемент схемы.
   *
   * Класс ставится на DOM-элемент React Flow: у узлов и рёбер свои
   * обёртки с data-id. Через 2.5 с класс снимается. Императивная
   * правка DOM здесь уместна: подсветка живёт секунды и не является
   * частью данных схемы, поэтому не должна попадать в состояние
   * узлов и в историю изменений.
   */
  const highlightRef = useRef(null)
  const highlightElement = useCallback((elementId, kind) => {
    if (highlightRef.current) {
      clearTimeout(highlightRef.current.timer)
      highlightRef.current.node?.classList.remove('is-highlighted')
    }

    const selector =
      kind === 'edge'
        ? `.react-flow__edge[data-id="${CSS.escape(elementId)}"]`
        : `.react-flow__node[data-id="${CSS.escape(elementId)}"]`

    // Класс ставим в следующем кадре: выделение узла через setNodes
    // вызывает перерисовку React, и className элемента перезаписывается.
    // Если применить класс сразу, React его сотрёт в том же тике.
    const apply = () => {
      const node = document.querySelector(selector)
      if (!node) return

      node.classList.add('is-highlighted')
      const timer = setTimeout(() => {
        node.classList.remove('is-highlighted')
        if (highlightRef.current?.node === node) highlightRef.current = null
      }, 2500)

      highlightRef.current = { node, timer }
    }

    requestAnimationFrame(() => requestAnimationFrame(apply))
  }, [])

  /**
   * Показывает проблемный элемент из списка ошибок.
   *
   * Универсально работает и для узлов, и для рёбер:
   * - узел — центрируем камеру на его центре;
   * - ребро — берём его узлы source и target и центрируем камеру
   *   на середине отрезка между их центрами.
   */
  const focusElement = useCallback(
    (elementId) => {
      const instance = flowRef.current
      if (!instance || !elementId) return

      const node = instance.getNode(elementId)
      if (node) {
        setNodes((current) =>
          current.map((item) => ({ ...item, selected: item.id === elementId })),
        )
        const center = nodeCenter(node)
        instance.setCenter(center.x, center.y, { zoom: 1, duration: 400 })
        highlightElement(elementId, 'node')
        return
      }

      const edge = instance.getEdge(elementId)
      if (!edge) return

      const source = instance.getNode(edge.source)
      const target = instance.getNode(edge.target)
      if (!source || !target) return

      // Середина между центрами концевых блоков — там же проходит
      // линия ребра, поэтому камера показывает саму стрелку.
      const from = nodeCenter(source)
      const to = nodeCenter(target)
      instance.setCenter((from.x + to.x) / 2, (from.y + to.y) / 2, {
        zoom: 1,
        duration: 400,
      })
      highlightElement(elementId, 'edge')
    },
    [setNodes, nodeCenter, highlightElement],
  )

  return {
    // Холст.
    nodes,
    edges,
    onNodesChange,
    onEdgesChange,
    onConnect,
    isValidConnection,
    onInit,

    // Действия.
    addNode,
    undo,
    redo,
    canUndo,
    canRedo,
    commitHistory,
    beginInteraction,
    endInteraction,

    // Шапка и левая панель.
    name,
    setName,
    message,
    saving,
    checking,
    exporting,
    goBack,

    // Загрузка.
    loading,
    loadError,

    // Правая панель.
    selectedNode,
    setNodeTextStyle,
    focusNode: focusElement,
    valid: checkResult ? checkResult.valid : null,
    errors: checkResult?.errors ?? [],

    // Операции.
    handleSave,
    handleValidate,
    handleExportSvg,
    handleExportPng,
    handleDownloadJson,
    handleLoad,
    handleUploadJson,
  }
}

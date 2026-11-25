import { useCallback, useEffect, useMemo, useRef } from 'react'
import { addEdge } from '@xyflow/react'

import {
  DEFAULT_NODE_HEIGHT,
  DEFAULT_NODE_WIDTH,
  EDGE_OPTIONS,
  createNode,
} from '../lib/graph.js'

/**
 * Действия редактора: правка данных блоков и связей, соединения,
 * выделение и переход к проблемному элементу схемы.
 *
 * Всё, что здесь меняет схему, заканчивается вызовом commitHistory —
 * поэтому правки попадают в историю одной записью на действие.
 *
 * Колбэки для узлов должны быть стабильными между рендерами: иначе
 * каждый рендер создавал бы новые data и узлы дёргались. Поэтому всё
 * обёрнуто в useCallback и вынесено в ref-объекты для тех хуков,
 * которые вызываются раньше этого.
 */
export default function useEditorActions({
  nodes,
  edges,
  setNodes,
  setEdges,
  selectedNode,
  commitHistory,
  beginInteraction,
  endInteraction,
  handleLabelChangeRef,
  handleEdgeLabelChangeRef,
  interactionHandlersRef,
  statusRef,
}) {
  // Сеттеры объявлены в useEditorSave, который вызывается позже,
  // поэтому обращаемся к ним через ref: к моменту действий
  // пользователя они уже заполнены.
  const clearCheckResult = useCallback(() => {
    statusRef.current.setCheckResult?.(null)
  }, [statusRef])

  const clearMessage = useCallback(() => {
    statusRef.current.setMessage?.(null)
  }, [statusRef])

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
      clearCheckResult()
      setTimeout(() => commitHistory(), 0)
    },
    [setNodes, commitHistory, clearCheckResult],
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
      clearCheckResult()
      setTimeout(() => commitHistory(), 0)
    },
    [setNodes, commitHistory, clearCheckResult],
  )

  const handleEdgeLabelChange = useCallback(
    (edgeId, label) => {
      setEdges((current) =>
        current.map((edge) =>
          edge.id === edgeId ? { ...edge, label } : edge,
        ),
      )
      clearCheckResult()
      setTimeout(() => commitHistory(), 0)
    },
    [setEdges, commitHistory, clearCheckResult],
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

  // Ссылки нужны восстановлению истории и загрузке схемы: они живут
  // выше по коду, где эти обработчики ещё не объявлены.
  useEffect(() => {
    handleLabelChangeRef.current = handleLabelChange
    handleEdgeLabelChangeRef.current = handleEdgeLabelChange
    interactionHandlersRef.current = interactionHandlers
  }, [
    handleLabelChange,
    handleEdgeLabelChange,
    interactionHandlers,
    handleLabelChangeRef,
    handleEdgeLabelChangeRef,
    interactionHandlersRef,
  ])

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
      clearCheckResult()
      setTimeout(() => commitHistory(), 0)
    },
    [setEdges, handleEdgeLabelChange, commitHistory, clearCheckResult],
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
      clearCheckResult()
      clearMessage()
      setTimeout(() => commitHistory(), 0)
    },
    [
      setNodes,
      handleLabelChange,
      interactionHandlers,
      commitHistory,
      clearCheckResult,
      clearMessage,
    ],
  )

  // --- Переход к проблемному элементу -------------------------------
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
    setNodeTextStyle,
    handleLabelChange,
    handleNodeDataChange,
    handleEdgeLabelChange,
    interactionHandlers,
    onConnect,
    isValidConnection,
    addNode,
    onInit,
    focusElement,
  }
}

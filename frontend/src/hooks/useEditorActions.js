import { useCallback, useEffect, useMemo, useRef } from 'react'
import { addEdge, reconnectEdge } from '@xyflow/react'

// блоки решения: у них подпись ветви на стрелке
const DECISION_TYPES = new Set(['decision', 'decision_multi'])

import {
  DEFAULT_NODE_HEIGHT,
  DEFAULT_NODE_WIDTH,
  EDGE_OPTIONS,
  createNode,
} from '../lib/graph.js'
import { createCommentNode, findCommentFor } from '../lib/comments.js'

// правки данных, связи и переход к ошибкам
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
  // чистит результат проверки через ref
  const clearCheckResult = useCallback(() => {
    statusRef.current.setCheckResult?.(null)
  }, [statusRef])

  // чистит сообщение через ref
  const clearMessage = useCallback(() => {
    statusRef.current.setMessage?.(null)
  }, [statusRef])

  // меняет шрифт и выравнивание узла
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

  // правит подпись узла
  const handleLabelChange = useCallback(
    (nodeId, label) => {
      setNodes((current) =>
        current.map((node) =>
          node.id === nodeId
            ? { ...node, data: { ...node.data, label } }
            : node,
        ),
      )
      clearCheckResult()
      setTimeout(() => commitHistory(), 0)
    },
    [setNodes, commitHistory, clearCheckResult],
  )

  // правит произвольные поля в data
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

  // добавляет комментарий справа от выделенного блока
  const addComment = useCallback(() => {
    if (!selectedNode) return
    // Ориентируемся на реально существующий комментарий, а не на ссылку
    // commentId: она могла остаться после удаления узла.
    if (findCommentFor(nodes, selectedNode.id)) return

    const comment = createCommentNode(selectedNode, {
      onLabelChange: handleLabelChange,
      interaction: interactionHandlersRef.current,
    })

    setNodes((current) => [
      ...current.map((node) => {
        if (node.id === selectedNode.id) {
          // Родитель остаётся выделенным: пользователь тут же правит
          // текст комментария в правой панели.
          return {
            ...node,
            data: { ...node.data, commentId: comment.id },
          }
        }
        return { ...node, selected: false }
      }),
      comment,
    ])
    clearCheckResult()
    setTimeout(() => commitHistory(), 0)
  }, [
    selectedNode,
    nodes,
    setNodes,
    handleLabelChange,
    interactionHandlersRef,
    commitHistory,
    clearCheckResult,
  ])

  // правит текст комментария выделенного блока
  const updateComment = useCallback(
    (text) => {
      if (!selectedNode) return
      const comment = findCommentFor(nodes, selectedNode.id)
      if (!comment) return

      setNodes((current) =>
        current.map((node) =>
          node.id === comment.id
            ? { ...node, data: { ...node.data, label: text } }
            : node,
        ),
      )
      clearCheckResult()
      setTimeout(() => commitHistory(), 0)
    },
    [selectedNode, nodes, setNodes, commitHistory, clearCheckResult],
  )

  // правит подпись ребра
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

  const interactionHandlers = useMemo(
    () => ({
      onInteractionStart: beginInteraction,
      onInteractionEnd: endInteraction,
      onDataChange: handleNodeDataChange,
    }),
    [beginInteraction, endInteraction, handleNodeDataChange],
  )

  // Ссылки нужны хукам, объявленным выше: история и загрузка читают их до создания обработчиков.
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

  // добавляет новую связь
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

  // переподключает конец готового ребра к другому блоку
  const onReconnect = useCallback(
    (oldEdge, connection) => {
      setEdges((current) =>
        reconnectEdge(oldEdge, connection, current, {
          shouldReplaceId: false,
        }),
      )
      clearCheckResult()
      setTimeout(() => commitHistory(), 0)
    },
    [setEdges, commitHistory, clearCheckResult],
  )

  // не даёт соединить узел с собой и дубли,
  // а также ограничивает число стрелок из блока
  const reconnectingEdgeRef = useRef(null)

  const isValidConnection = useCallback(
    (connection) => {
      if (connection.source === connection.target) return false

      // Ребро, которое сейчас переподключают, из проверок исключаем:
      // иначе оно блокировало бы само себя.
      const movingId = reconnectingEdgeRef.current?.id
      const otherEdges = movingId
        ? edges.filter((edge) => edge.id !== movingId)
        : edges

      const exists = otherEdges.some(
        (edge) =>
          edge.source === connection.source &&
          edge.target === connection.target &&
          edge.sourceHandle === connection.sourceHandle &&
          edge.targetHandle === connection.targetHandle,
      )
      if (exists) return false

      const sourceNode = nodes.find((node) => node.id === connection.source)
      const targetNode = nodes.find((node) => node.id === connection.target)
      const sourceType = sourceNode?.data?.nodeType ?? sourceNode?.type
      const targetType = targetNode?.data?.nodeType ?? targetNode?.type

      // Комментарий — аннотация: связей у него нет.
      if (sourceType === 'comment' || targetType === 'comment') return false

      // Парные соединители — одна логическая точка: стрелка между ними
      // была бы петлёй в никуда.
      if (sourceType === 'connector' && targetType === 'connector') {
        const sourceName = String(sourceNode?.data?.label ?? '')
          .trim()
          .toLowerCase()
        const targetName = String(targetNode?.data?.label ?? '')
          .trim()
          .toLowerCase()
        if (sourceName && sourceName === targetName) return false
      }

      // У «Конца» исходящих связей быть не может (правило 3 бэкенда).
      if (sourceType === 'end') return false

      const hasIncoming = (nodeId) =>
        otherEdges.some((edge) => edge.target === nodeId)
      const hasOutgoing = (nodeId) =>
        otherEdges.some((edge) => edge.source === nodeId)

      // Соединитель — либо слияние входов, либо продолжение одним выходом.
      if (targetType === 'connector' && hasOutgoing(connection.target)) {
        return false
      }
      if (sourceType === 'connector') {
        if (hasIncoming(connection.source)) return false
        const fromConnector = otherEdges.filter(
          (edge) => edge.source === connection.source,
        ).length
        if (fromConnector >= 1) return false
      }

      const fromSameHandle = otherEdges.filter(
        (edge) =>
          edge.source === connection.source &&
          edge.sourceHandle === connection.sourceHandle,
      ).length

      // У «Начала» ровно один выход (правило 2 бэкенда).
      if (sourceType === 'start') {
        return !hasOutgoing(connection.source)
      }

      // «Множественное решение» — общий нижний выход, стрелок сколько угодно.
      if (sourceType === 'decision_multi') return true

      // Обычное «Решение»: две ветви с разных точек, по одной на точку.
      if (sourceType === 'decision') {
        const fromNode = otherEdges.filter(
          (edge) => edge.source === connection.source,
        ).length
        if (fromNode >= 2) return false
        return fromSameHandle === 0
      }

      // Все остальные блоки: из одной точки только одна стрелка.
      return fromSameHandle === 0
    },
    [edges, nodes],
  )

  // запоминает ребро, которое тянут за конец
  const onReconnectStart = useCallback((_event, edge) => {
    reconnectingEdgeRef.current = edge
  }, [])

  // забывает переподключаемое ребро
  const onReconnectEnd = useCallback(() => {
    reconnectingEdgeRef.current = null
  }, [])

  // добавляет блок на холст со смещением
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

  const flowRef = useRef(null)
  // запоминает экземпляр React Flow
  const onInit = useCallback((instance) => {
    flowRef.current = instance
  }, [])

  // считает центр узла
  const nodeCenter = useCallback((node) => {
    const width = node.measured?.width ?? node.width ?? DEFAULT_NODE_WIDTH
    const height = node.measured?.height ?? node.height ?? DEFAULT_NODE_HEIGHT
    return {
      x: node.position.x + width / 2,
      y: node.position.y + height / 2,
    }
  }, [])

  const highlightRef = useRef(null)
  // подсвечивает элемент на пару секунд
  const highlightElement = useCallback((elementId, kind) => {
    if (highlightRef.current) {
      clearTimeout(highlightRef.current.timer)
      highlightRef.current.node?.classList.remove('is-highlighted')
    }

    const selector =
      kind === 'edge'
        ? `.react-flow__edge[data-id="${CSS.escape(elementId)}"]`
        : `.react-flow__node[data-id="${CSS.escape(elementId)}"]`

    // ставит класс подсветки в следующем кадре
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

  // наводит камеру на проблемный элемент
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
    addComment,
    updateComment,
    interactionHandlers,
    onConnect,
    onReconnect,
    onReconnectStart,
    onReconnectEnd,
    isValidConnection,
    addNode,
    onInit,
    focusElement,
  }
}

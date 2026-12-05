import { useCallback, useEffect, useMemo, useRef } from 'react'
import { addEdge, reconnectEdge } from '@xyflow/react'

import {
  DEFAULT_NODE_HEIGHT,
  DEFAULT_NODE_WIDTH,
  EDGE_OPTIONS,
  createNode,
} from '../lib/graph.js'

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

  // не даёт соединить узел с собой и дубли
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
    interactionHandlers,
    onConnect,
    onReconnect,
    isValidConnection,
    addNode,
    onInit,
    focusElement,
  }
}

import { useCallback, useEffect, useMemo, useRef, useState } from 'react'

import { normalizeEdges, normalizeNodes, stripHandlers } from '../lib/graph.js'

// снимки состояния, отмена и повтор
export default function useEditorHistory({
  nodes,
  edges,
  setNodes,
  setEdges,
  handleLabelChangeRef,
  handleEdgeLabelChangeRef,
  interactionHandlersRef,
}) {
  const historyRef = useRef({ past: [], future: [] })
  const restoringRef = useRef(false)
  const lastSnapshotRef = useRef('')
  const [historyVersion, setHistoryVersion] = useState(0)

  const nodesRef = useRef(nodes)
  const edgesRef = useRef(edges)

  useEffect(() => {
    nodesRef.current = nodes
    edgesRef.current = edges
  }, [nodes, edges])

  // делает снимок холста без функций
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

  // пишет шаг в историю
  const commitHistory = useCallback(() => {
    if (restoringRef.current) return

    const current = snapshot(nodesRef.current, edgesRef.current)
    if (current === lastSnapshotRef.current) return

    const history = historyRef.current
    if (lastSnapshotRef.current) {
      history.past.push(lastSnapshotRef.current)
      if (history.past.length > 100) history.past.shift()
    }
    history.future = []
    lastSnapshotRef.current = current
    setHistoryVersion((v) => v + 1)
  }, [snapshot])

  useEffect(() => {
    if (restoringRef.current) return
    if (lastSnapshotRef.current) return
    if (nodes.length === 0 && edges.length === 0) return
    lastSnapshotRef.current = snapshot(nodes, edges)
    setHistoryVersion((v) => v + 1)
  }, [nodes, edges, snapshot])

  // снимает снимок после жеста
  const endInteraction = useCallback(() => {
    setTimeout(() => commitHistory(), 0)
  }, [commitHistory])

  // пусто: снимок пишется в конце жеста
  const beginInteraction = useCallback(() => {
  }, [])

  // восстанавливает холст из снимка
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

      setTimeout(() => {
        restoringRef.current = false
      }, 0)
    },
    [setNodes, setEdges, handleLabelChangeRef, handleEdgeLabelChangeRef, interactionHandlersRef],
  )

  // откатывает на шаг назад
  const undo = useCallback(() => {
    const history = historyRef.current
    if (history.past.length === 0) return

    const previous = history.past.pop()
    if (lastSnapshotRef.current) history.future.push(lastSnapshotRef.current)
    restore(previous)
    setHistoryVersion((v) => v + 1)
  }, [restore])

  // возвращает отменённый шаг
  const redo = useCallback(() => {
    const history = historyRef.current
    if (history.future.length === 0) return

    const next = history.future.pop()
    if (lastSnapshotRef.current) history.past.push(lastSnapshotRef.current)
    restore(next)
    setHistoryVersion((v) => v + 1)
  }, [restore])

  const canUndo = useMemo(
    () => historyRef.current.past.length > 0,
    [historyVersion],
  )
  const canRedo = useMemo(
    () => historyRef.current.future.length > 0,
    [historyVersion],
  )

  return {
    snapshot,
    commitHistory,
    undo,
    redo,
    canUndo,
    canRedo,
    historyVersion,
    beginInteraction,
    endInteraction,
  }
}

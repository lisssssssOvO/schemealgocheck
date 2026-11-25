import { useCallback, useEffect, useMemo, useRef, useState } from 'react'

import { normalizeEdges, normalizeNodes, stripHandlers } from '../lib/graph.js'

/**
 * История изменений схемы: снимки состояния, отмена и повтор.
 *
 * Храним снимки { nodes, edges } без функций, поэтому сравнение строк
 * даёт точное «изменилось ли что-нибудь». Промежуточные состояния
 * (каждый пиксель перетаскивания) в историю не попадают: commitHistory
 * вызывается один раз в конце действия.
 *
 * `beginInteraction` и `endInteraction` живут здесь же: они относятся
 * к снимкам, а не к правке данных.
 *
 * Ссылки на обработчики приходят снаружи: восстановление истории
 * подключает колбэки заново, но объявлены они в useEditorActions —
 * этот хук вызывается раньше, поэтому получает ref-объекты, которые
 * заполняются эффектом в useEditorActions.
 */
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
    [setNodes, setEdges, handleLabelChangeRef, handleEdgeLabelChangeRef, interactionHandlersRef],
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

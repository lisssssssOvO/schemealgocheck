import { useCallback, useRef } from 'react'

import { nextNodeId } from '../lib/graph.js'

/**
 * Буфер обмена редактора: копирование и вставка выделенного.
 *
 * Копируются только связи, оба конца которых тоже выделены, иначе
 * ребро повисло бы на несуществующем узле. Вставка сдвигает блоки,
 * чтобы они не наложились поверх исходных.
 *
 * Снимок подготовленных данных берётся через `snapshot` из истории:
 * он же убирает функции из data, поэтому в буфере лежат чистые данные.
 */
export default function useEditorClipboard({
  nodes,
  edges,
  setNodes,
  setEdges,
  snapshot,
  commitHistory,
  setCheckResult,
  handleLabelChangeRef,
  handleEdgeLabelChangeRef,
}) {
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
  }, [
    setNodes,
    setEdges,
    setCheckResult,
    commitHistory,
    handleLabelChangeRef,
    handleEdgeLabelChangeRef,
  ])

  return {
    copySelection,
    pasteSelection,
  }
}

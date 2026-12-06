import { MarkerType } from '@xyflow/react'

export const EDGE_OPTIONS = {
  type: 'editable',
  markerEnd: { type: MarkerType.ArrowClosed, width: 18, height: 18 },
}

export const DEFAULT_NODE_WIDTH = 150

export const DEFAULT_NODE_HEIGHT = 60

const NODE_SIZES = {
  decision: { width: 150, height: 96 },
  decision_multi: { width: 150, height: 96 },
  start: { width: 150, height: 64 },
  end: { width: 150, height: 64 },
  terminator: { width: 150, height: 64 },
  loop_start: { width: 150, height: 84 },
  loop_end: { width: 150, height: 84 },
  connector: { width: 64, height: 64 },
  comment: { width: 200, height: 80 },
}

// размер блока по типу фигуры
function defaultNodeSize(type) {
  return NODE_SIZES[type] ?? {
    width: DEFAULT_NODE_WIDTH,
    height: DEFAULT_NODE_HEIGHT,
  }
}

const DEFAULT_LABELS = {
  start: 'Начало',
  end: 'Конец',
  terminator: '',
  comment: '',
}

let nodeCounter = 0

// выдаёт новому блоку уникальный внутренний номер
export function nextNodeId(prefix = 'node') {
  nodeCounter += 1
  return `${prefix}_${Date.now()}_${nodeCounter}`
}

// создаёт блок нужного типа
export function createNode(type, position, onLabelChange, interaction) {
  const size = defaultNodeSize(type)

  return {
    id: nextNodeId(),
    type,
    position,
    width: size.width,
    height: size.height,
    data: {
      label: DEFAULT_LABELS[type] ?? '',
      nodeType: type,
      onLabelChange,
      ...(interaction ?? {}),
    },
  }
}

// убирает из настроек блока внутренние обработчики, которые нельзя сохранить в файл
export function stripHandlers(nodes, edges) {
  return {
    nodes: nodes.map(({ data, ...rest }) => {
      const {
        onLabelChange,
        onInteractionStart,
        onInteractionEnd,
        onDataChange,
        ...cleanData
      } = data ?? {}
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

// приводит блоки с сервера к виду, понятному холсту
export function normalizeNodes(rawNodes, onLabelChange, interaction) {
  return rawNodes.map((node) => {
    const nodeType = node.data?.nodeType ?? node.data?.type ?? node.type
    const resolved =
      nodeType === 'gost' || !nodeType ? 'process' : nodeType

    const size = defaultNodeSize(resolved)
    const savedWidth = node.width
    const savedHeight = node.height
    const width =
      savedWidth === undefined || savedWidth === DEFAULT_NODE_WIDTH
        ? size.width
        : savedWidth
    const height =
      savedHeight === undefined || savedHeight === DEFAULT_NODE_HEIGHT
        ? size.height
        : savedHeight

    return {
      ...node,
      type: resolved,
      width,
      height,
      data: {
        ...(node.data ?? {}),
        label: node.data?.label ?? node.label ?? '',
        nodeType: resolved,
        onLabelChange,
        ...(interaction ?? {}),
      },
    }
  })
}

const VALID_SOURCE_HANDLES = new Set(['out', 'out-left', 'out-right'])
const VALID_TARGET_HANDLES = new Set(['in'])

// приводит стрелки в порядок: убирает старые метки точек соединения
export function normalizeEdges(rawEdges, onLabelChange) {
  return rawEdges.map((edge) => {
    const { sourceHandle, targetHandle, ...rest } = edge

    const keepSource = !sourceHandle || VALID_SOURCE_HANDLES.has(sourceHandle)
    const keepTarget = !targetHandle || VALID_TARGET_HANDLES.has(targetHandle)

    return {
      ...EDGE_OPTIONS,
      ...rest,
      ...(keepSource ? { sourceHandle } : null),
      ...(keepTarget ? { targetHandle } : null),
      data: {
        ...(edge.data ?? {}),
        onLabelChange,
      },
    }
  })
}

// запоминает состояние холста, чтобы потом понять, что схема изменилась
export function canvasSnapshot(nodes, edges) {
  return JSON.stringify({
    nodes: nodes.map((node) => ({
      id: node.id,
      type: node.type,
      position: node.position,
      width: node.width,
      height: node.height,
      data: stripHandlers([node], []).nodes[0]?.data ?? {},
    })),
    edges: edges.map((edge) => ({
      id: edge.id,
      source: edge.source,
      target: edge.target,
      sourceHandle: edge.sourceHandle,
      targetHandle: edge.targetHandle,
      label: edge.label,
      type: edge.type,
      data: stripHandlers([], [edge]).edges[0]?.data ?? {},
    })),
  })
}

// проверяет, что в файле лежит описание схемы
export function validateImportedData(value) {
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

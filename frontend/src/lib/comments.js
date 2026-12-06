// Комментарий — не отдельный блок схемы, а свойство родительского блока.
//
// Связь хранится на самом комментарии: data.parentId (кто его держит)
// и data.offset (смещение относительно родителя). Позиция комментария
// всегда вычисляется из позиции родителя, поэтому при перемещении блока
// комментарий едет вместе с ним, а при удалении родителя исчезает.

import { nextNodeId } from './graph.js'

export const COMMENT_TYPE = 'comment'

export const COMMENT_WIDTH = 180

export const COMMENT_HEIGHT = 72

// расстояние от правого края блока до комментария
const COMMENT_GAP = 10

// тип узла с учётом обоих форматов хранения
export function nodeTypeOf(node) {
  return node?.data?.nodeType ?? node?.type
}

// создаёт комментарий, привязанный к родительскому блоку
export function createCommentNode(parent, callbacks = {}) {
  const parentWidth = parent.measured?.width ?? parent.width ?? 150
  const parentHeight = parent.measured?.height ?? parent.height ?? 60
  // Строго справа от блока, по вертикали — по центру блока,
  // чтобы выноска была ровной горизонтальной линией.
  const offset = {
    x: parentWidth + COMMENT_GAP,
    y: Math.round((parentHeight - COMMENT_HEIGHT) / 2),
  }

  return {
    id: nextNodeId('comment'),
    type: COMMENT_TYPE,
    position: {
      x: parent.position.x + offset.x,
      y: parent.position.y + offset.y,
    },
    width: COMMENT_WIDTH,
    height: COMMENT_HEIGHT,
    selected: false,
    data: {
      label: '',
      nodeType: COMMENT_TYPE,
      parentId: parent.id,
      offset,
      onLabelChange: callbacks.onLabelChange,
      ...(callbacks.interaction ?? {}),
    },
  }
}

// ставит комментарий в позицию относительно родителя
function placeNearParent(comment, parent) {
  const offset = comment.data?.offset ?? { x: 0, y: 0 }
  return {
    ...comment,
    position: {
      x: parent.position.x + offset.x,
      y: parent.position.y + offset.y,
    },
  }
}

// Запоминает смещение после перетаскивания самого комментария.
// По вертикали комментарий встаёт на центр блока: тогда линия соединения
// всегда горизонтальная и упирается точно в край (у ромба — в вершину).
function rememberOffset(comment, parent) {
  const parentHeight = parent.measured?.height ?? parent.height ?? 60
  const commentHeight = comment.measured?.height ?? comment.height ?? 72
  const offset = {
    x: comment.position.x - parent.position.x,
    y: Math.round((parentHeight - commentHeight) / 2),
  }
  return {
    ...comment,
    position: {
      x: comment.position.x,
      y: parent.position.y + offset.y,
    },
    data: {
      ...comment.data,
      offset,
    },
  }
}

// находит комментарий выделенного блока
export function findCommentFor(nodes, parentId) {
  return (
    nodes.find(
      (node) =>
        nodeTypeOf(node) === COMMENT_TYPE &&
        node.data?.parentId === parentId,
    ) ?? null
  )
}

// Проверяет, изменились ли координаты между двумя версиями узла.
function moved(before, after) {
  if (!before || !after) return false
  return (
    before.position?.x !== after.position?.x ||
    before.position?.y !== after.position?.y
  )
}

// Применяет изменения холста и поддерживает связь комментариев с блоками.
//
// NodeChangeset из React Flow не отдаёт список всех изменений, поэтому
// удаление обрабатывается отдельно в onNodesDelete, а здесь мы следим
// только за перемещением: комментарий едет за родителем либо запоминает
// своё смещение.
export function applyChangesWithComments(nodes, changes) {
  const next = changes.applyTo(nodes)

  if (!hasComment(nodes)) {
    return next
  }

  const before = new Map(nodes.map((node) => [node.id, node]))
  const after = new Map(next.map((node) => [node.id, node]))

  return next.map((node) => {
    if (nodeTypeOf(node) !== COMMENT_TYPE) return node

    const prev = before.get(node.id)
    const parentId = node.data?.parentId
    const parentPrev = parentId ? before.get(parentId) : null
    const parentNext = parentId ? after.get(parentId) : null

    const parentMoved = moved(parentPrev, parentNext)
    const selfMoved = moved(prev, node)

    if (selfMoved && !parentMoved) {
      const anchor = parentNext ?? parentPrev
      return anchor ? rememberOffset(node, anchor) : node
    }
    if (parentMoved && !selfMoved) {
      return placeNearParent(node, parentNext)
    }
    return node
  })
}

// Убирает комментарии удалённых блоков (для onNodesDelete).
// Заодно чистит ссылки commentId у родителей: иначе после удаления
// комментария кнопка «Добавить комментарий» перестаёт работать — блок
// продолжает ссылаться на несуществующий узел.
export function removeCommentsOf(nodes, deletedIds) {
  const ids = new Set(deletedIds)

  const removedCommentIds = new Set(
    nodes
      .filter(
        (node) =>
          nodeTypeOf(node) === COMMENT_TYPE &&
          (ids.has(node.id) || ids.has(node.data?.parentId)),
      )
      .map((node) => node.id),
  )

  const kept = ids.size
    ? nodes.filter(
        (node) => !ids.has(node.id) && !removedCommentIds.has(node.id),
      )
    : nodes

  // Ссылка считается устаревшей, если такого комментария больше нет.
  const existing = new Set(kept.map((node) => node.id))
  let changed = false

  const cleaned = kept.map((node) => {
    const commentId = node.data?.commentId
    if (commentId && !existing.has(commentId)) {
      changed = true
      const { commentId: _removed, ...rest } = node.data
      return { ...node, data: rest }
    }
    return node
  })

  return changed ? cleaned : kept
}

function hasComment(nodes) {
  return nodes.some((node) => nodeTypeOf(node) === COMMENT_TYPE)
}

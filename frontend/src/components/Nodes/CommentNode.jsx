import BaseNode from './BaseNode.jsx'

/**
 * Комментарий — П-образная скобка с пунктирной выноской.
 *
 * По ГОСТ 2.316 комментарий поясняет элемент схемы и не участвует
 * в потоке управления. На панели инструментов кнопки нет, но форма
 * поддерживается: такие блоки могут встречаться в загруженных схемах.
 */
export default function CommentNode(props) {
  return <BaseNode {...props} shapeType="comment" modifier="comment" />
}

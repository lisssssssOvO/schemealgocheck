import { useInternalNode } from '@xyflow/react'

import BaseNode from './BaseNode.jsx'

const COMMON = {
  stroke: '#334155',
  strokeWidth: 1.5,
  vectorEffect: 'non-scaling-stroke',
}

// Где на середине высоты находится правый край фигуры (доля ширины).
// Прямоугольные блоки доходят почти до края, а скошенные — нет:
// у параллелограмма правый край уходит влево к низу.
const RIGHT_EDGE_RATIO = {
  data: 0.885,
  io: 0.885,
  decision: 0.99,
  decision_multi: 0.99,
  connector: 0.98,
}

// Доля ширины, на которой линия комментария касается правого края блока.
function rightEdgeAtMiddle(nodeType) {
  return RIGHT_EDGE_RATIO[nodeType] ?? 0.9925
}

// комментарий: аннотация с выноской, в потоке управления не участвует
export default function CommentNode(props) {
  const parentId = props.data?.parentId
  // Хук вызываем всегда, даже без родителя: количество хуков не должно
  // зависеть от данных, иначе React сломает порядок.
  const node = useInternalNode(props.id)
  const parent = useInternalNode(parentId ?? '')

  // Зеркалим, когда комментарий ушёл влево от блока: скобка должна
  // смотреть на блок. Считаем из координат, поэтому отражение меняется
  // сразу, как только пользователь перетащит комментарий на левую сторону.
  const mirrored = Boolean(
    node &&
      parent &&
      node.internals.positionAbsolute.x +
        (node.measured?.width ?? node.width ?? 180) <=
        parent.internals.positionAbsolute.x,
  )

  const leader = (() => {
    if (!node || !parent) return null

    const width = node.measured?.width ?? node.width ?? 180
    const parentWidth = parent.measured?.width ?? parent.width ?? 150
    const parentHeight = parent.measured?.height ?? parent.height ?? 60
    const parentType = parent.type ?? parent.data?.nodeType

    // У ромба вершина нарисована на 99% ширины (1..99 из viewBox 100),
    // поэтому линию заводим на 2 px внутрь, иначе остаётся зазор.
    const isDiamond =
      parentType === 'decision' || parentType === 'decision_multi'
    const inset = isDiamond ? 2 : 0

    // Положение вертикальной линии скобки. В SVG она на x=30 из 100.
    // В зеркальном (левом) варианте оказывается на 70% ширины.
    const BRACKET_X = 0.3
    const bracketX = mirrored ? width * (1 - BRACKET_X) : width * BRACKET_X

    // Родитель в координатах комментария.
    const parentX =
      parent.internals.positionAbsolute.x -
      node.internals.positionAbsolute.x
    const parentY =
      parent.internals.positionAbsolute.y -
      node.internals.positionAbsolute.y

    // Линия строго горизонтальная и проходит на уровне середины блока:
    // там у прямоугольника край, у ромба — вершина.
    const lineY = parentY + parentHeight / 2

    // Начало — ровно на вертикальной линии скобки.
    const fromX = bracketX

    // Конец — там, где на середине высоты проходит край блока.
    // У прямоугольника это почти вся ширина, у параллелограмма правая
    // сторона скошена, у ромба — вершина ровно по центру.
    const edgeRatio = rightEdgeAtMiddle(parentType)
    const toX = mirrored
      ? parentX + (isDiamond ? inset : parentWidth * (1 - edgeRatio))
      : parentX + parentWidth * edgeRatio

    return (
      <svg className="comment-leader" aria-hidden="true">
        <polyline
          points={`${fromX},${lineY} ${toX},${lineY}`}
          fill="none"
          {...COMMON}
          strokeDasharray="4 3"
        />
        <circle cx={fromX} cy={lineY} r="2.5" fill="#334155" />
        <circle cx={toX} cy={lineY} r="2.5" fill="#334155" />
      </svg>
    )
  })()

  return (
    <>
      {leader}
      <BaseNode
        {...props}
        shapeType="comment"
        modifier={mirrored ? 'comment gost-node--mirrored' : 'comment'}
        labelPlaceholder="Комментарий"
        noHandles
        shapeMirrored={mirrored}
        resizable={false}
      />
    </>
  )
}

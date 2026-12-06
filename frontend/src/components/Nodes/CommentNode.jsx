import { useInternalNode } from '@xyflow/react'

import BaseNode from './BaseNode.jsx'

const COMMON = {
  stroke: '#334155',
  strokeWidth: 1.5,
  vectorEffect: 'non-scaling-stroke',
}

// Доля ширины, где на середине высоты проходит правый край фигуры:
// у параллелограмма он скошен и не доходит до края.
const RIGHT_EDGE_RATIO = {
  data: 0.885,
  io: 0.885,
  decision: 0.99,
  decision_multi: 0.99,
  connector: 0.98,
}

function rightEdgeAtMiddle(nodeType) {
  return RIGHT_EDGE_RATIO[nodeType] ?? 0.9925
}

// комментарий: в работе алгоритма не участвует
export default function CommentNode(props) {
  const parentId = props.data?.parentId
  const node = useInternalNode(props.id)
  const parent = useInternalNode(parentId ?? '')

  // Комментарий зеркалим, если он стоит левее своего блока.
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

    // вершина ромба на 99% ширины — заводим линию на 2 px внутрь.
    const isDiamond =
      parentType === 'decision' || parentType === 'decision_multi'
    const inset = isDiamond ? 2 : 0

    // вертикальная линия скобки проходит на 30% ширины, в зеркальном варианте — на 70%
    const BRACKET_X = 0.3
    const bracketX = mirrored ? width * (1 - BRACKET_X) : width * BRACKET_X

    // расположение блока относительно комментария
    const parentX =
      parent.internals.positionAbsolute.x -
      node.internals.positionAbsolute.x
    const parentY =
      parent.internals.positionAbsolute.y -
      node.internals.positionAbsolute.y

    // линия на уровне середины блока: там край прямоугольника и вершина ромба
    const lineY = parentY + parentHeight / 2

    const fromX = bracketX

    // конец — край блока на середине высоты (у параллелограмма он скошен)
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

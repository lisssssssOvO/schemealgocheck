import BaseNode from './BaseNode.jsx'

// множественное решение: ромб, но один общий нижний выход
export default function DecisionMultiNode(props) {
  return (
    <BaseNode
      {...props}
      shapeType="decision"
      modifier="decision"
    />
  )
}

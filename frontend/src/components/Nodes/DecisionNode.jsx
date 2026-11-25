import BaseNode from './BaseNode.jsx'

// ромб решения с боковыми выходами
export default function DecisionNode(props) {
  return (
    <BaseNode
      {...props}
      shapeType="decision"
      modifier="decision"
      sideOutputs
    />
  )
}

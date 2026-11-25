import BaseNode from './BaseNode.jsx'

// предопределённый процесс, рамка с линиями
export default function PredefinedNode(props) {
  return <BaseNode {...props} shapeType="predefined" modifier="predefined" />
}

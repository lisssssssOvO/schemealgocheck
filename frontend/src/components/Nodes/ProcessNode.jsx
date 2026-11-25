import BaseNode from './BaseNode.jsx'

// процесс, прямоугольник
export default function ProcessNode(props) {
  return <BaseNode {...props} shapeType="process" modifier="process" />
}

import BaseNode from './BaseNode.jsx'

/** Процесс — обычный прямоугольник. */
export default function ProcessNode(props) {
  return <BaseNode {...props} shapeType="process" modifier="process" />
}

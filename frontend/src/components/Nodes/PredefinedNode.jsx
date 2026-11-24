import BaseNode from './BaseNode.jsx'

/** Предопределённый процесс — прямоугольник с двумя вертикальными линиями. */
export default function PredefinedNode(props) {
  return <BaseNode {...props} shapeType="predefined" modifier="predefined" />
}

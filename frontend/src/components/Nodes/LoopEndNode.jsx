import BaseNode from './BaseNode.jsx'

/** Конец цикла — прямоугольник со срезанными нижними углами. */
export default function LoopEndNode(props) {
  return <BaseNode {...props} shapeType="loop_end" modifier="loop_end" />
}

import BaseNode from './BaseNode.jsx'

/** Начало цикла — прямоугольник со срезанными верхними углами. */
export default function LoopStartNode(props) {
  return <BaseNode {...props} shapeType="loop_start" modifier="loop_start" />
}

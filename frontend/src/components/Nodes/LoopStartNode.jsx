import BaseNode from './BaseNode.jsx'

// начало цикла со срезанными верхними углами
export default function LoopStartNode(props) {
  return (
    <BaseNode
      {...props}
      shapeType="loop_start"
      modifier="loop_start"
      loopFields
    />
  )
}

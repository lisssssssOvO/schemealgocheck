import BaseNode from './BaseNode.jsx'

// конец цикла со срезанными нижними углами
export default function LoopEndNode(props) {
  return (
    <BaseNode
      {...props}
      shapeType="loop_end"
      modifier="loop_end"
      loopFields
    />
  )
}

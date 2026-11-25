import BaseNode from './BaseNode.jsx'

// начало или конец
export default function TerminatorNode(props) {
  const nodeType = props.data?.nodeType
  const modifier = nodeType === 'end' ? 'end' : 'start'

  return (
    <BaseNode
      {...props}
      shapeType="start"
      modifier={modifier}
      labelPlaceholder="Начало или Конец"
    />
  )
}

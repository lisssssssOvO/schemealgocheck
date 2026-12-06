import BaseNode from './BaseNode.jsx'

// соединитель: круг с симметричными точками входа и выхода
export default function ConnectorNode(props) {
  return (
    <BaseNode
      {...props}
      shapeType="connector"
      modifier="connector"
      resizable={false}
    />
  )
}

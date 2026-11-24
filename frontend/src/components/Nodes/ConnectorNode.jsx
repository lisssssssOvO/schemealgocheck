import BaseNode from './BaseNode.jsx'

/** Соединитель — окружность. */
export default function ConnectorNode(props) {
  return <BaseNode {...props} shapeType="connector" modifier="connector" />
}

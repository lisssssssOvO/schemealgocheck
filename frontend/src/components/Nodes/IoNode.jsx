import BaseNode from './BaseNode.jsx'

/** Данные (ввод/вывод) — параллелограмм. */
export default function IoNode(props) {
  return <BaseNode {...props} shapeType="data" modifier="data" />
}

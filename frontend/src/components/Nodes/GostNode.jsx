import BaseNode from './BaseNode.jsx'

/**
 * Резервный узел для типов, которых нет в карте nodeTypes.
 *
 * Раньше все блоки рисовал один компонент и брал фигуру из
 * data.nodeType. Такое поведение сохраняется: схема с незнакомым
 * типом всё равно показывает правильную фигуру, а не стандартный
 * прямоугольник React Flow.
 */
export default function GostNode({ type, ...props }) {
  // data.nodeType — основной источник: тип блока хранится там и
  // переживает сохранение. Поле type — запасной вариант.
  const shapeType = props.data?.nodeType ?? type ?? 'process'
  const modifier = shapeType === 'end' ? 'end' : shapeType

  return <BaseNode {...props} shapeType={shapeType} modifier={modifier} />
}

import BaseNode from './BaseNode.jsx'

/**
 * Начало цикла — прямоугольник со срезанными верхними углами.
 *
 * Дополнительно содержит поля «Имя цикла» и «Условие». Имя
 * обязательно и должно совпадать с парным «Концом цикла»; условие
 * заполняется только в одном блоке пары — здесь или в конце.
 */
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

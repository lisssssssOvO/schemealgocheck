import BaseNode from './BaseNode.jsx'

/**
 * Конец цикла — прямоугольник со срезанными нижними углами.
 *
 * Дополнительно содержит поля «Имя цикла» и «Условие». Имя
 * обязательно и должно совпадать с парным «Началом цикла»; условие
 * заполняется только в одном блоке пары — здесь или в начале.
 */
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

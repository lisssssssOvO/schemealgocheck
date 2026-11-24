import BaseNode from './BaseNode.jsx'

/**
 * Терминатор — начало и конец алгоритма.
 *
 * Форма: скруглённый прямоугольник («стадион»), но не овал.
 * Скругление задаётся в CSS-классе .gost-node--start/--end,
 * потому что SVG-радиус при растягивании превратился бы в эллипс.
 */
export default function TerminatorNode(props) {
  // Имя модификатора берём из данных: терминатор обслуживает два типа,
  // и CSS-классы у них разные (--start и --end).
  const modifier = props.data?.nodeType === 'end' ? 'end' : 'start'

  return (
    <BaseNode
      {...props}
      shapeType="start"
      modifier={modifier}
    />
  )
}

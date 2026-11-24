import BaseNode from './BaseNode.jsx'

/**
 * Терминатор — начало и конец алгоритма.
 *
 * Форма: скруглённый прямоугольник («стадион»), но не овал.
 * Скругление задаётся в CSS-классе .gost-node--start/--end,
 * потому что SVG-радиус при растягивании превратился бы в эллипс.
 *
 * Тип `terminator` — общая фигура без предопределённой роли: текст
 * вписывает пользователь, а валидатор по нему определяет, начало
 * это или конец. Пока текст пуст, блок показывается как «начало»
 * по форме, но роль у него не задана.
 */
export default function TerminatorNode(props) {
  // Имя модификатора берём из данных: терминатор обслуживает три типа,
  // но CSS-классы есть только для --start и --end.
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

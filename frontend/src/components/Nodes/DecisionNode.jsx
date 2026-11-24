import BaseNode from './BaseNode.jsx'

/**
 * Решение — ромб.
 *
 * У ромба четыре вершины, поэтому поток может расходиться не только
 * вниз, но и в стороны: ветви «да» и «нет» удобно разводить влево
 * и вправо (ГОСТ 4.3.1.1). Боковые выходы появляются только у этого
 * блока — остальные символы линейны и имеют один выход снизу.
 */
export default function DecisionNode(props) {
  return (
    <BaseNode
      {...props}
      shapeType="decision"
      modifier="decision"
      sideOutputs
    />
  )
}

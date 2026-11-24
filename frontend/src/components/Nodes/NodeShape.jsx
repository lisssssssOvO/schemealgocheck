/**
 * Фигура ГОСТ отдельным SVG-слоем под текстом узла.
 *
 * Через CSS rotate/skew не годится: вместе с формой повернулся бы
 * и текст внутри блока. Поэтому фигура рисуется фоном, а подпись
 * остаётся ровной сверху.
 *
 * viewBox 0..100 и preserveAspectRatio="none" растягивают фигуру
 * под любой размер блока, а non-scaling-stroke сохраняет толщину
 * обводки постоянной.
 *
 * Компонент используется и на холсте, и в миниатюрах панели
 * инструментов — поэтому вид кнопки всегда совпадает с блоком.
 */

const COMMON = {
  fill: '#ffffff',
  stroke: '#334155',
  strokeWidth: 1.5,
  vectorEffect: 'non-scaling-stroke',
}

/**
 * Возвращает геометрию фигуры (JSX без внешнего svg).
 * null означает, что форма задаётся CSS-классом узла
 * (так сделано для терминатора: ему нужны круговые углы).
 */
export function ShapeGeometry({ nodeType }) {
  switch (nodeType) {
    // --- Специальные символы ---

    case 'start':
    case 'end':
      // Терминатор: скругление задаётся CSS, а не SVG, иначе радиус
      // при растягивании превратился бы в эллипс.
      return null

    case 'connector':
      // Соединитель — окружность.
      return <ellipse cx="50" cy="50" rx="49" ry="49" {...COMMON} />

    case 'comment':
      // Комментарий — П-образная скобка с пунктирной выноской.
      return (
        <>
          <path
            d="M28 8 H64 M28 8 V92 M28 92 H64"
            fill="none"
            stroke="#334155"
            strokeWidth={2.5}
            strokeLinecap="round"
            vectorEffect="non-scaling-stroke"
          />
          <line
            x1="28"
            y1="50"
            x2="2"
            y2="50"
            stroke="#334155"
            strokeWidth={1.5}
            strokeDasharray="5 4"
            vectorEffect="non-scaling-stroke"
          />
        </>
      )

    // --- Символы данных ---

    case 'data':
    case 'io':
      // Данные — параллелограмм.
      return <polygon points="22,2 99,2 78,98 1,98" {...COMMON} />

    // --- Символы процесса ---

    case 'decision':
      // Решение — ромб.
      return <polygon points="50,1 99,50 50,99 1,50" {...COMMON} />

    case 'loop_start':
      // Начало цикла — срезаны верхние углы.
      return <polygon points="20,2 80,2 99,26 99,98 1,98 1,26" {...COMMON} />

    case 'loop_end':
      // Конец цикла — срезаны нижние углы.
      return <polygon points="1,2 99,2 99,74 80,98 20,98 1,74" {...COMMON} />

    case 'predefined':
      // Предопределённый процесс — прямоугольник с двумя линиями.
      return (
        <>
          <rect x="0.75" y="0.75" width="98.5" height="98.5" {...COMMON} />
          <line x1="12" y1="0.75" x2="12" y2="99.25" {...COMMON} />
          <line x1="88" y1="0.75" x2="88" y2="99.25" {...COMMON} />
        </>
      )

    default:
      // Процесс — обычный прямоугольник.
      return <rect x="0.75" y="0.75" width="98.5" height="98.5" {...COMMON} />
  }
}

/** Готовая SVG-подложка с фигурой указанного типа. */
export default function ShapeSvg({
  nodeType,
  className = 'gost-node-shape',
}) {
  // Вызываем функцию, а не рендерим её как компонент: ShapeGeometry
  // возвращает готовые SVG-примитивы (или null), а не React-компонент.
  const geometry = ShapeGeometry({ nodeType })

  // Для терминатора SVG не нужен — форма задаётся CSS.
  if (geometry === null) {
    return null
  }

  return (
    <svg
      className={className}
      viewBox="0 0 100 100"
      preserveAspectRatio="none"
      aria-hidden="true"
    >
      {geometry}
    </svg>
  )
}

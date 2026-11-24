import CustomEdge from './CustomEdge.jsx'

/**
 * Карта типов рёбер для React Flow.
 *
 * Ключ — значение поля type у ребра. В схемах сохраняется
 * type: 'editable', поэтому загруженные линии получают
 * тот же компонент с изгибом и подписью.
 */
export const edgeTypes = {
  editable: CustomEdge,
}

export default edgeTypes

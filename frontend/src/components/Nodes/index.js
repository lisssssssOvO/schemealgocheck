import CommentNode from './CommentNode.jsx'
import ConnectorNode from './ConnectorNode.jsx'
import DecisionNode from './DecisionNode.jsx'
import GostNode from './GostNode.jsx'
import IoNode from './IoNode.jsx'
import LoopEndNode from './LoopEndNode.jsx'
import LoopStartNode from './LoopStartNode.jsx'
import PredefinedNode from './PredefinedNode.jsx'
import ProcessNode from './ProcessNode.jsx'
import TerminatorNode from './TerminatorNode.jsx'

/**
 * Карта типов узлов для React Flow.
 *
 * Ключ — тип блока по ГОСТ, значение — компонент отрисовки.
 * Терминатор обслуживает три типа: start, end и общий terminator
 * (роль такого блока определяется по надписи внутри).
 */
export const nodeTypes = {
  start: TerminatorNode,
  end: TerminatorNode,
  // Общий терминатор: пользователь вписывает «Начало» или «Конец».
  terminator: TerminatorNode,
  process: ProcessNode,
  decision: DecisionNode,
  io: IoNode,
  data: IoNode,
  predefined: PredefinedNode,
  connector: ConnectorNode,
  comment: CommentNode,
  loop_start: LoopStartNode,
  loop_end: LoopEndNode,

  // Резервный вариант: React Flow берёт компонент с ключом "default"
  // для любого типа, которого нет в карте. Раньше все блоки рисовал
  // один компонент, поэтому старые схемы с незнакомым типом
  // продолжают отображаться правильной фигурой.
  default: GostNode,
}

export {
  CommentNode,
  ConnectorNode,
  DecisionNode,
  GostNode,
  IoNode,
  LoopEndNode,
  LoopStartNode,
  PredefinedNode,
  ProcessNode,
  TerminatorNode,
}

export default nodeTypes

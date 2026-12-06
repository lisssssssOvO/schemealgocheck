import CommentNode from './CommentNode.jsx'
import ConnectorNode from './ConnectorNode.jsx'
import DecisionNode from './DecisionNode.jsx'
import DecisionMultiNode from './DecisionMultiNode.jsx'
import IoNode from './IoNode.jsx'
import LoopEndNode from './LoopEndNode.jsx'
import LoopStartNode from './LoopStartNode.jsx'
import PredefinedNode from './PredefinedNode.jsx'
import ProcessNode from './ProcessNode.jsx'
import TerminatorNode from './TerminatorNode.jsx'

export const nodeTypes = {
  start: TerminatorNode,
  end: TerminatorNode,
  terminator: TerminatorNode,
  process: ProcessNode,
  decision: DecisionNode,
  decision_multi: DecisionMultiNode,
  io: IoNode,
  data: IoNode,
  predefined: PredefinedNode,
  loop_start: LoopStartNode,
  loop_end: LoopEndNode,
  connector: ConnectorNode,
  comment: CommentNode,
}

export {
  CommentNode,
  ConnectorNode,
  DecisionMultiNode,
  DecisionNode,
  IoNode,
  LoopEndNode,
  LoopStartNode,
  PredefinedNode,
  ProcessNode,
  TerminatorNode,
}

export default nodeTypes

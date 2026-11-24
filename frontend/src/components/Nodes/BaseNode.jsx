import { useEffect, useRef, useState } from 'react'
import { Handle, NodeResizeControl, Position } from '@xyflow/react'

import ShapeSvg from './NodeShape.jsx'

/**
 * Базовый узел ГОСТ с общей механикой.
 *
 * Все конкретные узлы (ProcessNode, DecisionNode и т.д.) отличаются
 * только фигурой и CSS-модификатором, поэтому общее поведение
 * вынесено сюда:
 *
 * - двойной клик включает правку подписи (Enter — сохранить,
 *   Escape — отменить, клик мимо — сохранить);
 * - при выделении показывается рамка изменения размера;
 * - точки соединения: вход сверху, выход снизу. Блокам с ветвлением
 *   (решение) дополнительно доступны боковые выходы.
 *
 * Границы цикла (loop_start / loop_end) дополнительно принимают
 * два поля: имя цикла и условие. Они хранятся в data.loopName и
 * data.condition и проверяются валидатором.
 */

/** Углы, за которые блок можно растянуть. */
const RESIZE_CORNERS = ['top-left', 'top-right', 'bottom-left', 'bottom-right']

/** Стороны: только визуальная рамка, без ручек по центру. */
const RESIZE_SIDES = ['top', 'right', 'bottom', 'left']

/**
 * Поля-реквизиты блока.
 *
 * Обычный блок правит только подпись (label). Граница цикла
 * дополнительно хранит имя и условие в собственных полях.
 */
export default function BaseNode({
  id,
  data,
  selected,
  shapeType,
  modifier,
  sideOutputs = false,
  labelPlaceholder = '',
  /** Показывать поля «Имя цикла» и «Условие» (границы цикла). */
  loopFields = false,
}) {
  const [editing, setEditing] = useState(false)
  const [value, setValue] = useState(data.label ?? '')
  const inputRef = useRef(null)

  // Когда текст меняется извне (загрузка схемы), подхватываем его.
  useEffect(() => {
    setValue(data.label ?? '')
  }, [data.label])

  useEffect(() => {
    if (editing) {
      inputRef.current?.focus()
      inputRef.current?.select()
    }
  }, [editing])

  function commit() {
    setEditing(false)
    const trimmed = value.trim()
    // У терминатора текст задаёт роль, и пустая подпись допустима:
    // валидатор сообщит invalid_terminator, пока пользователь не
    // впишет «Начало» или «Конец». У остальных блоков пустой текст
    // не сохраняем — блок без подписи непонятен.
    const allowsEmpty = Boolean(labelPlaceholder)

    if (!trimmed) {
      if (allowsEmpty) {
        if (data.label) data.onLabelChange?.(id, '')
        return
      }
      setValue(data.label ?? '')
      return
    }

    if (trimmed !== data.label) {
      data.onLabelChange?.(id, trimmed)
    }
  }

  function handleKeyDown(event) {
    if (event.key === 'Enter') {
      event.preventDefault()
      commit()
    } else if (event.key === 'Escape') {
      event.preventDefault()
      setValue(data.label ?? '')
      setEditing(false)
    }
  }

  // Форматирование текста, выбранное в правой панели.
  // Размер шрифта и выравнивание хранятся в data узла.
  const textStyle = {
    ...(data.fontSize ? { fontSize: `${data.fontSize}px` } : null),
    ...(data.textAlign ? { textAlign: data.textAlign, width: '100%' } : null),
  }

  const resizeHandlers = {
    minWidth: 80,
    minHeight: 40,
    onResizeStart: () => data.onInteractionStart?.(),
    onResizeEnd: () => data.onInteractionEnd?.(),
  }

  /** Сохраняет поле-реквизит (имя цикла или условие). */
  function patchData(patch) {
    data.onDataChange?.(id, patch)
  }

  return (
    <>
      {/* Изменение размера: только углы и тонкая рамка по сторонам.
          Боковые ручки по центру не рисуем намеренно — там стоят
          точки соединения, и две зоны захвата перекрывали бы друг
          друга. Сами углы крупные (16x16), чтобы в них легко попасть. */}
      {selected && (
        <>
          {RESIZE_CORNERS.map((position) => (
            <NodeResizeControl
              key={position}
              position={position}
              className="gost-resize-corner"
              {...resizeHandlers}
            >
              <span className="gost-resize-grip" />
            </NodeResizeControl>
          ))}

          {RESIZE_SIDES.map((position) => (
            <NodeResizeControl
              key={position}
              position={position}
              variant="line"
              className="gost-resize-line"
              {...resizeHandlers}
            />
          ))}
        </>
      )}

      <div
        className={`gost-node gost-node--${modifier}${selected ? ' is-selected' : ''}${loopFields ? ' gost-node--with-fields' : ''}`}
        onDoubleClick={() => setEditing(true)}
        title="Двойной клик — изменить текст"
      >
        <ShapeSvg nodeType={shapeType} />

        {/* Вход всегда сверху: схема строится сверху вниз. */}
        <Handle type="target" position={Position.Top} id="in" />

        {/* Боковые выходы нужны блокам с ветвлением: у ромба
            «решение» две ветви расходятся влево и вправо. */}
        {sideOutputs && (
          <>
            <Handle
              type="source"
              position={Position.Left}
              id="out-left"
              className="gost-handle gost-handle--side"
            />
            <Handle
              type="source"
              position={Position.Right}
              id="out-right"
              className="gost-handle gost-handle--side"
            />
          </>
        )}

        {editing ? (
          <input
            ref={inputRef}
            className="gost-node-input nodrag"
            style={textStyle}
            value={value}
            placeholder={labelPlaceholder || undefined}
            onChange={(event) => setValue(event.target.value)}
            onBlur={commit}
            onKeyDown={handleKeyDown}
          />
        ) : data.label ? (
          <span className="gost-node-text" style={textStyle}>
            {data.label}
          </span>
        ) : (
          /* Пустой терминатор: подсказываем, что вписать, иначе блок
             выглядит сломанным. */
          <span className="gost-node-text gost-node-text--placeholder" style={textStyle}>
            {labelPlaceholder}
          </span>
        )}

        {/* Реквизиты границы цикла: имя и условие. */}
        {loopFields && (
          <div className="gost-node-fields nodrag" onDoubleClick={(e) => e.stopPropagation()}>
            <label className="gost-node-field">
              <span className="gost-node-field-label">Имя цикла</span>
              <input
                className="gost-node-field-input"
                value={data.loopName ?? ''}
                placeholder="например, loop1"
                onChange={(event) => patchData({ loopName: event.target.value })}
                aria-label="Имя цикла"
              />
            </label>

            <label className="gost-node-field">
              <span className="gost-node-field-label">Условие</span>
              <input
                className="gost-node-field-input"
                value={data.condition ?? ''}
                placeholder="например, i < 10"
                onChange={(event) => patchData({ condition: event.target.value })}
                aria-label="Условие цикла"
              />
            </label>
          </div>
        )}

        {/* Выход снизу — основной для всех блоков. */}
        <Handle
          type="source"
          position={Position.Bottom}
          id="out"
          className="gost-handle"
        />
      </div>
    </>
  )
}

const ALIGN_OPTIONS = [
  { value: 'left', label: '⯇', title: 'По левому краю' },
  { value: 'center', label: '≡', title: 'По центру' },
  { value: 'right', label: '⯈', title: 'По правому краю' },
  { value: 'justify', label: '☰', title: 'По ширине' },
]

// панель стилей текста и ошибок проверки
export default function ValidationPanel({
  errors,
  valid,
  onNodeClick,
  selectedNode = null,
  onTextStyleChange,
  selectedComment = null,
  onAddComment,
  onCommentChange,
}) {
  const hasResult = valid !== undefined && valid !== null
  const selectedType = selectedNode?.data?.nodeType ?? selectedNode?.type
  // комментарий можно добавить к любому блоку, кроме соединителя.
  const canComment =
    Boolean(selectedNode) &&
    selectedType !== 'connector' &&
    selectedType !== 'comment'

  return (
    <aside className="editor-results">
      {selectedNode && (
        <div className="edge-kind-box">
          <h2 className="toolbar-title">Текст блока</h2>

          <div className="text-tools">
            <span className="text-tools-label">Размер</span>
            <div className="text-tools-row">
              <button
                className="mini-button"
                type="button"
                onClick={() =>
                  onTextStyleChange({
                    fontSize: Math.max(
                      8,
                      (selectedNode.data?.fontSize ?? 13) - 1,
                    ),
                  })
                }
                title="Уменьшить шрифт"
                aria-label="Уменьшить шрифт"
              >
                A−
              </button>
              <span className="text-size-value">
                {selectedNode.data?.fontSize ?? 13}
              </span>
              <button
                className="mini-button"
                type="button"
                onClick={() =>
                  onTextStyleChange({
                    fontSize: Math.min(
                      32,
                      (selectedNode.data?.fontSize ?? 13) + 1,
                    ),
                  })
                }
                title="Увеличить шрифт"
                aria-label="Увеличить шрифт"
              >
                A+
              </button>
            </div>
          </div>

          <div className="text-tools">
            <span className="text-tools-label">Выравнивание</span>
            <div className="text-tools-row">
              {ALIGN_OPTIONS.map((option) => (
                <button
                  key={option.value}
                  className={`mini-button${
                    (selectedNode.data?.textAlign ?? 'center') === option.value
                      ? ' is-active'
                      : ''
                  }`}
                  type="button"
                  onClick={() => onTextStyleChange({ textAlign: option.value })}
                  title={option.title}
                  aria-label={option.title}
                >
                  {option.label}
                </button>
              ))}
            </div>
          </div>

          {canComment && (
            <div className="text-tools comment-tools">
              <span className="text-tools-label">Комментарий</span>

              {selectedComment ? (
                <textarea
                  className="comment-input"
                  value={selectedComment.data?.label ?? ''}
                  placeholder="Текст комментария к блоку"
                  onChange={(event) => onCommentChange?.(event.target.value)}
                  aria-label="Текст комментария"
                />
              ) : (
                <button
                  className="button button-secondary comment-add"
                  type="button"
                  onClick={onAddComment}
                >
                  Добавить комментарий
                </button>
              )}
            </div>
          )}
        </div>
      )}

      <h2
        className={`toolbar-title${selectedNode ? ' toolbar-title--section' : ''}`}
      >
        Проверка схемы
      </h2>

      {!hasResult && (
        <p className="muted results-hint">
          Нажмите «Проверить схему», чтобы найти ошибки построения
          по ГОСТ 19.701-90.
        </p>
      )}

      {valid === true && (
        <div className="alert alert-success">
          Ошибок не найдено — схема корректна.
        </div>
      )}

      {valid === false && (
        <>
          <p className="muted results-count">
            Найдено ошибок: {errors?.length ?? 0}
          </p>
          <ul className="error-list">
            {(errors ?? []).map((error, index) => {
              const canLocate = Boolean(error.element_id)

              return (
                <li
                  className="error-item"
                  key={`${error.code}-${error.element_id ?? 'none'}-${index}`}
                >
                  <span className="error-text">{error.message}</span>

                  {canLocate && (
                    <button
                      className="error-locate"
                      type="button"
                      onClick={() => onNodeClick?.(error.element_id)}
                      title="Показать проблемный элемент на схеме"
                    >
                      Показать на схеме
                    </button>
                  )}
                </li>
              )
            })}
          </ul>
        </>
      )}
    </aside>
  )
}

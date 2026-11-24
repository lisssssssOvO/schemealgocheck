import { useRef } from 'react'

import ShapeSvg from './Nodes/NodeShape.jsx'

/**
 * Миниатюра фигуры для панели инструментов.
 *
 * Кнопка выглядит как сам символ ГОСТ, а название написано внутри
 * миниатюры. Форма рисуется тем же ShapeSvg, что и на холсте,
 * поэтому панель всегда соответствует реальному виду блока.
 */
function ToolThumb({ type, label, onAdd }) {
  const isTerminator = type === 'terminator'

  return (
    <button
      className={`tool-thumb tool-thumb--${type}`}
      type="button"
      onClick={() => onAdd(type)}
      title={label}
    >
      {isTerminator ? (
        <span className="tool-thumb-terminator" aria-hidden="true" />
      ) : (
        <ShapeSvg nodeType={type} className="tool-thumb-shape" />
      )}
      <span className="tool-thumb-label">{label}</span>
    </button>
  )
}

// --- Инструменты панели ----------------------------------------------
// Состав строго по docs/gost_19_701_90.md: символы данных (раздел 3),
// символы процесса (раздел 4) и специальные символы (раздел 6).
const TOOL_GROUPS = [
  {
    title: 'Символы данных',
    tools: [{ type: 'data', label: 'Данные' }],
  },
  {
    title: 'Символы процесса',
    tools: [
      { type: 'process', label: 'Процесс' },
      { type: 'predefined', label: 'Предопределённый процесс' },
      { type: 'decision', label: 'Решение' },
      { type: 'loop_start', label: 'Начало цикла' },
      { type: 'loop_end', label: 'Конец цикла' },
    ],
  },
  {
    title: 'Специальные символы',
    // «Начало» и «Конец» — одна фигура с разным текстом, поэтому
    // на панели одна кнопка: роль блок получит, когда пользователь
    // впишет «Начало» или «Конец» в подпись.
    tools: [{ type: 'terminator', label: 'Терминатор' }],
  },
]

/**
 * Оформление редактора: шапка со всеми действиями и колонка блоков.
 *
 * Холст и правая панель передаются дочерними элементами. Так
 * сохраняется прежняя структура страницы:
 *
 *   .editor-page
 *     header.editor-header
 *     .editor-body
 *       aside.editor-toolbar
 *       {children} — холст и панель проверки
 *
 * Компонент чисто презентационный: действия приходят колбэками,
 * поэтому о состоянии схемы он ничего не знает.
 */
export default function Toolbar({
  // Действия панели блоков.
  onAddNode,
  // Действия шапки.
  onSave,
  onLoad,
  onExportPng,
  onExportSvg,
  onValidate,
  onDownloadJson,
  onUploadJson,
  // Навигация и история.
  onBack,
  onUndo,
  onRedo,
  canUndo,
  canRedo,
  // Состояние для отрисовки.
  name,
  onNameChange,
  message,
  saving,
  checking,
  exporting,
  children,
}) {
  // Скрытый input для выбора JSON-файла.
  const fileInputRef = useRef(null)

  /** Открывает диалог выбора файла. */
  function handleLoadClick() {
    onLoad?.()
    // Сбрасываем значение, чтобы повторный выбор того же файла
    // тоже вызывал onChange.
    if (fileInputRef.current) {
      fileInputRef.current.value = ''
      fileInputRef.current.click()
    }
  }

  function handleFileChange(event) {
    const file = event.target.files?.[0]
    if (file) onUploadJson?.(file)
  }

  return (
    <>
      <header className="editor-header">
        <button
          className="button button-secondary"
          type="button"
          onClick={onBack}
        >
          ← Назад
        </button>

        {/* История: отмена и повтор. Кнопки дублируют Ctrl+Z / Ctrl+Y. */}
        <div className="header-group">
          <button
            className="button button-secondary button-icon"
            type="button"
            onClick={onUndo}
            disabled={!canUndo}
            title="Отменить (Ctrl+Z)"
            aria-label="Отменить"
          >
            ↶
          </button>
          <button
            className="button button-secondary button-icon"
            type="button"
            onClick={onRedo}
            disabled={!canRedo}
            title="Повторить (Ctrl+Y)"
            aria-label="Повторить"
          >
            ↷
          </button>
        </div>

        <input
          className="input editor-name"
          type="text"
          value={name}
          onChange={(event) => onNameChange(event.target.value)}
          placeholder="Название схемы"
          maxLength={255}
          aria-label="Название схемы"
        />

        {message && (
          <span
            className={`editor-message editor-message--${message.type}`}
            role="status"
          >
            {message.text}
          </span>
        )}

        <button
          className="button button-secondary button-auto"
          type="button"
          onClick={onValidate}
          disabled={checking}
        >
          {checking ? 'Проверка…' : 'Проверить схему'}
        </button>

        <button
          className="button button-primary button-auto"
          type="button"
          onClick={onSave}
          disabled={saving}
        >
          {saving ? 'Сохранение…' : 'Сохранить'}
        </button>

        {/* Работа с файлами и экспорт — в шапке, чтобы левая панель
            осталась только списком фигур. */}
        <div className="header-divider" aria-hidden="true" />

        <div className="header-group">
          <button
            className="button button-secondary button-auto"
            type="button"
            onClick={onDownloadJson}
            title="Скачать схему в файл JSON"
          >
            Скачать JSON
          </button>
          <button
            className="button button-secondary button-auto"
            type="button"
            onClick={handleLoadClick}
            title="Загрузить схему из файла JSON"
          >
            Загрузить JSON
          </button>
          <input
            ref={fileInputRef}
            className="visually-hidden"
            type="file"
            accept="application/json,.json"
            onChange={handleFileChange}
            aria-label="Выбрать JSON-файл схемы"
          />
        </div>

        <div className="header-group">
          <button
            className="button button-secondary button-auto"
            type="button"
            onClick={onExportSvg}
            disabled={exporting !== null}
            title="Скачать схему как SVG"
          >
            {exporting === 'svg' ? 'Скачивание…' : 'SVG'}
          </button>
          <button
            className="button button-secondary button-auto"
            type="button"
            onClick={onExportPng}
            disabled={exporting !== null}
            title="Скачать схему как PNG"
          >
            {exporting === 'png' ? 'Скачивание…' : 'PNG'}
          </button>
        </div>
      </header>

      <div className="editor-body">
        <aside className="editor-toolbar">
          <h2 className="toolbar-title">Блоки</h2>
          {TOOL_GROUPS.map((group, index) => (
            <div
              className={`tool-group${index > 0 ? ' tool-group--spaced' : ''}`}
              key={group.title}
            >
              <h3 className="tool-group-title">{group.title}</h3>
              {group.tools.map((tool) => (
                <ToolThumb
                  key={tool.type}
                  type={tool.type}
                  label={tool.label}
                  onAdd={onAddNode}
                />
              ))}
            </div>
          ))}

          <p className="toolbar-hint muted">
            Двойной клик по блоку или по линии связи — изменить текст.
            Линию можно перетащить за конец, чтобы соединить с другим блоком.
          </p>
        </aside>

        {children}
      </div>
    </>
  )
}

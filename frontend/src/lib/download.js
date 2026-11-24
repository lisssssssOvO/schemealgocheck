/** Скачивание файлов на устройство пользователя. */

/** Сохраняет Blob под указанным именем. */
export function saveBlob(blob, filename) {
  const url = URL.createObjectURL(blob)

  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  link.remove()

  // Даём браузеру время начать скачивание, затем освобождаем память.
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

/** Скачивает содержимое data URL (используется для SVG/PNG). */
export async function downloadDataUrl(dataUrl, filename) {
  // Превращаем data URL в Blob: так браузер сохранит файл с верным
  // типом, а не попытается открыть его как страницу.
  const response = await fetch(dataUrl)
  const blob = await response.blob()
  saveBlob(blob, filename)
}

/** Скачивает текстовый файл (используется для JSON). */
export function downloadText(content, filename, mimeType) {
  saveBlob(new Blob([content], { type: `${mimeType};charset=utf-8` }), filename)
}

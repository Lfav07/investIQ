type Event = { type: 'start' | 'done'; chat_id: string } | { type: 'delta' | 'error'; message: string }
export async function streamChat(message: string, chatId: string | undefined, onEvent: (event: Event) => void) {
  const response = await fetch('/chat', { method: 'POST', headers: { 'Content-Type': 'application/json', Accept: 'application/x-ndjson' }, body: JSON.stringify({ message, ...(chatId ? { chat_id: chatId } : {}) }) })
  if (!response.ok || !response.body) throw new Error('Não foi possível conectar ao assistente. Tente novamente.')
  const reader = response.body.getReader(), decoder = new TextDecoder()
  let buffer = '', doneEvent = false
  const consume = (line: string) => {
    if (!line.trim()) return
    let event: Event
    try { event = JSON.parse(line) as Event } catch { throw new Error('Recebemos uma resposta inválida. Tente novamente.') }
    if (event.type === 'error') throw new Error(event.message || 'Ocorreu um erro na conversa.')
    if (event.type === 'done') doneEvent = true
    onEvent(event)
  }
  try {
    while (true) {
      const { value, done } = await reader.read()
      buffer += decoder.decode(value, { stream: !done })
      const lines = buffer.split('\n'); buffer = lines.pop() || ''
      lines.forEach(consume)
      if (done) break
    }
    if (buffer.trim()) consume(buffer)
    if (!doneEvent) throw new Error('A resposta foi interrompida. Tente novamente.')
  } finally { reader.releaseLock() }
}

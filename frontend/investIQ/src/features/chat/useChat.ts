import { useMutation } from '@tanstack/react-query'
import { streamChat } from './api'
import { useSession } from './session'
export function useChat() {
  return useMutation({ mutationFn: async (message: string) => {
    const session = useSession.getState(), id = crypto.randomUUID()
    session.add({ id: crypto.randomUUID(), role: 'user', content: message })
    session.add({ id, role: 'assistant', content: '' })
    try {
      await streamChat(message, session.chatId, event => {
        if (useSession.getState().generation !== session.generation) return
        if (event.type === 'start' || event.type === 'done') useSession.getState().setChatId(event.chat_id)
        if (event.type === 'delta') useSession.getState().append(id, event.message)
      })
    } catch (error) {
      if (useSession.getState().generation === session.generation) useSession.getState().removeEmpty(id)
      throw error
    }
  } })
}

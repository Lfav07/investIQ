import { create } from 'zustand'
import { persist } from 'zustand/middleware'

export type Message = { id: string; role: 'user' | 'assistant'; content: string }
type Conversation = { key: string; chatId?: string; title: string; messages: Message[] }
type Session = {
  conversations: Conversation[]; activeKey?: string; pending: string[]
  reset: () => void; select: (key: string) => void
  begin: (message: string, assistantId: string) => { key: string; chatId?: string }
  setChatId: (key: string, id: string) => void
  append: (key: string, id: string, text: string) => void
  finish: (key: string, id: string) => void
}
const titleFrom = (message: string) => {
  const text = message.trim().replace(/\s+/g, ' ')
  return text.length > 48 ? `${text.slice(0, 45).trimEnd()}…` : text
}
export const useSession = create<Session>()(persist((set, get) => ({
  conversations: [], activeKey: undefined, pending: [],
  reset: () => set({ activeKey: undefined }),
  select: activeKey => set({ activeKey }),
  begin: (message, assistantId) => {
    const state = get()
    const current = state.conversations.find(c => c.key === state.activeKey)
    const key = current?.key ?? crypto.randomUUID()
    const additions: Message[] = [
      { id: crypto.randomUUID(), role: 'user', content: message },
      { id: assistantId, role: 'assistant', content: '' },
    ]
    set({ activeKey: key, pending: [...state.pending, key], conversations: current
      ? state.conversations.map(c => c.key === key ? { ...c, messages: [...c.messages, ...additions] } : c)
      : [{ key, title: titleFrom(message), messages: additions }, ...state.conversations] })
    return { key, chatId: current?.chatId }
  },
  setChatId: (key, chatId) => set(state => ({ conversations: state.conversations.map(c => c.key === key ? { ...c, chatId } : c) })),
  append: (key, id, text) => set(state => ({ conversations: state.conversations.map(c => c.key === key ? { ...c, messages: c.messages.map(m => m.id === id ? { ...m, content: m.content + text } : m) } : c) })),
  finish: (key, id) => set(state => ({ pending: state.pending.filter(k => k !== key), conversations: state.conversations.map(c => c.key === key ? { ...c, messages: c.messages.filter(m => m.id !== id || m.content.length > 0) } : c) })),
}), {
  name: 'investiq-conversations',
  partialize: state => ({ conversations: state.conversations.filter(c => c.chatId).map(c => ({ ...c, messages: c.messages.filter(m => m.content.length > 0) })), activeKey: state.activeKey }),
}))

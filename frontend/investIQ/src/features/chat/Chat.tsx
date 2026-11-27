import { useEffect, useRef, useState, type FormEvent } from 'react'
import { ArrowRight, Plus, Sparkles } from 'lucide-react'
import { useChat } from './useChat'
import { useSession } from './session'
import { MessageContent } from './MessageContent'
const emptyMessages: import('./session').Message[] = []
export function Chat({ initial, onNew }: { initial: string; onNew: () => void }) {
  const [input, setInput] = useState('')
  const conversation = useSession(s => s.conversations.find(c => c.key === s.activeKey))
  const pending = useSession(s => !!s.activeKey && s.pending.includes(s.activeKey))
  const messages = conversation?.messages ?? emptyMessages, mutation = useChat()
  const { mutate } = mutation
  const started = useRef(false), end = useRef<HTMLDivElement>(null)
  useEffect(() => { if (initial && !started.current) { started.current = true; mutate(initial) } }, [initial, mutate])
  useEffect(() => { end.current?.scrollIntoView({ behavior: 'smooth' }) }, [messages])
  function send(e: FormEvent) { e.preventDefault(); const text = input.trim(); if (!text || pending) return; setInput(''); mutation.mutate(text) }
  return <div className="chat-page"><div className="chat-heading"><div><div className="section-index">SEU ESPAÇO PARA APRENDER</div><h1>Vamos conversar.</h1><p>Pergunte, explore e construa seu conhecimento.</p></div><button className="chat-new" onClick={onNew} disabled={pending}><Plus size={16}/> Nova conversa</button></div>
    <div className="conversation" aria-live="polite" aria-label="Mensagens da conversa">{messages.length === 0 && <div className="empty-chat"><span className="empty-icon"><Sparkles size={25}/></span><h2>Qual é a sua dúvida de hoje?</h2><p>Pode perguntar sem receio. Estamos aqui para tornar o mundo dos investimentos mais compreensível.</p></div>}{messages.map(m => <div className={`message ${m.role}`} key={m.id}><div className="avatar">{m.role === 'assistant' ? 'iq' : 'VOCÊ'}</div><div className="message-body"><span className="message-label">{m.role === 'assistant' ? 'INVESTIQ' : 'VOCÊ'}</span><MessageContent role={m.role} content={m.content || (pending && m.role === 'assistant' ? 'Pensando...' : '')}/></div></div>)}{mutation.isError && <div className="error" role="alert">{mutation.error instanceof Error ? mutation.error.message : 'Ocorreu um erro. Tente novamente.'}</div>}<div ref={end}/></div>
    <form className="composer" onSubmit={send}><label className="sr-only" htmlFor="question">Sua pergunta</label><textarea id="question" placeholder="Escreva sua pergunta aqui..." value={input} onChange={e => setInput(e.target.value)} onKeyDown={e => { if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); e.currentTarget.form?.requestSubmit() } }} rows={1} disabled={pending}/><button aria-label="Enviar pergunta" disabled={!input.trim() || pending}><ArrowRight size={20}/></button></form><div className="disclaimer">O InvestIQ tem fins educativos e não oferece recomendações personalizadas.</div></div>
}

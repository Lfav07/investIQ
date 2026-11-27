import { useState } from 'react'
import { ArrowDownLeft, ArrowRight, BookOpen, CircleHelp, Menu, Moon, Plus, Sparkles, X } from 'lucide-react'
import { Chat } from './features/chat/Chat'
import { useSession } from './features/chat/session'

const suggestions = ['Como funciona o Tesouro Selic?', 'Qual a diferença entre CDB e CDI?', 'O que é diversificação?']
export default function App() {
  const [open, setOpen] = useState(false)
  const [dark, setDark] = useState(() => {
    try { return localStorage.getItem('investiq-theme') === 'dark' } catch { return false }
  })
  const toggleTheme = () => setDark(current => {
    try { localStorage.setItem('investiq-theme', current ? 'light' : 'dark') } catch { /* Theme still works for this session. */ }
    return !current
  })
  const [initial, setInitial] = useState('')
  const [inChat, setInChat] = useState(false)
  const [version, setVersion] = useState(0)
  const [conversationsOpen, setConversationsOpen] = useState(false)
  const conversations = useSession(s => s.conversations)
  const activeKey = useSession(s => s.activeKey)
  const select = useSession(s => s.select)
  const reset = useSession(s => s.reset)
  const start = (question = '') => { reset(); setInitial(question); setVersion(v => v + 1); setInChat(true); setConversationsOpen(true); setOpen(false) }
  const home = () => { setInitial(''); setInChat(false); setOpen(false) }
  const openConversation = (key: string) => { select(key); setInitial(''); setVersion(v => v + 1); setInChat(true); setOpen(false) }
  return <div className={`app-shell ${dark ? 'theme-dark' : ''}`}>
    <aside className={`sidebar ${open ? 'sidebar-open' : ''}`} aria-label="Navegação principal">
      <button className="brand" onClick={home} aria-label="InvestIQ, início"><span className="brand-mark">i<span>q</span></span><span>invest<span>IQ</span><small>SEU PONTO DE PARTIDA</small></span></button>
      <button className="new-chat" onClick={() => start()}><Plus size={18}/><span>Nova conversa</span><span className="new-arrow">↗</span></button>
      <div className="sidebar-label">EXPLORAR</div>
      <button className={`nav-item ${!inChat ? 'active' : ''}`} onClick={home}><span className="nav-icon">◈</span> Início</button>
      <button className={`nav-item ${inChat ? 'active' : ''}`} aria-expanded={conversationsOpen} aria-controls="conversation-list" onClick={() => { setConversationsOpen(!conversationsOpen); setInChat(true) }}><span className="nav-icon">◌</span> Conversa <span className="conversation-chevron">{conversationsOpen ? '−' : '+'}</span></button>
      {conversationsOpen && <div id="conversation-list" className="conversation-list" aria-label="Suas conversas">{conversations.filter(c => c.chatId).length === 0 ? <p className="conversation-list-empty">Suas conversas aparecerão aqui.</p> : conversations.filter(c => c.chatId).map(c => <button key={c.key} className={`conversation-link ${inChat && activeKey === c.key ? 'selected' : ''}`} aria-current={inChat && activeKey === c.key ? 'page' : undefined} title={c.title} onClick={() => openConversation(c.key)}><span className="conversation-dot"/>{c.title}</button>)}</div>}
      <div className="sidebar-bottom"><button className="theme-toggle" type="button" role="switch" aria-checked={dark} onClick={toggleTheme}><Moon size={17}/><span>Modo escuro</span><span className="theme-switch" aria-hidden="true"><span/></span></button><div className="sidebar-note"><BookOpen size={17}/><p>Conhecimento é o primeiro passo para investir melhor.</p></div><div className="sidebar-meta">FEITO PARA APRENDER <span>✳</span></div></div>
    </aside>
    {open && <button className="overlay" aria-label="Fechar menu" onClick={() => setOpen(false)}/>}
    <main className="main"><header className="topbar"><button className="mobile-menu" onClick={() => setOpen(!open)} aria-label={open ? 'Fechar menu' : 'Abrir menu'}>{open ? <X/> : <Menu/>}</button><div className="breadcrumb">INVESTIQ <span>/</span> {inChat ? 'CONVERSA' : 'INÍCIO'}</div><div className="top-right"><span className="status-dot"/> SEU ESPAÇO DE APRENDIZADO</div></header>
      {inChat ? <Chat key={version} initial={initial} onNew={() => start()}/> : <div className="home-page"><div className="hero"><div className="hero-copy"><div className="eyebrow"><span/> FINANÇAS, COM MAIS CLAREZA</div><h1>Investir começa<br/>com <em>entender.</em></h1><p>Suas dúvidas sobre investimentos merecem respostas claras. Explore conceitos, descubra possibilidades e aprenda no seu ritmo.</p><button className="primary-button" onClick={() => start()}>Começar uma conversa <ArrowRight size={19}/></button></div><div className="hero-art" aria-hidden="true"><div className="art-orbit orbit-one"/><div className="art-orbit orbit-two"/><div className="art-center"><span>CONHECIMENTO</span><strong>↑</strong><small>UM PASSO DE CADA VEZ</small></div><div className="art-tag tag-one">01 / CURIOSIDADE</div><div className="art-tag tag-two">02 / CLAREZA</div><div className="art-spark">✳</div></div></div>
      <div className="section-heading"><div><span className="section-index">01 / POR ONDE COMEÇAR</span><h2>Uma boa pergunta abre caminhos.</h2></div><p>Escolha um assunto ou traga sua própria dúvida.</p></div><div className="suggestions">{suggestions.map((s,i) => <button className="suggestion" key={s} onClick={() => start(s)}><span className="suggestion-number">0{i+1} <ArrowDownLeft size={15}/></span><span>{s}</span><ArrowRight className="suggestion-arrow" size={19}/></button>)}</div><div className="home-footer"><div><Sparkles size={16}/><span>APRENDER É UM BOM INVESTIMENTO.</span></div><span>CONTEÚDO EDUCATIVO <CircleHelp size={14}/></span></div></div>}
    </main>
  </div>
}

import Markdown from 'react-markdown'
import remarkBreaks from 'remark-breaks'
import remarkGfm from 'remark-gfm'

export function MessageContent({ role, content }: { role: 'user' | 'assistant'; content: string }) {
  if (role === 'user') return <p>{content}</p>

  return <div className="markdown-content">
    <Markdown remarkPlugins={[remarkGfm, remarkBreaks]} skipHtml components={{
      table: ({ node: _node, ...props }) => <div className="markdown-table"><table {...props}/></div>,
    }}>{content}</Markdown>
  </div>
}

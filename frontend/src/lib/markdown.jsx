// Just enough formatting for chat replies: paragraphs, "- " bullet lists and **bold**. Everything is
// rendered as React text, so nothing in a reply can inject HTML.

function inline(text, key) {
  const parts = text.split(/(\*\*[^*]+\*\*)/g)
  return parts.map((part, i) =>
    part.startsWith('**') && part.endsWith('**') && part.length > 4
      ? <strong key={`${key}-${i}`}>{part.slice(2, -2)}</strong>
      : part,
  )
}

export function Markdown({ text }) {
  const blocks = []
  let list = null
  let para = []
  const flushPara = () => {
    if (para.length) blocks.push(<p key={blocks.length}>{inline(para.join(' '), blocks.length)}</p>)
    para = []
  }
  const flushList = () => {
    if (list) blocks.push(<ul key={blocks.length}>{list.map((item, i) => <li key={i}>{inline(item, `${blocks.length}-${i}`)}</li>)}</ul>)
    list = null
  }
  for (const raw of text.split('\n')) {
    const line = raw.trim()
    if (/^[-*] /.test(line)) {
      flushPara()
      list = list || []
      list.push(line.slice(2))
    } else if (!line) {
      flushPara()
      flushList()
    } else {
      flushList()
      para.push(line)
    }
  }
  flushPara()
  flushList()
  return <>{blocks}</>
}

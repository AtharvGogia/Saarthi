function renderLinks(text, unfinished) {
  return text.split(/(https?:\/\/[^\s<>"*]+)/gi).map((part, index, parts) => {
    if (index % 2 === 0 || (unfinished && index === parts.length - 2 && parts.at(-1) === '')) return part

    let href = part
    let previous
    do {
      previous = href
      href = href.replace(/[.,!?;:।॥'"’”]+$/u, '')
      for (const [open, close] of [['(', ')'], ['[', ']']]) {
        if (href.endsWith(close) && href.split(close).length > href.split(open).length) {
          href = href.slice(0, -1)
        }
      }
    } while (href !== previous)
    try {
      new URL(href)
    } catch {
      return part
    }
    return (
      <span key={index}>
        <a className="rounded-sm font-medium text-[#185FA5] underline" href={href} target="_blank" rel="noopener noreferrer">
          {href}
        </a>
        {part.slice(href.length)}
      </span>
    )
  })
}

function renderInline(text, unfinished) {
  const visible = unfinished ? text.replace(/(?<!\*)\*$/u, '').replace(/\bhttps?(?::\/{0,2})?$/i, '') : text
  const parts = visible.split('**')
  return parts.map((part, index) => {
    const last = index === parts.length - 1
    const content = renderLinks(part, last && unfinished)
    if (index % 2 === 1 && !last) return <strong key={index}>{content}</strong>
    return content
  })
}

export default function AnswerText({ text, streaming }) {
  const blocks = []
  const lines = text.split(/\r\n?|\n/)
  let current

  for (const [index, line] of lines.entries()) {
    const unfinished = streaming && index === lines.length - 1
    if (!line.trim()) {
      current = null
      continue
    }
    // Wait for the rest of a list marker before showing the final line.
    if (unfinished && /^\s*(?:[-*+]|\d+[.)]?)\s*$/.test(line)) continue

    const bullet = line.match(/^\s*[-*+]\s+(.+)/)
    const numbered = line.match(/^\s*(\d{1,9})[.)]\s+(.+)/)
    const kind = bullet ? 'ul' : numbered ? 'ol' : 'p'
    const value = bullet?.[1] ?? numbered?.[2] ?? line

    if (current?.kind !== kind) {
      current = { kind, start: numbered ? Number(numbered[1]) : undefined, lines: [] }
      blocks.push(current)
    }
    current.lines.push({ value, unfinished })
  }

  return (
    <div className="space-y-2 break-words text-sm leading-relaxed text-foreground [overflow-wrap:anywhere]">
      {blocks.map(({ kind: Tag, start, lines: blockLines }, index) => {
        if (Tag === 'p') {
          return (
            <p key={index} className="whitespace-pre-line">
              {renderInline(blockLines.map(({ value }) => value).join('\n'), blockLines.at(-1).unfinished)}
            </p>
          )
        }
        return (
          <Tag key={index} start={start} className={Tag === 'ol' ? 'list-decimal space-y-1 ps-6' : 'list-disc space-y-1 ps-6'}>
            {blockLines.map(({ value, unfinished }, lineIndex) => (
              <li key={lineIndex}>{renderInline(value, unfinished)}</li>
            ))}
          </Tag>
        )
      })}
    </div>
  )
}

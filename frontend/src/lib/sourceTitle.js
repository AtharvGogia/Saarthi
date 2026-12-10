const ACRONYMS = new Set([
  'BPL', 'CSC', 'DBT', 'ESIC', 'FAQ', 'GOI', 'KCC', 'MGNREGA', 'MIS',
  'MSME', 'NREGA', 'NSP', 'PM', 'PMAY', 'PMAYG', 'PMFBY', 'PMJJBY', 'PMKVY',
  'PMMVY', 'PMSBY', 'PMUY', 'RBI', 'SOP', 'UT',
])

export function sourceTitle(filename) {
  return (filename || '')
    .split(/[/\\]/)
    .at(-1)
    .replace(/\.[a-z][a-z0-9]*$/i, '')
    .replace(/[-_]+/g, ' ')
    .replace(/\p{L}[\p{L}\p{M}]*/gu, (word) => {
      const upper = word.toUpperCase()
      if (upper === 'FAQS') return 'FAQs'
      if (ACRONYMS.has(upper)) return upper
      return word[0].toUpperCase() + word.slice(1).toLowerCase()
    })
}

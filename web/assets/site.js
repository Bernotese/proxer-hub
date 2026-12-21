// Theme, search, category filter and copy buttons. Every page also works without this script.
const root = document.documentElement
let stored = null
try { stored = localStorage.getItem('theme') } catch { /* storage is blocked: follow the system */ }
if (stored === 'light' || stored === 'dark') root.dataset.theme = stored
root.classList.add('js')

document.addEventListener('DOMContentLoaded', () => {
  const dark = matchMedia('(prefers-color-scheme: dark)')
  document.querySelector('#theme').addEventListener('click', () => {
    const system = dark.matches ? 'dark' : 'light'
    const next = (root.dataset.theme || system) === 'dark' ? 'light' : 'dark'
    if (next === system) delete root.dataset.theme
    else root.dataset.theme = next
    try {
      if (next === system) localStorage.removeItem('theme')
      else localStorage.setItem('theme', next)
    } catch { /* the choice lasts for this page */ }
  })

  for (const button of document.querySelectorAll('[data-copy]')) {
    button.addEventListener('click', async () => {
      let word = 'Copied'
      try { await navigator.clipboard.writeText(button.dataset.copy) } catch { word = 'Select and copy it' }
      button.textContent = word
      setTimeout(() => { button.textContent = 'Copy' }, 1600)
    })
  }

  const search = document.querySelector('#search')
  if (!search) return
  const items = [...document.querySelectorAll('[data-search]')]
  const groups = [...document.querySelectorAll('[data-group]')]
  const filters = [...document.querySelectorAll('[data-filter]')]
  const params = new URLSearchParams(location.search)
  let category = filters.some((f) => f.dataset.filter === params.get('category')) ? params.get('category') : ''
  search.value = params.get('q') || ''

  const update = () => {
    const words = search.value.toLowerCase().split(/\s+/).filter(Boolean)
    let shown = 0
    for (const item of items) {
      const hit = words.every((w) => item.dataset.search.includes(w))
        && (!category || item.dataset.category === category)
      item.hidden = !hit
      if (hit) shown += 1
    }
    for (const group of groups) group.hidden = !group.querySelector('[data-search]:not([hidden])')
    for (const f of filters) f.setAttribute('aria-pressed', String(f.dataset.filter === category))
    document.querySelector('#nothing').hidden = shown > 0
    document.querySelector('#found').textContent = words.length || category ? `${shown} found` : ''
    const q = new URLSearchParams()
    if (search.value.trim()) q.set('q', search.value.trim())
    if (category) q.set('category', category)
    history.replaceState(null, '', (q.size ? `?${q}` : location.pathname) + location.hash)
  }
  search.addEventListener('input', update)
  for (const f of filters) f.addEventListener('click', () => { category = f.dataset.filter; update() })
  document.querySelector('#reset').addEventListener('click', () => {
    search.value = ''; category = ''; update(); search.focus()
  })
  document.addEventListener('keydown', (e) => {
    if (e.key !== '/' || e.ctrlKey || e.metaKey || e.altKey || e.target.closest('input')) return
    e.preventDefault(); search.focus()
  })
  update()
})

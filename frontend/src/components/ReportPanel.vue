<template>
  <div class="report-panel">
    <div class="report-head">
      <span v-if="score != null" class="score">
        <span class="dot">✓</span>审校评分 {{ score }}
      </span>
      <span v-if="revisionCount > 0" class="revision">↻ 返工 {{ revisionCount }} 次</span>
      <span class="words">约 {{ report.length }} 字</span>
    </div>
    <article class="report-body" v-html="rendered"></article>
  </div>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  report: { type: String, default: '' },
  score: { type: Number, default: null },
  revisionCount: { type: Number, default: 0 },
})

function escapeHtml(s) {
  return s
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
}

function inline(s) {
  s = escapeHtml(s)
  s = s.replace(/`([^`]+)`/g, '<code class="md-code-in">$1</code>')
  s = s.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
  s = s.replace(/(^|[^*])\*([^*\n]+)\*/g, '$1<em>$2</em>')
  s = s.replace(/\[([^\]]+)\]\(([^)]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>')
  return s
}

function renderMarkdown(md) {
  const lines = md.replace(/\r\n/g, '\n').split('\n')
  let html = ''
  let i = 0
  const splitRow = (r) =>
    r.trim().replace(/^\|/, '').replace(/\|$/, '').split('|').map((c) => c.trim())

  while (i < lines.length) {
    const line = lines[i]
    if (!line.trim()) { i++; continue }

    // 代码块
    if (line.trim().startsWith('```')) {
      const buf = []
      i++
      while (i < lines.length && !lines[i].trim().startsWith('```')) { buf.push(lines[i]); i++ }
      i++
      html += `<pre class="md-code"><code>${escapeHtml(buf.join('\n'))}</code></pre>`
      continue
    }

    // 表格
    if (line.includes('|') && i + 1 < lines.length &&
        /^\s*\|?[\s:\-|]+\|?\s*$/.test(lines[i + 1])) {
      const head = splitRow(line)
      i += 2
      const rows = []
      while (i < lines.length && lines[i].includes('|') && lines[i].trim()) {
        rows.push(splitRow(lines[i])); i++
      }
      html +=
        `<div class="md-table-wrap"><table class="md-table"><thead><tr>` +
        head.map((h) => `<th>${inline(h)}</th>`).join('') +
        `</tr></thead><tbody>` +
        rows.map((r) => `<tr>${r.map((c) => `<td>${inline(c)}</td>`).join('')}</tr>`).join('') +
        `</tbody></table></div>`
      continue
    }

    let m
    // 标题
    if ((m = line.match(/^(#{1,6})\s+(.*)$/))) {
      const lvl = m[1].length
      html += `<h${lvl} class="md-h md-h${lvl}">${inline(m[2])}</h${lvl}>`
      i++; continue
    }
    // 分隔线
    if (/^(\s*[-*]){3,}\s*$/.test(line)) { html += '<hr class="md-hr">'; i++; continue }
    // 引用
    if (line.trim().startsWith('>')) {
      const buf = []
      while (i < lines.length && lines[i].trim().startsWith('>')) {
        buf.push(lines[i].trim().replace(/^>\s?/, '')); i++
      }
      html += `<blockquote class="md-quote">${inline(buf.join(' '))}</blockquote>`
      continue
    }
    // 无序列表
    if (/^\s*[-*+]\s+/.test(line)) {
      const items = []
      while (i < lines.length && /^\s*[-*+]\s+/.test(lines[i])) {
        items.push(lines[i].replace(/^\s*[-*+]\s+/, '')); i++
      }
      html += `<ul class="md-ul">${items.map((t) => `<li>${inline(t)}</li>`).join('')}</ul>`
      continue
    }
    // 有序列表
    if (/^\s*\d+\.\s+/.test(line)) {
      const items = []
      while (i < lines.length && /^\s*\d+\.\s+/.test(lines[i])) {
        items.push(lines[i].replace(/^\s*\d+\.\s+/, '')); i++
      }
      html += `<ol class="md-ol">${items.map((t) => `<li>${inline(t)}</li>`).join('')}</ol>`
      continue
    }
    // 普通段落
    const buf = []
    const isSpecial = (l) =>
      /^(#{1,6})\s/.test(l) || /^\s*[-*+]\s/.test(l) || /^\s*\d+\.\s/.test(l) ||
      l.trim().startsWith('```') || l.trim().startsWith('>') || l.includes('|')
    while (i < lines.length && lines[i].trim() && !isSpecial(lines[i])) {
      buf.push(lines[i]); i++
    }
    html += `<p class="md-p">${inline(buf.join(' '))}</p>`
  }
  return html
}

const rendered = computed(() => renderMarkdown(props.report))
</script>

<style scoped>
.report-panel { padding-top: 4px; }

.report-head {
  display: flex; gap: 10px; align-items: center;
  margin-bottom: 16px; flex-wrap: wrap;
}
.score {
  font-size: 12.5px; color: #06281c;
  background: linear-gradient(135deg, #3ddc97, #22b573);
  border-radius: 14px; padding: 4px 14px;
  box-shadow: 0 4px 14px rgba(61,220,151,.35);
  display: inline-flex; align-items: center; gap: 5px;
  font-weight: 600;
}
.score .dot { font-size: 11px; }
.revision {
  font-size: 12px; color: var(--warning);
  background: rgba(251,191,36,.12); border: 1px solid rgba(251,191,36,.3);
  border-radius: 12px; padding: 3px 12px;
}
.words { margin-left: auto; font-size: 12px; color: var(--text-dim); }

/* 文档主体 */
.report-body {
  background: linear-gradient(180deg, rgba(255,255,255,.04), rgba(255,255,255,.015));
  border: 1px solid var(--border);
  border-radius: 14px;
  padding: 28px 32px;
}
.report-body :deep(.md-h) { color: var(--text); line-height: 1.4; margin: 22px 0 12px; font-weight: 700; }
.report-body :deep(.md-h1) {
  font-size: 21px; text-align: center; margin: 4px 0 18px;
  padding-bottom: 14px; border-bottom: 1px solid var(--border-strong);
}
.report-body :deep(.md-h2) {
  font-size: 17px; padding-left: 12px;
  border-left: 4px solid; border-image: linear-gradient(180deg,var(--accent),var(--accent-2)) 1;
}
.report-body :deep(.md-h3) { font-size: 15px; color: #b9cbe8; }
.report-body :deep(.md-h4),
.report-body :deep(.md-h5),
.report-body :deep(.md-h6) { font-size: 13.5px; color: #a7b8d4; }

.report-body :deep(.md-p) { margin: 10px 0; font-size: 13.5px; line-height: 1.95; color: var(--text-muted); }
.report-body :deep(.md-p strong),
.report-body :deep(li strong) { color: #f4f8ff; font-weight: 700; }

.report-body :deep(.md-ul),
.report-body :deep(.md-ol) { margin: 10px 0; padding-left: 24px; font-size: 13.5px; line-height: 1.95; color: var(--text-muted); }
.report-body :deep(li) { margin: 5px 0; }
.report-body :deep(.md-ul) li::marker { color: var(--accent); }
.report-body :deep(.md-ol) li::marker { color: var(--accent); font-weight: bold; }

/* 表格 */
.report-body :deep(.md-table-wrap) { overflow-x: auto; margin: 16px 0; border-radius: 12px; border: 1px solid var(--border); }
.report-body :deep(.md-table) { border-collapse: collapse; width: 100%; font-size: 12.8px; background: rgba(255,255,255,.02); }
.report-body :deep(.md-table th) {
  background: linear-gradient(135deg, rgba(79,134,247,.35), rgba(123,108,245,.3));
  color: #dbe6ff; font-weight: 600; text-align: left;
  padding: 11px 13px; white-space: nowrap;
  border-bottom: 1px solid var(--border-strong);
}
.report-body :deep(.md-table td) { padding: 10px 13px; border-bottom: 1px solid var(--border); color: var(--text-muted); }
.report-body :deep(.md-table tbody tr:nth-child(even)) { background: rgba(255,255,255,.025); }
.report-body :deep(.md-table tbody tr:hover) { background: rgba(91,140,255,.1); }
.report-body :deep(.md-table tbody tr:last-child td) { border-bottom: none; }

/* 行内代码 / 代码块 */
.report-body :deep(.md-code-in) {
  background: rgba(91,140,255,.14); color: #9bbdff; border: 1px solid rgba(91,140,255,.25);
  border-radius: 6px; padding: 1px 6px; font-size: 12px;
  font-family: Consolas, monospace;
}
.report-body :deep(.md-code) {
  background: #0a1120; color: #c2d4ee; border: 1px solid var(--border);
  border-radius: 11px;
  padding: 15px 17px; overflow-x: auto; font-size: 12.5px;
  line-height: 1.7; margin: 14px 0; font-family: Consolas, monospace;
}

/* 引用 */
.report-body :deep(.md-quote) {
  margin: 14px 0; padding: 12px 17px;
  background: rgba(91,140,255,.08); border-left: 4px solid var(--accent);
  border-radius: 0 9px 9px 0; color: #b9cbe8; font-size: 13px; line-height: 1.85;
}

.report-body :deep(.md-hr) {
  border: none; height: 1px;
  background: linear-gradient(to right, transparent, var(--border-strong), transparent);
  margin: 24px 0;
}
.report-body :deep(a) { color: #8ab4ff; text-decoration: none; border-bottom: 1px solid rgba(138,180,255,.4); }

</style>

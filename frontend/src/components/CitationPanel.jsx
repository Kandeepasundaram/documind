export default function CitationPanel({ history }) {
  if (!history.length) return null

  return (
    <div className="citations-panel">
      {history.map((item, idx) => (
        <div key={idx} className="answer-block">
          <div className="question-bubble">
            <span className="q-label">Q</span>
            {item.query}
          </div>

          <div className="answer-bubble">
            <span className="a-label">A</span>
            <div className="answer-text">{item.answer}</div>
            <div className="timing">
              ⚡ Retrieved in {item.retrieval_time_ms?.toFixed(0)}ms · Generated in{' '}
              {item.generation_time_ms?.toFixed(0)}ms
            </div>
          </div>

          {item.cited_chunks?.length > 0 && (
            <div className="citations">
              <h4>Sources</h4>
              {item.cited_chunks.map((chunk, ci) => (
                <div key={ci} className="citation-chip">
                  <div className="citation-header">
                    <span className="source-badge">📄 {chunk.source}</span>
                    <span className="page-badge">p. {chunk.page}</span>
                  </div>
                  <blockquote className="citation-text">
                    {chunk.text.slice(0, 300)}
                    {chunk.text.length > 300 ? '...' : ''}
                  </blockquote>
                </div>
              ))}
            </div>
          )}
        </div>
      ))}
    </div>
  )
}

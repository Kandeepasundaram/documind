import { useState } from 'react'
import api from '../api'

export default function ChatBox({ collection, onAnswer }) {
  const [query, setQuery] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [topK, setTopK] = useState(3)

  const handleAsk = async (e) => {
    e.preventDefault()
    if (!query.trim()) return

    setLoading(true)
    setError(null)

    try {
      const res = await api.post('/ask', {
        query: query.trim(),
        collection_name: collection,
        top_k: topK,
      })
      onAnswer(query.trim(), res)
      setQuery('')
    } catch (err) {
      setError(err.message || 'Ask failed')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="chat-card">
      <h2>Ask a Question</h2>
      <p className="collection-badge">
        Collection: <strong>{collection}</strong>
      </p>

      <form onSubmit={handleAsk} className="chat-form">
        <textarea
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Ask anything about the uploaded document..."
          disabled={loading}
          rows={3}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
              e.preventDefault()
              handleAsk(e)
            }
          }}
        />
        <div className="chat-controls">
          <label>
            Top-K results
            <input
              type="number"
              value={topK}
              onChange={(e) => setTopK(Number(e.target.value))}
              min={1}
              max={10}
              disabled={loading}
              className="topk-input"
            />
          </label>
          <button type="submit" disabled={loading || !query.trim()} className="ask-btn">
            {loading ? (
              <>
                <span className="spinner" /> Thinking...
              </>
            ) : (
              'Ask →'
            )}
          </button>
        </div>
      </form>

      {error && <div className="error-message">⚠ {error}</div>}
    </div>
  )
}

import { useCallback, useEffect, useState } from 'react'
import api from '../api'

const GRADES = [
  { label: 'Again', quality: 0 },
  { label: 'Hard', quality: 3 },
  { label: 'Good', quality: 4 },
  { label: 'Easy', quality: 5 },
]

export default function FlashcardReview({ collection }) {
  const [due, setDue] = useState([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [revealed, setRevealed] = useState(false)

  const fetchDue = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const res = await api.get(`/mindcastle/${encodeURIComponent(collection)}/due`)
      setDue(res.due)
      setRevealed(false)
    } catch (err) {
      setError(err.message || 'Failed to load due flashcards')
    } finally {
      setLoading(false)
    }
  }, [collection])

  useEffect(() => {
    fetchDue()
  }, [fetchDue])

  const handleReview = async (quality) => {
    const [current, ...rest] = due
    if (!current) return
    try {
      await api.post(`/mindcastle/flashcards/${current.id}/review`, { quality })
      setDue(rest)
      setRevealed(false)
    } catch (err) {
      setError(err.message || 'Failed to record review')
    }
  }

  if (loading) return <p className="review-status">Loading review queue...</p>
  if (error) return <div className="error-message">⚠ {error}</div>

  const current = due[0]

  return (
    <div className="flashcard-review">
      <div className="flashcard-header">
        <h3>Review</h3>
        <span className="due-count">{due.length} due</span>
      </div>

      {!current ? (
        <p className="review-status">✅ All caught up.</p>
      ) : (
        <div className="flashcard">
          <p className="flashcard-question">{current.question}</p>
          {revealed ? (
            <>
              <p className="flashcard-answer">{current.answer}</p>
              <div className="grade-buttons">
                {GRADES.map((g) => (
                  <button key={g.label} onClick={() => handleReview(g.quality)} className={`grade-${g.label.toLowerCase()}`}>
                    {g.label}
                  </button>
                ))}
              </div>
            </>
          ) : (
            <button className="reveal-btn" onClick={() => setRevealed(true)}>
              Reveal answer
            </button>
          )}
        </div>
      )}
    </div>
  )
}

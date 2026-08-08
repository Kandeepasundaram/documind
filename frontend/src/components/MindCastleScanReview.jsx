import { useState } from 'react'
import api from '../api'

export default function MindCastleScanReview({ collection, items, roomOptions, onItemResolved }) {
  const [error, setError] = useState(null)
  const [drafts, setDrafts] = useState({})

  const draftFor = (index, item) =>
    drafts[index] || { name: item.suggested_room_name, description: item.suggested_room_description }

  const updateDraft = (index, item, patch) => {
    setDrafts((prev) => ({ ...prev, [index]: { ...draftFor(index, item), ...patch } }))
  }

  const resolveExisting = async (item, index, roomId) => {
    if (!roomId) return
    setError(null)
    try {
      const res = await api.post(`/mindcastle/${encodeURIComponent(collection)}/resolve/existing-room`, {
        room_id: roomId,
        label: item.label,
        fact: item.fact,
        image_association: item.image_association,
      })
      onItemResolved(index, res)
    } catch (err) {
      setError(err.message || 'Failed to place item')
    }
  }

  const resolveNew = async (item, index) => {
    const draft = draftFor(index, item)
    if (!draft.name.trim()) return
    setError(null)
    try {
      const res = await api.post(`/mindcastle/${encodeURIComponent(collection)}/resolve/new-room`, {
        name: draft.name,
        description: draft.description,
        label: item.label,
        fact: item.fact,
        image_association: item.image_association,
      })
      onItemResolved(index, res)
    } catch (err) {
      setError(err.message || 'Failed to create room')
    }
  }

  if (items.length === 0) return null

  return (
    <div className="scan-review">
      <h3>New items to place ({items.length})</h3>
      {error && <div className="error-message">⚠ {error}</div>}
      {items.map((item, index) => {
        const draft = draftFor(index, item)
        return (
          <div key={`${item.label}-${index}`} className="scan-review-item">
            <p>
              <strong>{item.label}:</strong> {item.fact}
            </p>

            <div className="scan-review-actions">
              <select defaultValue="" onChange={(e) => resolveExisting(item, index, e.target.value)}>
                <option value="" disabled>
                  Add to existing room…
                </option>
                {roomOptions.map((r) => (
                  <option key={r.room_id} value={r.room_id}>
                    {r.name}
                  </option>
                ))}
              </select>

              <span className="scan-review-or">or create a new room</span>
              <input
                type="text"
                value={draft.name}
                onChange={(e) => updateDraft(index, item, { name: e.target.value })}
                placeholder="Room name"
              />
              <input
                type="text"
                value={draft.description}
                onChange={(e) => updateDraft(index, item, { description: e.target.value })}
                placeholder="Room description"
              />
              <button onClick={() => resolveNew(item, index)}>Create room</button>
            </div>
          </div>
        )
      })}
    </div>
  )
}

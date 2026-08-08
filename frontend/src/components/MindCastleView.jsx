import { useCallback, useEffect, useState } from 'react'
import api from '../api'
import FlashcardReview from './FlashcardReview'
import MindCastleScanReview from './MindCastleScanReview'

export default function MindCastleView({ collection, lastUpload }) {
  const [palace, setPalace] = useState(null)
  const [loading, setLoading] = useState(true)
  const [generating, setGenerating] = useState(false)
  const [scanning, setScanning] = useState(false)
  const [error, setError] = useState(null)
  const [notFound, setNotFound] = useState(false)
  const [unplaced, setUnplaced] = useState([])

  const fetchPalace = useCallback(async () => {
    setLoading(true)
    setError(null)
    setNotFound(false)
    try {
      const res = await api.get(`/mindcastle/${encodeURIComponent(collection)}`)
      setPalace(res)
    } catch (err) {
      setNotFound(true)
      setError(err.message || null)
    } finally {
      setLoading(false)
    }
  }, [collection])

  useEffect(() => {
    fetchPalace()
  }, [fetchPalace])

  const handleGenerate = async () => {
    setGenerating(true)
    setError(null)
    try {
      const res = await api.post(`/mindcastle/${encodeURIComponent(collection)}/generate`)
      setPalace(res)
      setNotFound(false)
      setUnplaced([])
    } catch (err) {
      setError(err.message || 'Failed to generate mind castle')
    } finally {
      setGenerating(false)
    }
  }

  const handleScan = async () => {
    if (!lastUpload?.documents?.length) return
    setScanning(true)
    setError(null)
    try {
      const res = await api.post(`/mindcastle/${encodeURIComponent(collection)}/scan`, {
        source_documents: lastUpload.documents,
      })
      setPalace({ collection: res.collection, rooms: res.rooms, generated_at: res.generated_at })
      setUnplaced(res.unplaced)
    } catch (err) {
      setError(err.message || 'Failed to scan document')
    } finally {
      setScanning(false)
    }
  }

  const handleItemResolved = (index, res) => {
    setUnplaced((prev) => prev.filter((_, i) => i !== index))
    setPalace((prev) => {
      const rooms = prev.rooms.filter((r) => r.room_id !== res.room.room_id)
      return { ...prev, rooms: [...rooms, res.room] }
    })
  }

  if (loading) return <p className="review-status">Loading mind castle...</p>

  if (notFound || !palace) {
    return (
      <div className="mindcastle-empty">
        <p>No mind castle generated yet for this collection.</p>
        <button className="ask-btn" onClick={handleGenerate} disabled={generating}>
          {generating ? 'Building palace...' : 'Generate Mind Castle'}
        </button>
        {error && <div className="error-message">⚠ {error}</div>}
      </div>
    )
  }

  return (
    <div className="mindcastle-view">
      <div className="mindmap-toolbar">
        <h2>Mind Castle</h2>
        <div className="mindcastle-toolbar-actions">
          {lastUpload?.documents?.length > 0 && (
            <button className="ask-btn" onClick={handleScan} disabled={scanning}>
              {scanning ? 'Scanning...' : `Scan "${lastUpload.documents.join(', ')}" into castle`}
            </button>
          )}
          <button className="refresh-btn" onClick={handleGenerate} disabled={generating}>
            {generating ? 'Regenerating...' : 'Regenerate'}
          </button>
        </div>
      </div>

      {error && <div className="error-message">⚠ {error}</div>}

      <MindCastleScanReview
        collection={collection}
        items={unplaced}
        roomOptions={palace.rooms.map((r) => ({ room_id: r.room_id, name: r.name }))}
        onItemResolved={handleItemResolved}
      />

      <FlashcardReview collection={collection} />

      <div className="rooms-list">
        {palace.rooms.map((room) => (
          <details key={room.room_id} className="room-card">
            <summary>{room.name}</summary>
            <p className="room-description">{room.description}</p>
            <ul className="loci-list">
              {room.loci.map((locus) => (
                <li key={locus.locus_id}>
                  <strong>{locus.label}:</strong> {locus.fact}
                  {locus.image_association && (
                    <span className="image-association"> — {locus.image_association}</span>
                  )}
                </li>
              ))}
            </ul>
          </details>
        ))}
      </div>
    </div>
  )
}

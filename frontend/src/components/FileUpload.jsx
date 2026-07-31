import { useState, useRef } from 'react'
import api from '../api'

export default function FileUpload({ onUploadSuccess }) {
  const [dragging, setDragging] = useState(false)
  const [uploading, setUploading] = useState(false)
  const [error, setError] = useState(null)
  const [collection, setCollection] = useState('documents')
  const [strategy, setStrategy] = useState('recursive')
  const fileRef = useRef()

  const handleFile = async (file) => {
    if (!file || !file.name.endsWith('.pdf')) {
      setError('Please upload a PDF file.')
      return
    }
    setError(null)
    setUploading(true)

    try {
      const form = new FormData()
      form.append('file', file)
      form.append('collection_name', collection)
      form.append('chunking_strategy', strategy)

      const res = await api.post('/upload', form, {
        headers: { 'Content-Type': 'multipart/form-data' },
      })
      onUploadSuccess(res, collection)
    } catch (err) {
      setError(err.message || 'Upload failed')
    } finally {
      setUploading(false)
    }
  }

  const onDrop = (e) => {
    e.preventDefault()
    setDragging(false)
    const file = e.dataTransfer.files[0]
    handleFile(file)
  }

  return (
    <div className="upload-card">
      <h2>Upload Document</h2>

      <div className="upload-controls">
        <label>
          Collection name
          <input
            value={collection}
            onChange={(e) => setCollection(e.target.value)}
            placeholder="documents"
            disabled={uploading}
          />
        </label>
        <label>
          Chunking strategy
          <select
            value={strategy}
            onChange={(e) => setStrategy(e.target.value)}
            disabled={uploading}
          >
            <option value="recursive">Recursive (semantic)</option>
            <option value="fixed">Fixed-size</option>
          </select>
        </label>
      </div>

      <div
        className={`drop-zone ${dragging ? 'drag-over' : ''} ${uploading ? 'uploading' : ''}`}
        onDragOver={(e) => {
          e.preventDefault()
          setDragging(true)
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={onDrop}
        onClick={() => !uploading && fileRef.current.click()}
      >
        <input
          ref={fileRef}
          type="file"
          accept=".pdf"
          style={{ display: 'none' }}
          onChange={(e) => handleFile(e.target.files[0])}
        />
        {uploading ? (
          <div className="upload-spinner">
            <span className="spinner" />
            <p>Ingesting PDF...</p>
          </div>
        ) : (
          <>
            <div className="drop-icon">📄</div>
            <p>
              Drop a PDF here or <strong>click to browse</strong>
            </p>
            <p className="drop-sub">PDF files only</p>
          </>
        )}
      </div>

      {error && <div className="error-message">⚠ {error}</div>}
    </div>
  )
}

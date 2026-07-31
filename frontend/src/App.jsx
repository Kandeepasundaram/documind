import { useState } from 'react'
import FileUpload from './components/FileUpload'
import ChatBox from './components/ChatBox'
import CitationPanel from './components/CitationPanel'
import './App.css'

function App() {
  const [uploadInfo, setUploadInfo] = useState(null)
  const [collection, setCollection] = useState('documents')
  const [history, setHistory] = useState([])

  const handleUploadSuccess = (data, col) => {
    setUploadInfo(data)
    setCollection(col)
    setHistory([])
  }

  const handleAnswer = (query, data) => {
    setHistory((prev) => [{ query, ...data }, ...prev])
  }

  return (
    <div className="app-layout">
      <header className="app-header">
        <div className="header-inner">
          <h1>DocuMind</h1>
          <p>RAG Document Q&amp;A — powered by Gemini + ChromaDB</p>
        </div>
      </header>

      <main className="app-main">
        <aside className="sidebar">
          <FileUpload onUploadSuccess={handleUploadSuccess} />

          {uploadInfo && (
            <div className="upload-summary">
              <h3>✅ Ingested</h3>
              <ul>
                <li>📁 {uploadInfo.documents?.join(', ')}</li>
                <li>🧩 {uploadInfo.chunks} chunks</li>
                <li>📝 ~{uploadInfo.total_tokens?.toLocaleString()} tokens</li>
              </ul>
            </div>
          )}
        </aside>

        <section className="content">
          {uploadInfo ? (
            <>
              <ChatBox collection={collection} onAnswer={handleAnswer} />
              <CitationPanel history={history} />
            </>
          ) : (
            <div className="empty-state">
              <div className="empty-icon">📚</div>
              <h2>Upload a PDF to get started</h2>
              <p>Drop any PDF in the panel on the left, then ask questions about it.</p>
              <div className="feature-pills">
                <span>✦ Semantic search</span>
                <span>✦ Source citations</span>
                <span>✦ Two chunking strategies</span>
              </div>
            </div>
          )}
        </section>
      </main>
    </div>
  )
}

export default App

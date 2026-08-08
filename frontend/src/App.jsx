import { useState } from 'react'
import FileUpload from './components/FileUpload'
import ChatBox from './components/ChatBox'
import CitationPanel from './components/CitationPanel'
import MindmapView from './components/MindmapView'
import MindCastleView from './components/MindCastleView'
import api from './api'
import './App.css'

function App() {
  const [uploadInfo, setUploadInfo] = useState(null)
  const [collection, setCollection] = useState('documents')
  const [history, setHistory] = useState([])
  const [view, setView] = useState('chat')

  const handleUploadSuccess = (data, col) => {
    setUploadInfo(data)
    setCollection(col)
    setHistory([])
    setView('chat')
  }

  const handleAnswer = (query, data) => {
    setHistory((prev) => [{ query, ...data }, ...prev])
    api.post('/mindmap/grow', { collection_name: collection, query, answer: data.answer }).catch(console.error)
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
              <nav className="view-tabs">
                <button className={view === 'chat' ? 'active' : ''} onClick={() => setView('chat')}>
                  💬 Chat
                </button>
                <button className={view === 'mindmap' ? 'active' : ''} onClick={() => setView('mindmap')}>
                  🧠 Mindmap
                </button>
                <button className={view === 'mindcastle' ? 'active' : ''} onClick={() => setView('mindcastle')}>
                  🏰 Mind Castle
                </button>
              </nav>

              {view === 'chat' && (
                <>
                  <ChatBox collection={collection} onAnswer={handleAnswer} />
                  <CitationPanel history={history} />
                </>
              )}

              {view === 'mindmap' && <MindmapView collection={collection} />}
              {view === 'mindcastle' && <MindCastleView collection={collection} lastUpload={uploadInfo} />}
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

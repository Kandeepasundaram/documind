import { useState, useEffect } from 'react'
import { useApi } from './hooks/useApi'
import './App.css'

function App() {
  const [result, setResult] = useState(null)
  const { apiCall, loading, error } = useApi()
  const { apiCall: addDocument, loading: docLoading, error: docError } = useApi()
  const { apiCall: askQuestion, loading: queryLoading, error: queryError } = useApi()

  const [docForm, setDocForm] = useState({ id: '', text: '', metadata: '' })
  const [docResult, setDocResult] = useState(null)
  const [queryForm, setQueryForm] = useState({ question: '', top_k: 3 })
  const [queryResult, setQueryResult] = useState(null)

  useEffect(() => {
    const checkHealth = async () => {
      try {
        const response = await apiCall('GET', '/health')
        setResult({
          success: true,
          data: response,
        })
      } catch (err) {
        setResult({
          success: false,
          error: err.message,
        })
      }
    }
    checkHealth()
  }, [])

  const handleTestApiCall = async () => {
    try {
      const response = await apiCall('GET', '/health')
      setResult({
        success: true,
        data: response,
      })
    } catch (err) {
      setResult({
        success: false,
        error: err.message,
      })
    }
  }

  const handleAddDocument = async (e) => {
    e.preventDefault()
    try {
      const metadata = docForm.metadata.trim() ? JSON.parse(docForm.metadata) : undefined
      const response = await addDocument('POST', '/documents', {
        id: docForm.id,
        text: docForm.text,
        metadata,
      })
      setDocResult({ success: true, data: response })
    } catch (err) {
      setDocResult({ success: false, error: err.message })
    }
  }

  const handleAskQuestion = async (e) => {
    e.preventDefault()
    try {
      const response = await askQuestion('POST', '/query', {
        question: queryForm.question,
        top_k: Number(queryForm.top_k),
      })
      setQueryResult({ success: true, data: response })
    } catch (err) {
      setQueryResult({ success: false, error: err.message })
    }
  }

  return (
    <div className="container">
      <h1>GenAI Project Template</h1>
      <p>Frontend successfully loaded and connected to backend</p>

      <button onClick={handleTestApiCall} disabled={loading} className="btn">
        {loading ? 'Loading...' : 'Test API Call'}
      </button>

      {result && (
        <div className={`result ${result.success ? 'success' : 'error'}`}>
          <h2>{result.success ? 'Success' : 'Error'}</h2>
          <pre>{JSON.stringify(result, null, 2)}</pre>
        </div>
      )}

      {error && <div className="error-message">Error: {error}</div>}

      <section className="demo-section">
        <h2>Add Document (RAG demo)</h2>
        <form onSubmit={handleAddDocument} className="form-group">
          <input
            type="text"
            placeholder="id"
            value={docForm.id}
            onChange={(e) => setDocForm({ ...docForm, id: e.target.value })}
            required
          />
          <textarea
            placeholder="text"
            value={docForm.text}
            onChange={(e) => setDocForm({ ...docForm, text: e.target.value })}
            required
          />
          <textarea
            placeholder='metadata (optional JSON, e.g. {"source": "wiki"})'
            value={docForm.metadata}
            onChange={(e) => setDocForm({ ...docForm, metadata: e.target.value })}
          />
          <button type="submit" disabled={docLoading} className="btn">
            {docLoading ? 'Storing...' : 'Add Document'}
          </button>
        </form>

        {docResult && (
          <div className={`result ${docResult.success ? 'success' : 'error'}`}>
            <h2>{docResult.success ? 'Success' : 'Error'}</h2>
            <pre>{JSON.stringify(docResult, null, 2)}</pre>
          </div>
        )}
        {docError && <div className="error-message">Error: {docError}</div>}
      </section>

      <section className="demo-section">
        <h2>Ask a Question (RAG demo)</h2>
        <form onSubmit={handleAskQuestion} className="form-group">
          <input
            type="text"
            placeholder="question"
            value={queryForm.question}
            onChange={(e) => setQueryForm({ ...queryForm, question: e.target.value })}
            required
          />
          <input
            type="number"
            min="1"
            max="20"
            value={queryForm.top_k}
            onChange={(e) => setQueryForm({ ...queryForm, top_k: e.target.value })}
          />
          <button type="submit" disabled={queryLoading} className="btn">
            {queryLoading ? 'Asking...' : 'Ask'}
          </button>
        </form>

        {queryResult && (
          <div className={`result ${queryResult.success ? 'success' : 'error'}`}>
            <h2>{queryResult.success ? 'Success' : 'Error'}</h2>
            <pre>{JSON.stringify(queryResult, null, 2)}</pre>
          </div>
        )}
        {queryError && <div className="error-message">Error: {queryError}</div>}
      </section>
    </div>
  )
}

export default App

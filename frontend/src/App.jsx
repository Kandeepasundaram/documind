import { useState, useEffect } from 'react'
import { useApi } from './hooks/useApi'
import './App.css'

function App() {
  const [result, setResult] = useState(null)
  const { apiCall, loading, error } = useApi()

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

  return (
    <div className="container">
      <h1>GenAI Project Template</h1>
      <p>Frontend successfully loaded and connected to backend</p>

      <button
        onClick={handleTestApiCall}
        disabled={loading}
        className="btn"
      >
        {loading ? 'Loading...' : 'Test API Call'}
      </button>

      {result && (
        <div className={`result ${result.success ? 'success' : 'error'}`}>
          <h2>{result.success ? 'Success' : 'Error'}</h2>
          <pre>{JSON.stringify(result, null, 2)}</pre>
        </div>
      )}

      {error && (
        <div className="error-message">
          Error: {error}
        </div>
      )}
    </div>
  )
}

export default App

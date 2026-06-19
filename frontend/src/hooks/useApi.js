import { useState } from 'react'
import api from '../api'

export const useApi = () => {
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)

  const apiCall = async (method, endpoint, data = null) => {
    setLoading(true)
    setError(null)
    try {
      const response = await api({
        method,
        url: endpoint,
        data,
      })
      return response
    } catch (err) {
      setError(err.message)
      throw err
    } finally {
      setLoading(false)
    }
  }

  return { apiCall, loading, error }
}

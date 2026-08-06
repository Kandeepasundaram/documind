import { useCallback, useEffect, useMemo, useState } from 'react'
import ReactFlow, { Background, Controls, MiniMap, ReactFlowProvider } from 'reactflow'
import 'reactflow/dist/style.css'
import api from '../api'
import { layoutNodes } from '../utils/graphLayout'

const NODE_COLORS = {
  document: '#6c8bff',
  chat: '#a78bfa',
}

function toFlowElements(graph) {
  const laidOut = layoutNodes(graph.nodes)
  const nodes = laidOut.map((n) => ({
    id: n.id,
    position: n.position,
    data: { label: n.label },
    style: {
      background: '#1a1d2e',
      color: '#e2e8f0',
      border: `2px solid ${NODE_COLORS[n.source] || '#2e3250'}`,
      borderRadius: 8,
      fontSize: 12,
      padding: '6px 10px',
    },
  }))

  const edges = graph.edges.map((e) => ({
    id: `${e.source}-${e.target}`,
    source: e.source,
    target: e.target,
    label: e.relation,
    style: { stroke: '#2e3250' },
    labelStyle: { fill: '#8892b0', fontSize: 10 },
  }))

  return { nodes, edges }
}

export default function MindmapView({ collection }) {
  const [graph, setGraph] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)

  const fetchGraph = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const res = await api.get(`/mindmap/${encodeURIComponent(collection)}`)
      setGraph(res)
    } catch (err) {
      setError(err.message || 'Failed to load mindmap')
    } finally {
      setLoading(false)
    }
  }, [collection])

  useEffect(() => {
    fetchGraph()
  }, [fetchGraph])

  const flowElements = useMemo(() => (graph ? toFlowElements(graph) : { nodes: [], edges: [] }), [graph])

  return (
    <div className="mindmap-view">
      <div className="mindmap-toolbar">
        <h2>Mindmap</h2>
        <button className="refresh-btn" onClick={fetchGraph} disabled={loading}>
          {loading ? 'Loading...' : 'Refresh'}
        </button>
      </div>

      {error && <div className="error-message">⚠ {error}</div>}

      {graph && graph.node_count === 0 && !loading && (
        <div className="empty-state">
          <p>No concepts extracted yet.</p>
        </div>
      )}

      {graph && graph.node_count > 0 && (
        <div className="mindmap-canvas">
          <ReactFlowProvider>
            <ReactFlow
              nodes={flowElements.nodes}
              edges={flowElements.edges}
              fitView
              proOptions={{ hideAttribution: true }}
            >
              <Background color="#2e3250" gap={20} />
              <Controls />
              <MiniMap
                nodeColor={(n) => n.style?.border?.split(' ').pop() || '#2e3250'}
                maskColor="rgba(15, 17, 23, 0.7)"
                style={{ background: '#1a1d2e' }}
              />
            </ReactFlow>
          </ReactFlowProvider>
        </div>
      )}
    </div>
  )
}

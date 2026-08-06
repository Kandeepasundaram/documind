/** Deterministic radial layout: node 0 centered, remaining nodes spread in rings. */
export function layoutNodes(nodes) {
  if (nodes.length === 0) return []

  const [first, ...rest] = nodes
  const positioned = [{ ...first, position: { x: 0, y: 0 } }]

  const perRing = 8
  rest.forEach((node, i) => {
    const ring = Math.floor(i / perRing) + 1
    const indexInRing = i % perRing
    const countInRing = Math.min(perRing, rest.length - Math.floor(i / perRing) * perRing)
    const angle = (2 * Math.PI * indexInRing) / countInRing
    const radius = ring * 220

    positioned.push({
      ...node,
      position: {
        x: Math.round(radius * Math.cos(angle)),
        y: Math.round(radius * Math.sin(angle)),
      },
    })
  })

  return positioned
}

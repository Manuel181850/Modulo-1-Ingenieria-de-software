// Recorre el grafo a lo ancho para que las entidades conectadas queden juntas
function ordenar(grafo) {
  const vecinos = new Map(grafo.nodos.map((n) => [n.id, []]))
  grafo.aristas.forEach((a) => {
    if (!vecinos.has(a.origen) || !vecinos.has(a.destino)) return
    vecinos.get(a.origen).push(a.destino)
    vecinos.get(a.destino).push(a.origen)
  })
  const visto = new Set()
  const orden = []
  const porGrado = [...grafo.nodos].sort((a, b) => vecinos.get(b.id).length - vecinos.get(a.id).length)
  for (const inicio of porGrado) {
    if (visto.has(inicio.id)) continue
    const cola = [inicio.id]
    visto.add(inicio.id)
    for (let cursor = 0; cursor < cola.length; cursor += 1) {
      const id = cola[cursor]
      orden.push(id)
      for (const v of vecinos.get(id)) if (!visto.has(v)) (visto.add(v), cola.push(v))
    }
  }
  return orden
}

// Agrupar por par no dirigido, pero conservar la dirección de cada flecha.
// El normal se calcula siempre desde el ID menor: invertir origen/destino
// no invierte el carril físico ni superpone relaciones recíprocas.
export function geometriaAristas(aristas, posiciones) {
  const grupos = new Map()
  for (const a of aristas) {
    if (!posiciones[a.origen] || !posiciones[a.destino] || a.origen === a.destino) continue
    const clave = [a.origen, a.destino].sort((x, y) => x - y).join(':')
    if (!grupos.has(clave)) grupos.set(clave, [])
    grupos.get(clave).push(a)
  }
  const resultado = []
  const avanzar = (p, hacia, distancia) => {
    const largo = Math.hypot(hacia.x - p.x, hacia.y - p.y) || 1
    return { x: p.x + (hacia.x - p.x) * distancia / largo, y: p.y + (hacia.y - p.y) * distancia / largo }
  }
  for (const grupo of grupos.values()) {
    grupo.sort((a, b) => a.id - b.id)
    grupo.forEach((a, i) => {
      const o = posiciones[a.origen]
      const d = posiciones[a.destino]
      const signo = a.origen < a.destino ? 1 : -1
      const largo = Math.hypot(d.x - o.x, d.y - o.y) || 1
      const carril = i - (grupo.length - 1) / 2
      const desplazamiento = carril * 52
      const control = {
        x: (o.x + d.x) / 2 - signo * (d.y - o.y) / largo * desplazamiento,
        y: (o.y + d.y) / 2 + signo * (d.x - o.x) / largo * desplazamiento,
      }
      const inicio = avanzar(o, control, Math.min(20, largo / 4))
      const fin = avanzar(d, control, Math.min(22, largo / 4))
      resultado.push({
        arista: a,
        control,
        trazado: carril === 0
          ? `M ${inicio.x} ${inicio.y} L ${fin.x} ${fin.y}`
          : `M ${inicio.x} ${inicio.y} Q ${control.x} ${control.y} ${fin.x} ${fin.y}`,
        etiqueta: {
          x: (inicio.x + 2 * control.x + fin.x) / 4,
          y: (inicio.y + 2 * control.y + fin.y) / 4 - 4,
        },
      })
    })
  }
  return resultado
}


const idValido = id => Number.isSafeInteger(id) && id > 0
const textoValido = valor => typeof valor === 'string' && valor.trim().length > 0

export function normalizarGrafo(grafo) {
  const nodos = new Map()
  for (const n of Array.isArray(grafo?.nodos) ? grafo.nodos : []) {
    if (n && idValido(n.id) && textoValido(n.tipo) && textoValido(n.etiqueta) && !nodos.has(n.id)) nodos.set(n.id, n)
  }
  const aristas = new Map()
  for (const a of Array.isArray(grafo?.aristas) ? grafo.aristas : []) {
    if (a && idValido(a.id) && textoValido(a.tipo_relacion) && nodos.has(a.origen) && nodos.has(a.destino) && a.origen !== a.destino && !aristas.has(a.id)) aristas.set(a.id, a)
  }
  return { nodos: [...nodos.values()], aristas: [...aristas.values()] }
}

export function distribuirGrafo(datos) {
  const orden = ordenar(datos)
  const n = orden.length
  const radio = Math.max(190, n * 54 / (2 * Math.PI))
  const ancho = Math.max(820, 2 * radio * 1.35 + 220)
  const alto = Math.max(520, 2 * radio + 140)
  const posiciones = Object.fromEntries(orden.map((id, i) => {
    const angulo = 2 * Math.PI * i / Math.max(n, 1) - Math.PI / 2
    return [id, n === 1 ? { x: ancho / 2, y: alto / 2 } : {
      x: ancho / 2 + radio * 1.35 * Math.cos(angulo),
      y: alto / 2 + radio * Math.sin(angulo),
    }]
  }))
  const trazados = geometriaAristas(datos.aristas, posiciones)
  // El casco convexo de una Bézier contiene la curva; incluir controles
  // evita recortar carriles externos. Margen adicional para textos y flechas.
  let minX = 0, minY = 0, maxX = ancho, maxY = alto
  for (const { control, etiqueta } of trazados) {
    minX = Math.min(minX, control.x - 30, etiqueta.x - 180)
    minY = Math.min(minY, control.y - 30, etiqueta.y - 20)
    maxX = Math.max(maxX, control.x + 30, etiqueta.x + 180)
    maxY = Math.max(maxY, control.y + 30, etiqueta.y + 20)
  }
  return { posiciones, trazados, viewBox: [minX, minY, maxX - minX, maxY - minY] }
}

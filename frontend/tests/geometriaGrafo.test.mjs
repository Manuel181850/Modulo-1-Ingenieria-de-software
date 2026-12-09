import { test } from 'node:test'
import assert from 'node:assert/strict'
import { normalizarGrafo, distribuirGrafo, geometriaAristas } from '../src/modules/capturista/lib/geometriaGrafo.mjs'

const nodo = id => ({ id, tipo: 'PERSONA', etiqueta: 'Ficticio ' + id })
const arista = (id, origen, destino) => ({ id, origen, destino, tipo_relacion: 'ASOCIADO_CON' })

test('entrada vacía y malformada', () => {
  for (const entrada of [null, {}, { nodos: 1, aristas: false }]) {
    const datos = normalizarGrafo(entrada)
    assert.deepEqual(datos, { nodos: [], aristas: [] })
    assert.deepEqual(distribuirGrafo(datos).trazados, [])
  }
})
test('nodo individual centrado', () => {
  const d = distribuirGrafo(normalizarGrafo({ nodos: [nodo(1)] }))
  assert.deepEqual(d.posiciones[1], { x: 410, y: 260 })
})
test('descarta duplicados, inválidos, autorrelaciones y huérfanas', () => {
  const d = normalizarGrafo({ nodos: [nodo(1), nodo(2), nodo(1), nodo(-1), nodo('3'), null],
    aristas: [arista(1,1,2), arista(1,2,1), arista(2,1,9), arista(3,1,1), arista(-1,1,2), { ...arista(4,1,2), tipo_relacion: null }] })
  assert.deepEqual(d.nodos.map(n => n.id), [1,2])
  assert.deepEqual(d.aristas.map(a => a.id), [1])
})
test('una relación es recta y conserva dirección', () => {
  const [t] = geometriaAristas([arista(1,2,1)], { 1:{x:0,y:0}, 2:{x:300,y:0} })
  assert.equal(t.trazado, 'M 280 0 L 22 0')
})
test('tres relaciones recíprocas conservan carriles distintos', () => {
  const t = geometriaAristas([arista(3,1,2), arista(2,2,1), arista(1,1,2)], { 1:{x:0,y:0}, 2:{x:300,y:0} })
  assert.equal(new Set(t.map(a => a.etiqueta.y)).size,3)
  assert.equal(t.filter(a => a.trazado.includes(' Q ')).length,2)
  assert.deepEqual(t.map(a => a.arista.id),[1,2,3])
})
test('80 nodos: separación geométrica y expansión', () => {
  const d = distribuirGrafo(normalizarGrafo({ nodos: Array.from({length:80},(_,i)=>nodo(i+1)) }))
  const p = Object.values(d.posiciones)
  assert.equal(p.length,80)
  assert.ok(d.viewBox[2]>820)
  for(let i=0;i<p.length;i++) for(let j=i+1;j<p.length;j++) assert.ok(Math.hypot(p[i].x-p[j].x,p[i].y-p[j].y)>36)
})
test('30 relaciones: controles y etiquetas dentro del viewBox', () => {
  const d = distribuirGrafo(normalizarGrafo({nodos:[nodo(1),nodo(2)],aristas:Array.from({length:30},(_,i)=>arista(i+1,1,2))}))
  const [x,y,w,h]=d.viewBox
  assert.equal(d.trazados.length,30)
  for(const t of d.trazados) for(const p of [t.control,t.etiqueta]) assert.ok(p.x>=x&&p.x<=x+w&&p.y>=y&&p.y<=y+h)
})

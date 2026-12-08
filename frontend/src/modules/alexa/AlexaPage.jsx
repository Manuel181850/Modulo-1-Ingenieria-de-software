import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { Mic, Send } from 'lucide-react'

const CUENTAS = [
  { id: 'token-ana', etiqueta: 'Ana · ve el caso 1042' },
  { id: 'token-sin-permiso', etiqueta: 'Luis · sin permiso' },
  { id: 'token-sin-alertas', etiqueta: 'Ana · sin alertas' },
  { id: 'token-varias-alertas', etiqueta: 'Ana · tres alertas' },
  { id: '', etiqueta: 'Sin cuenta vinculada' },
]

function sesionGuardada() {
  try {
    const token = localStorage.getItem('token') || sessionStorage.getItem('token') || ''
    const crudo = localStorage.getItem('usuario_actual')
    if (!token || !crudo) return null
    const usuario = JSON.parse(crudo)
    const nombre = String(usuario?.nombre || usuario?.usuario || '').trim()
    if (!nombre) return null
    return { token, nombre }
  } catch {
    return null
  }
}

const SUGERENCIAS = [
  'consulta el caso 1042',
  'estatus del caso 1042',
  'quién lleva el caso 1042',
  'mis alertas',
  'siguiente',
  'ayuda',
]

function reconocimientoDeVoz() {
  if (typeof window === 'undefined') return null
  return window.SpeechRecognition || window.webkitSpeechRecognition || null
}

const VOZ_PREFERIDA = 'Microsoft Sabina - Spanish (Mexico)'

function vocesEspanol() {
  if (typeof window === 'undefined' || !window.speechSynthesis) return []
  return window.speechSynthesis
    .getVoices()
    .filter((voz) => voz.lang.toLowerCase().startsWith('es'))
    .map((voz) => ({ name: voz.name, lang: voz.lang }))
}

function etiquetaVoz(voz) {
  const nombre = voz.name.replace(/^Microsoft\s+/i, '').split(' - ')[0]
  if (voz.lang === 'es-MX') return `${nombre} · México`
  if (voz.lang === 'es-ES') return `${nombre} · España`
  return `${nombre} · ${voz.lang}`
}

function decirEnVoz(texto, nombreVoz) {
  if (typeof window === 'undefined' || !window.speechSynthesis || !texto) return
  window.speechSynthesis.cancel()
  const frase = new SpeechSynthesisUtterance(texto)
  const elegida = window.speechSynthesis
    .getVoices()
    .find((voz) => voz.name === nombreVoz)
  if (elegida) frase.voice = elegida
  frase.lang = elegida?.lang || 'es-MX'
  window.speechSynthesis.speak(frase)
}

async function pedirAlexa(texto, token, sesion, signal) {
  const respuesta = await fetch('/alexa-demo/api/v1/alexa/demo', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
    body: JSON.stringify({ texto, token: token || null, sesion }),
    signal,
  })
  if (!respuesta.ok) {
    throw new Error('La skill no pudo interpretar esa frase.')
  }
  return respuesta.json()
}

export default function AlexaPage() {
  const [sesionUsuario, setSesionUsuario] = useState(sesionGuardada)
  const [cuenta, setCuenta] = useState(() => (sesionGuardada() ? 'sesion' : 'token-ana'))
  const [texto, setTexto] = useState('')
  const [mensajes, setMensajes] = useState([])
  const [ocupada, setOcupada] = useState(false)
  const [escuchando, setEscuchando] = useState(false)
  const [voces, setVoces] = useState([])
  const [voz, setVoz] = useState(
    () => localStorage.getItem('udint_alexa_voz') || VOZ_PREFERIDA,
  )
  const [error, setError] = useState('')
  const sesionRef = useRef({})
  const reconocimientoRef = useRef(null)
  const listaRef = useRef(null)

  function tokenActivo(id = cuenta) {
    if (id === 'sesion') return sesionUsuario?.token || ''
    return id
  }

  useEffect(() => {
    function cargarVoces() {
      setVoces(vocesEspanol())
    }
    cargarVoces()
    window.speechSynthesis.onvoiceschanged = cargarVoces
    return () => {
      window.speechSynthesis.onvoiceschanged = null
    }
  }, [])

  const vozActiva = voces.some((item) => item.name === voz)
    ? voz
    : voces.find((item) => item.name.includes('Sabina'))?.name
      || voces.find((item) => item.lang === 'es-MX')?.name
      || voces[0]?.name
      || voz

  useEffect(() => {
    return () => {
      reconocimientoRef.current?.abort?.()
      window.speechSynthesis?.cancel()
    }
  }, [])

  useEffect(() => {
    function refrescar() {
      setSesionUsuario((prev) => {
        const actual = sesionGuardada()
        if (prev?.token === actual?.token && prev?.nombre === actual?.nombre) return prev
        return actual
      })
    }
    window.addEventListener('focus', refrescar)
    return () => window.removeEventListener('focus', refrescar)
  }, [])

  useEffect(() => {
    listaRef.current?.scrollTo({ top: listaRef.current.scrollHeight, behavior: 'smooth' })
  }, [mensajes, ocupada])

  useEffect(() => {
    const controller = new AbortController()
    let activo = true
    setMensajes([])
    sesionRef.current = {}
    setError('')
    setOcupada(true)
    pedirAlexa('hola', tokenActivo(cuenta), {}, controller.signal)
      .then((data) => {
        if (!activo) return
        sesionRef.current = data.terminar ? {} : data.sesion || {}
        setMensajes([
          { rol: 'usuario', texto: 'Alexa, abre UDINT' },
          { rol: 'alexa', texto: data.frase, vincular: Boolean(data.vincular) },
        ])
      })
      .catch((err) => {
        if (!activo || err.name === 'AbortError') return
        setError(
          'La skill no está escuchando. En la carpeta skill-alexa ejecuta: .\\.venv\\Scripts\\python.exe -m uvicorn app.main:app --port 8001',
        )
      })
      .finally(() => {
        if (activo) setOcupada(false)
      })
    return () => {
      activo = false
      controller.abort()
    }
  }, [cuenta, sesionUsuario])

  async function enviarFrase(frase, token) {
    setMensajes((prev) => [...prev, { rol: 'usuario', texto: frase }])
    setOcupada(true)
    try {
      const data = await pedirAlexa(frase, token, sesionRef.current)
      sesionRef.current = data.terminar ? {} : data.sesion || {}
      setMensajes((prev) => [
        ...prev,
        { rol: 'alexa', texto: data.frase, vincular: Boolean(data.vincular) },
      ])
      decirEnVoz(data.frase, vozActiva)
      setError('')
    } catch (err) {
      if (err.name === 'AbortError') return
      setError(
        'La skill no está escuchando. En la carpeta skill-alexa ejecuta: .\\.venv\\Scripts\\python.exe -m uvicorn app.main:app --port 8001',
      )
    } finally {
      setOcupada(false)
    }
  }

  function hablar() {
    const Reconocimiento = reconocimientoDeVoz()
    if (!Reconocimiento) {
      setError('Este navegador no transcribe la voz. Escribe la frase o abre la página en Chrome.')
      return
    }
    if (ocupada || escuchando) return
    setError('')
    window.speechSynthesis?.cancel()
    const rec = new Reconocimiento()
    reconocimientoRef.current = rec
    rec.lang = 'es-MX'
    rec.interimResults = false
    rec.continuous = false
    rec.onstart = () => setEscuchando(true)
    rec.onend = () => setEscuchando(false)
    rec.onerror = (event) => {
      setEscuchando(false)
      if (event.error === 'aborted') return
      if (event.error === 'not-allowed' || event.error === 'service-not-allowed') {
        setError('Permite el micrófono en la barra de direcciones y vuelve a pulsar Hablar.')
        return
      }
      if (event.error === 'no-speech') {
        setError('No escuché nada. Acércate al micrófono e inténtalo otra vez.')
        return
      }
      if (event.error === 'audio-capture') {
        setError('No encontré un micrófono en esta computadora.')
        return
      }
      if (event.error === 'network') {
        setError('Chrome no pudo transcribir la voz. Revisa la conexión o escribe la frase.')
        return
      }
      setError('No pude usar el micrófono. Puedes escribir la frase y pulsar Enviar.')
    }
    rec.onresult = (event) => {
      const dicho = event.results?.[0]?.[0]?.transcript?.trim()
      if (dicho) enviarFrase(dicho, tokenActivo())
    }
    try {
      rec.start()
    } catch {
      setEscuchando(false)
      setError('No pude abrir el micrófono. Puedes escribir la frase y pulsar Enviar.')
    }
  }

  function enviar(event) {
    event?.preventDefault()
    const frase = texto.trim()
    if (!frase || ocupada) return
    setTexto('')
    enviarFrase(frase, tokenActivo())
  }

  return (
    <div className="mx-auto flex min-h-[calc(100vh-57px)] max-w-3xl flex-col px-4 py-6 sm:px-6">
      <header className="mb-4 rounded-lg border border-slate-800 bg-slate-900 px-5 py-4">
        <p className="font-mono text-xs font-bold tracking-wider text-cyan-400">
          EQUIPO 11 · ENSAYO
        </p>
        <h1 className="mt-1 text-lg font-bold text-slate-100">Skill de Alexa</h1>
        <p className="mt-2 max-w-2xl text-sm leading-6 text-slate-400">
          Di la frase con Hablar y Alexa te contesta en voz. Si hay sesión, usa tu cuenta; si no, el caso de prueba 1042.
        </p>
        <div className="mt-4 flex flex-col gap-3 border-t border-slate-800 pt-4 sm:flex-row sm:flex-wrap sm:items-end">
        <label className="text-xs font-semibold uppercase tracking-wide text-slate-400 sm:min-w-56 sm:flex-1">
          Cuenta
          <select
            value={cuenta}
            onChange={(event) => setCuenta(event.target.value)}
            className="mt-1 block w-full rounded-md border border-slate-800 bg-slate-950 px-3 py-2 text-sm font-medium normal-case tracking-normal text-slate-100"
          >
            <option value="sesion" disabled={!sesionUsuario}>
              {sesionUsuario ? `${sesionUsuario.nombre} · tu sesión` : 'Tu sesión · entra en Login'}
            </option>
            {CUENTAS.map((opcion) => (
              <option key={opcion.etiqueta} value={opcion.id}>
                {opcion.etiqueta}
              </option>
            ))}
          </select>
        </label>
        <label className="text-xs font-semibold uppercase tracking-wide text-slate-400 sm:min-w-56 sm:flex-1">
          Voz
          <span className="mt-1 flex gap-2">
            <select
              value={vozActiva}
              onChange={(event) => {
                setVoz(event.target.value)
                localStorage.setItem('udint_alexa_voz', event.target.value)
              }}
              className="block min-w-0 flex-1 rounded-md border border-slate-800 bg-slate-950 px-3 py-2 text-sm font-medium normal-case tracking-normal text-slate-100"
            >
              {voces.length === 0 && <option value={vozActiva}>Sabina · México</option>}
              {voces.map((item) => (
                <option key={item.name} value={item.name}>
                  {etiquetaVoz(item)}
                </option>
              ))}
            </select>
            <button
              type="button"
              onClick={() => decirEnVoz('Hola. Esta es la voz con la que voy a responder.', vozActiva)}
              className="rounded-md border border-slate-800 px-3 py-2 text-xs font-semibold normal-case tracking-normal text-cyan-300 hover:border-cyan-700"
            >
              Probar
            </button>
          </span>
        </label>
        {!sesionUsuario && (
          <Link
            to="/login"
            className="inline-flex h-10 items-center justify-center whitespace-nowrap rounded-md bg-cyan-600 px-4 text-sm font-semibold text-white hover:bg-cyan-500"
          >
            Iniciar sesión
          </Link>
        )}
        </div>
      </header>

      <div
        ref={listaRef}
        className="flex min-h-80 flex-1 flex-col gap-3 overflow-y-auto rounded-lg border border-slate-800 bg-slate-900/60 p-4"
      >
        {mensajes.map((mensaje, indice) => (
          <article
            key={`${mensaje.rol}-${indice}`}
            className={`max-w-[85%] rounded-lg px-4 py-3 text-sm leading-relaxed ${
              mensaje.rol === 'usuario'
                ? 'ml-auto bg-cyan-600 text-white'
                : 'border border-slate-800 bg-slate-950 text-slate-100'
            }`}
          >
            <p className="mb-1 font-mono text-[10px] font-bold uppercase tracking-wider opacity-70">
              {mensaje.rol === 'usuario' ? 'Tú' : 'Alexa'}
            </p>
            <p>{mensaje.texto}</p>
            {mensaje.vincular && (
              <p className="mt-2 text-xs text-cyan-300">
                En el dispositivo, Alexa abriría la página para vincular la cuenta. La contraseña no se dicta.
              </p>
            )}
          </article>
        ))}
        {escuchando && (
          <p className="font-mono text-xs text-cyan-300">Escuchando… di la frase y haz una pausa.</p>
        )}
        {ocupada && !escuchando && (
          <p className="font-mono text-xs text-slate-500">Alexa está preparando la frase…</p>
        )}
      </div>

      {error && (
        <p className="mt-3 rounded-md border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-sm text-rose-300">
          {error}
        </p>
      )}

      <div className="mt-3 flex flex-wrap gap-2">
        {SUGERENCIAS.map((sugerencia) => (
          <button
            key={sugerencia}
            type="button"
            disabled={ocupada}
            onClick={() => enviarFrase(sugerencia, tokenActivo())}
            className="rounded-md border border-slate-800 bg-slate-900 px-3 py-1.5 text-xs text-slate-300 hover:border-cyan-700 hover:text-cyan-200 disabled:opacity-50"
          >
            {sugerencia}
          </button>
        ))}
      </div>

      <form onSubmit={enviar} className="mt-3 flex gap-2">
        <input
          value={texto}
          onChange={(event) => setTexto(event.target.value)}
          placeholder="o escríbela: consulta el caso 1042"
          className="min-w-0 flex-1 rounded-md border border-slate-800 bg-slate-950 px-3 py-2.5 text-sm text-slate-100 outline-none focus:border-cyan-600"
        />
        <button
          type="button"
          onClick={hablar}
          disabled={ocupada}
          className={`inline-flex items-center gap-2 rounded-md px-4 py-2 text-sm font-semibold text-white disabled:opacity-50 ${
            escuchando ? 'bg-rose-600 hover:bg-rose-500' : 'bg-cyan-600 hover:bg-cyan-500'
          }`}
        >
          <Mic className="h-4 w-4" />
          {escuchando ? 'Escuchando' : 'Hablar'}
        </button>
        <button
          type="submit"
          disabled={ocupada || !texto.trim()}
          className="inline-flex items-center gap-2 rounded-md border border-slate-700 bg-slate-900 px-4 py-2 text-sm font-semibold text-slate-100 hover:border-cyan-700 disabled:opacity-50"
        >
          <Send className="h-4 w-4" />
          Enviar
        </button>
      </form>
    </div>
  )
}

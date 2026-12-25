import { useEffect, useRef, useState, type FormEvent } from 'react'
import { MoonIcon, SunIcon } from 'lucide-react'
import { pedir, type Destino, type Opciones, type Respuesta, type Traza } from '@/api'
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { RadioGroup, RadioGroupItem } from '@/components/ui/radio-group'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Spinner } from '@/components/ui/spinner'
import { Busquedas, Fusion, Paso, Permisos, Resultado, TopK } from '@/pasos'

type Formulario = { consulta: string; usuario: string; destino: Destino; config: string; k: string }

function Problema({ mensaje }: { mensaje: string }) {
  return (
    <Alert variant="destructive">
      <AlertTitle>No se pudo completar</AlertTitle>
      <AlertDescription>{mensaje}</AlertDescription>
    </Alert>
  )
}

function BotonTema() {
  const [oscuro, setOscuro] = useState(() => document.documentElement.classList.contains('dark'))
  function cambiar() {
    document.documentElement.classList.toggle('dark', !oscuro)
    localStorage.setItem('tema', oscuro ? 'claro' : 'oscuro')
    setOscuro(!oscuro)
  }
  return (
    <Button variant="outline" size="icon" onClick={cambiar} aria-label={oscuro ? 'Usar tema claro' : 'Usar tema oscuro'}>
      {oscuro ? <SunIcon /> : <MoonIcon />}
    </Button>
  )
}

export default function App() {
  const [opciones, setOpciones] = useState<Opciones>()
  const [form, setForm] = useState<Formulario>({ consulta: '', usuario: '', destino: 'cliente', config: '', k: '' })
  const [traza, setTraza] = useState<Traza>()
  const [respuesta, setRespuesta] = useState<Respuesta>()
  const [cargando, setCargando] = useState<'buscar' | 'responder'>()
  const [error, setError] = useState<{ paso: 'buscar' | 'responder'; mensaje: string }>()
  const version = useRef(0)

  useEffect(() => {
    pedir<Opciones>('opciones')
      .then((o) => {
        setOpciones(o)
        setForm((f) => ({ ...f, usuario: o.usuarios[0].usuario, config: o.config_defecto, k: String(o.k_defecto) }))
      })
      .catch((e: Error) => setError({ paso: 'buscar', mensaje: e.message }))
  }, [])

  function descartar() {
    version.current += 1
    setTraza(undefined)
    setRespuesta(undefined)
    setError(undefined)
    setCargando(undefined)
  }

  function cambiar(cambio: Partial<Formulario>) {
    descartar()
    setForm((f) => ({ ...f, ...cambio }))
  }

  async function enviar<T>(paso: 'buscar' | 'responder', datos: Formulario, guardar: (resultado: T) => void) {
    const pedido = version.current
    setCargando(paso)
    setError(undefined)
    try {
      const resultado = await pedir<T>(paso, { ...datos, k: Number(datos.k), ...(paso === 'responder' && sede(datos.usuario)) })
      if (pedido === version.current) guardar(resultado)
    } catch (e) {
      if (pedido === version.current) setError({ paso, mensaje: (e as Error).message })
    }
    if (pedido === version.current) setCargando(undefined)
  }

  function sede(usuario: string) {
    const rol = opciones?.usuarios.find((u) => u.usuario === usuario)?.rol
    return rol?.startsWith('vendedora_') ? { sede: rol.replace('vendedora_', '') } : {}
  }

  function buscar(datos: Formulario) {
    descartar()
    setForm(datos)
    void enviar<Traza>('buscar', datos, setTraza)
  }

  function alEnviar(evento: FormEvent) {
    evento.preventDefault()
    buscar(form)
  }

  return (
    <main className="mx-auto max-w-5xl space-y-6 p-4 sm:p-8">
      <header className="flex items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold">Cómo funciona la búsqueda híbrida</h1>
          <p className="text-muted-foreground">
            Escribí una consulta y seguí el recorrido paso a paso. Buscar no llama al LLM.
          </p>
        </div>
        <BotonTema />
      </header>

      {!opciones && !error && <Spinner className="size-6" aria-label="Cargando" />}
      {!opciones && error && <Problema mensaje={error.mensaje} />}

      {opciones && (
        <>
          <Card>
            <CardContent>
              <form onSubmit={alEnviar} className="space-y-4">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-muted-foreground">Ejemplos:</span>
                  {opciones.ejemplos.map((ejemplo) => (
                    <Button
                      key={ejemplo}
                      type="button"
                      variant="secondary"
                      size="sm"
                      className="h-auto max-w-full py-1 text-left whitespace-normal"
                      onClick={() => buscar({ ...form, consulta: ejemplo })}
                    >
                      {ejemplo}
                    </Button>
                  ))}
                </div>
                <div className="space-y-2">
                  <Label htmlFor="consulta">Consulta</Label>
                  <Input
                    id="consulta"
                    value={form.consulta}
                    maxLength={1500}
                    required
                    minLength={3}
                    placeholder="Escribí como si fueras una clienta por WhatsApp"
                    onChange={(e) => cambiar({ consulta: e.target.value })}
                  />
                </div>
                <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                  <div className="space-y-2">
                    <Label htmlFor="usuario">Quién pregunta</Label>
                    <Select value={form.usuario} onValueChange={(usuario) => cambiar({ usuario })}>
                      <SelectTrigger id="usuario" className="w-full">
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent>
                        {opciones.usuarios.map((u) => (
                          <SelectItem key={u.usuario} value={u.usuario}>
                            {u.usuario}
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                  </div>
                  <fieldset className="space-y-2">
                    <legend className="mb-2 text-sm font-medium">Quién lee la respuesta</legend>
                    <RadioGroup
                      className="flex min-h-8 flex-wrap items-center gap-4"
                      value={form.destino}
                      onValueChange={(destino) => cambiar({ destino: destino as Destino })}
                    >
                      <Label>
                        <RadioGroupItem value="cliente" /> Clienta
                      </Label>
                      <Label>
                        <RadioGroupItem value="interno" /> Equipo interno
                      </Label>
                    </RadioGroup>
                  </fieldset>
                  <div className="space-y-2">
                    <Label htmlFor="config">Tamaño de fragmento</Label>
                    <Select value={form.config} onValueChange={(config) => cambiar({ config })}>
                      <SelectTrigger id="config" className="w-full">
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent>
                        {opciones.configs.map((c) => (
                          <SelectItem key={c.nombre} value={c.nombre}>
                            {c.nombre} ({c.tamano} caracteres)
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                  </div>
                  <div className="space-y-2">
                    <Label htmlFor="k">k (fragmentos al LLM)</Label>
                    <Input
                      id="k"
                      type="number"
                      min={1}
                      max={10}
                      required
                      value={form.k}
                      onChange={(e) => cambiar({ k: e.target.value })}
                    />
                  </div>
                </div>
                <p className="text-xs text-muted-foreground">
                  El selector de usuario reemplaza al login solo para enseñar: en un sistema real nadie elige quién es.
                </p>
                <Button type="submit" disabled={cargando === 'buscar'}>
                  {cargando === 'buscar' && <Spinner aria-label="Cargando" />}
                  Buscar
                </Button>
              </form>
            </CardContent>
          </Card>

          {error?.paso === 'buscar' && <Problema mensaje={error.mensaje} />}

          {traza && (
            <>
              <Permisos traza={traza} quien={form.usuario} esCliente={form.destino === 'cliente'} />
              <Busquedas traza={traza} />
              <Fusion traza={traza} rrfK={opciones.rrf_k} />
              <TopK traza={traza} />
              <Paso
                titulo="5. Respuesta"
                explicacion="El LLM redacta un borrador usando solo los fragmentos del top k. Puede tardar y puede costar plata."
              >
                <Button disabled={cargando === 'responder'} onClick={() => void enviar<Respuesta>('responder', form, setRespuesta)}>
                  {cargando === 'responder' && <Spinner aria-label="Cargando" />}
                  {cargando === 'responder' ? 'Generando...' : 'Generar respuesta'}
                </Button>
                {error?.paso === 'responder' && <Problema mensaje={error.mensaje} />}
                {respuesta && <Resultado respuesta={respuesta} />}
              </Paso>
            </>
          )}
        </>
      )}
    </main>
  )
}

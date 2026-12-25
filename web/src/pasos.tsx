import type { ReactNode } from 'react'
import type { Fragmento, Fusionado, Respuesta, Traza } from '@/api'
import { Accordion, AccordionContent, AccordionItem, AccordionTrigger } from '@/components/ui/accordion'
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'

function NombreFragmento({ fragmento }: { fragmento: { fragmento_id: string; seccion: string } }) {
  return (
    <div className="whitespace-normal">
      {fragmento.seccion}
      <div className="text-xs text-muted-foreground">{fragmento.fragmento_id.replaceAll('_', '_\u200b')}</div>
    </div>
  )
}

export function Paso({ titulo, explicacion, children }: { titulo: string; explicacion: string; children: ReactNode }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>
          <h2 className="text-lg">{titulo}</h2>
        </CardTitle>
        <CardDescription>{explicacion}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">{children}</CardContent>
    </Card>
  )
}

function Codigo({ children }: { children: string }) {
  return <pre className="rounded-lg bg-muted p-3 font-mono text-xs break-words whitespace-pre-wrap">{children}</pre>
}

function Tabla({ columnas, filas }: { columnas: string[]; filas: ReactNode[][] }) {
  if (!filas.length) return <p className="text-muted-foreground">Sin resultados.</p>
  return (
    <Table>
      <TableHeader>
        <TableRow>
          {columnas.map((c) => (
            <TableHead key={c}>{c}</TableHead>
          ))}
        </TableRow>
      </TableHeader>
      <TableBody>
        {filas.map((fila, i) => (
          <TableRow key={i}>
            {fila.map((celda, j) => (
              <TableCell key={j} className="tabular-nums">
                {celda}
              </TableCell>
            ))}
          </TableRow>
        ))}
      </TableBody>
    </Table>
  )
}

function Documentos({ titulo, nombres }: { titulo: string; nombres: string[] }) {
  return (
    <div className="space-y-2">
      <h3 className="font-medium">{titulo}</h3>
      <ul className="flex flex-wrap gap-2">
        {nombres.map((n) => (
          <li key={n}>
            <Badge variant="outline">{n}</Badge>
          </li>
        ))}
        {!nombres.length && <li className="text-muted-foreground">Ninguno</li>}
      </ul>
    </div>
  )
}

export function Permisos({ traza, quien, esCliente }: { traza: Traza; quien: string; esCliente: boolean }) {
  return (
    <Paso titulo="1. Permisos" explicacion="Antes de buscar, se decide qué documentos puede ver quien va a leer la respuesta.">
      {esCliente && (
        <Alert>
          <AlertTitle>La respuesta la lee una clienta</AlertTitle>
          <AlertDescription>
            La búsqueda corre como borrador.cliente pregunte quien pregunte (ahora pregunta {quien}).
          </AlertDescription>
        </Alert>
      )}
      <dl className="grid gap-4 sm:grid-cols-2">
        <div>
          <dt className="text-muted-foreground">Rol efectivo</dt>
          <dd className="text-xl font-semibold break-words">{traza.rol}</dd>
        </div>
        <div>
          <dt className="text-muted-foreground">Fragmentos visibles</dt>
          <dd className="text-xl font-semibold">
            {traza.visibles} de {traza.total}
          </dd>
        </div>
      </dl>
      <div className="space-y-2">
        <h3 className="font-medium">Filtro where de Chroma</h3>
        <Codigo>{JSON.stringify(traza.filtro)}</Codigo>
      </div>
      <div className="grid gap-4 sm:grid-cols-2">
        <Documentos titulo="Documentos visibles" nombres={traza.documentos_visibles} />
        <div className="space-y-2">
          <Documentos titulo="Documentos excluidos" nombres={traza.documentos_excluidos} />
          <p className="text-xs text-muted-foreground">
            Esta lista se muestra solo porque es una herramienta didáctica: en el sistema real no se revela.
          </p>
        </div>
      </div>
    </Paso>
  )
}

export function Busquedas({ traza }: { traza: Traza }) {
  return (
    <Paso
      titulo="2. Dos búsquedas en paralelo"
      explicacion="La misma consulta se busca por significado (A) y por palabras exactas (B), solo entre los fragmentos visibles."
    >
      <div className="grid gap-6 md:grid-cols-2">
        <div className="min-w-0 space-y-2">
          <h3 className="font-medium">A. Vectorial</h3>
          <p className="text-muted-foreground">Similitud coseno entre embeddings: más alto es más parecido.</p>
          <Tabla
            columnas={['Puesto', 'Fragmento', 'Similitud']}
            filas={traza.vectorial.map((f) => [f.puesto, <NombreFragmento key="fragmento" fragmento={f} />, f.similitud.toFixed(3)])}
          />
        </div>
        <div className="min-w-0 space-y-2">
          <h3 className="font-medium">B. BM25</h3>
          <p className="text-muted-foreground">
            Puntaje por coincidencia de palabras, en otra escala que A. Términos usados:{' '}
            {traza.terminos_bm25.join(', ') || 'ninguno'}.
          </p>
          <Tabla
            columnas={['Puesto', 'Fragmento', 'Puntaje BM25']}
            filas={traza.bm25.map((f) => [f.puesto, <NombreFragmento key="fragmento" fragmento={f} />, f.puntaje_bm25.toFixed(3)])}
          />
        </div>
      </div>
    </Paso>
  )
}

function origen(f: Fusionado) {
  if (f.puesto_vectorial && f.puesto_bm25) return 'A y B'
  return f.puesto_vectorial ? 'solo A' : 'solo B'
}

export function Fusion({ traza, rrfK }: { traza: Traza; rrfK: number }) {
  const [primero] = traza.rrf
  const termino = (puesto: number | null) => (puesto ? `1/(${rrfK} + ${puesto})` : '0')
  const aporte = (puesto: number | null, valor: number) =>
    puesto ? (
      <>
        {puesto}º<div className="text-xs text-muted-foreground">{valor.toFixed(5)}</div>
      </>
    ) : (
      '-'
    )
  const cuantos = (cual: string) => traza.rrf.filter((f) => origen(f) === cual).length
  return (
    <Paso
      titulo="3. Fusión RRF"
      explicacion={`Se combinan los puestos, no los puntajes: cada búsqueda aporta 1/(${rrfK} + puesto) y se suman.`}
    >
      {primero ? (
        <>
          <div className="space-y-2">
            <h3 className="font-medium">Cuenta del primer puesto, {primero.fragmento_id}</h3>
            <Codigo>
              {`${termino(primero.puesto_vectorial)} + ${termino(primero.puesto_bm25)}\n= ${primero.aporte_vectorial.toFixed(5)} + ${primero.aporte_bm25.toFixed(5)}\n= ${primero.puntaje.toFixed(5)}`}
            </Codigo>
          </div>
          <p>
            Encontrados por las dos búsquedas: <strong>{cuantos('A y B')}</strong>. Solo por A:{' '}
            <strong>{cuantos('solo A')}</strong>. Solo por B: <strong>{cuantos('solo B')}</strong>.
          </p>
          <p className="text-muted-foreground">En A y B se ve el puesto en cada búsqueda y, debajo, su aporte.</p>
          <Tabla
            columnas={['#', 'Fragmento', 'A', 'B', 'Suma']}
            filas={traza.rrf.map((f) => [
              f.puesto,
              <div key="fragmento" className="space-y-1">
                <NombreFragmento fragmento={f} />
                <Badge variant={origen(f) === 'A y B' ? 'default' : 'outline'}>{origen(f)}</Badge>
              </div>,
              aporte(f.puesto_vectorial, f.aporte_vectorial),
              aporte(f.puesto_bm25, f.aporte_bm25),
              f.puntaje.toFixed(5),
            ])}
          />
        </>
      ) : (
        <p className="text-muted-foreground">No hay candidatos para fusionar.</p>
      )}
    </Paso>
  )
}

function Texto({ fragmento }: { fragmento: Fragmento }) {
  return (
    <>
      <p className="text-muted-foreground">
        Documento {fragmento.documento}, sección {fragmento.seccion}
      </p>
      <p className="mt-2 break-words whitespace-pre-wrap">{fragmento.texto}</p>
    </>
  )
}

export function TopK({ traza }: { traza: Traza }) {
  const adentro = traza.rrf.slice(0, traza.k)
  const afuera = traza.rrf.slice(traza.k)
  return (
    <Paso titulo={`4. Top ${traza.k}`} explicacion={`Solo los ${traza.k} primeros de la fusión viajan al LLM como contexto.`}>
      {!adentro.length && <p className="text-muted-foreground">Ningún fragmento llega al LLM.</p>}
      <ol className="space-y-3">
        {adentro.map((f) => (
          <li key={f.fragmento_id} className="rounded-lg border p-3">
            <h3 className="font-medium break-words">
              {f.puesto}. {f.fragmento_id}
            </h3>
            <Texto fragmento={f} />
          </li>
        ))}
      </ol>
      {adentro.length > 0 && (
        <>
          <p className="border-t-2 border-dashed border-destructive pt-2 font-medium text-destructive">
            ✂ Corte en k = {traza.k}.{' '}
            {afuera.length ? 'De acá para abajo no llega al LLM.' : 'No quedó ningún candidato afuera.'}
          </p>
          <Accordion type="multiple">
            {afuera.map((f) => (
              <AccordionItem key={f.fragmento_id} value={f.fragmento_id}>
                <AccordionTrigger className="text-muted-foreground">
                  {f.puesto}. {f.fragmento_id} - {f.seccion} (afuera)
                </AccordionTrigger>
                <AccordionContent>
                  <Texto fragmento={f} />
                </AccordionContent>
              </AccordionItem>
            ))}
          </Accordion>
        </>
      )}
    </Paso>
  )
}

export function Resultado({ respuesta }: { respuesta: Respuesta }) {
  const { salida, tokens } = respuesta
  const metricas = [
    ['Tokens de entrada', tokens.tokens_entrada],
    ['Tokens de salida', tokens.tokens_salida],
    ['Costo estimado (USD)', respuesta.costo_usd.toFixed(6)],
    ['Latencia', `${(respuesta.latencia_ms / 1000).toFixed(1)} s`],
  ]
  return (
    <div className="space-y-4" aria-live="polite">
      {!respuesta.ok && (
        <Alert variant="destructive">
          <AlertTitle>El modelo contestó, pero la respuesta no cumplió el formato esperado.</AlertTitle>
          <AlertDescription>{JSON.stringify(respuesta.error?.campos_fallidos)}</AlertDescription>
        </Alert>
      )}
      <Alert variant={salida.requiere_humano ? 'destructive' : 'default'}>
        <AlertTitle>Requiere humano: {salida.requiere_humano ? 'sí' : 'no'}</AlertTitle>
        {salida.requiere_humano && <AlertDescription>El borrador se reemplaza por un mensaje neutro.</AlertDescription>}
      </Alert>
      <div className="rounded-lg border p-3">
        <h3 className="font-medium">Borrador (la vendedora lo aprueba antes de enviarlo)</h3>
        <p className="mt-2 break-words whitespace-pre-wrap">{salida.borrador_respuesta}</p>
      </div>
      <Documentos titulo="Fuentes" nombres={salida.fuentes} />
      <dl className="grid grid-cols-2 gap-4 sm:grid-cols-4">
        {metricas.map(([nombre, valor]) => (
          <div key={nombre}>
            <dt className="text-muted-foreground">{nombre}</dt>
            <dd className="text-xl font-semibold tabular-nums">{valor}</dd>
          </div>
        ))}
      </dl>
      <p className="text-xs text-muted-foreground">
        El costo usa las tarifas de motor.py. Con un modelo local en Ollama no se paga nada.
      </p>
      <Accordion type="single" collapsible>
        <AccordionItem value="prompt">
          <AccordionTrigger>Prompt exacto enviado</AccordionTrigger>
          <AccordionContent>
            {respuesta.prompt ? (
              <Codigo>{respuesta.prompt}</Codigo>
            ) : (
              <p>No se llamó al modelo porque no había fragmentos.</p>
            )}
          </AccordionContent>
        </AccordionItem>
      </Accordion>
    </div>
  )
}

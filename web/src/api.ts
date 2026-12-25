export type Destino = 'cliente' | 'interno'

export type Opciones = {
  usuarios: { usuario: string; rol: string }[]
  configs: { nombre: string; tamano: number }[]
  config_defecto: string
  k_defecto: number
  rrf_k: number
  ejemplos: string[]
}

export type Fragmento = { puesto: number; fragmento_id: string; documento: string; seccion: string; texto: string }

export type Fusionado = Fragmento & {
  puesto_vectorial: number | null
  puesto_bm25: number | null
  aporte_vectorial: number
  aporte_bm25: number
  puntaje: number
}

export type Traza = {
  usuario: string
  rol: string
  filtro: Record<string, boolean>
  k: number
  total: number
  visibles: number
  documentos_visibles: string[]
  documentos_excluidos: string[]
  vectorial: (Fragmento & { similitud: number })[]
  bm25: (Fragmento & { puntaje_bm25: number })[]
  terminos_bm25: string[]
  rrf: Fusionado[]
}

export type Respuesta = {
  ok: boolean
  salida: { borrador_respuesta: string; fuentes: string[]; requiere_humano: boolean }
  error?: { tipo: string; campos_fallidos?: unknown }
  tokens: { tokens_entrada: number; tokens_salida: number }
  costo_usd: number
  latencia_ms: number
  prompt: string | null
}

export async function pedir<T>(ruta: string, cuerpo?: object): Promise<T> {
  const respuesta = await fetch(`/api/${ruta}`, cuerpo && {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(cuerpo),
  }).catch(() => null)
  const datos = await respuesta?.json().catch(() => null)
  if (!respuesta?.ok || !datos) {
    throw new Error(datos?.detail ?? 'No pude comunicarme con la API. Revisá que uvicorn esté corriendo.')
  }
  return datos
}

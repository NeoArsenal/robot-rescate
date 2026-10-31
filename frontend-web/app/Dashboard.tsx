/* eslint-disable @next/next/no-img-element */
'use client';
import { useState, useEffect, useCallback, useRef } from 'react';

/* ============================================================================
 * TIPOS
 * ============================================================================ */
interface Sensores {
  temp: number;
  hum: number;
  gas: number;
  dist: number;
}

interface DatosRadar {
  angulo_actual: number;
  mapa: Record<string, number>;
}

interface VictimaDetalle {
  id: number;
  estado: string;
  rpm: number;
  mov: number;
  critica: boolean;
}

interface Biomarcadores {
  estado_victima: string;
  indice_movimiento: number;
  frecuencia_respiratoria_rpm: number;
  signos_vitales_detectados: boolean;
  confianza_deteccion: number;
  total_victimas?: number;
  victima_critica_id?: number | null;
  victimas_detalle?: VictimaDetalle[];
}

interface TriajeInfo {
  indice_riesgo: number;
  riesgo_gas_pct: number;
  riesgo_termico_pct: number;
  confinamiento_pct: number;
  indice_calor_c: number;
  area_libre_m2: number;
  vector_escape_deg: number;
  ventana_supervivencia_min: number;
  nivel_triaje: 'VERDE' | 'AMARILLO' | 'ROJO' | 'CRÍTICO';
  color_triaje: string;
  recomendacion: string;
}

type Escenario = 'normal' | 'fuga_gas' | 'colapso_critico';

const API = 'http://127.0.0.1:5000';
const ANGULOS_BARRIDO = [30, 45, 60, 75, 90, 105, 120, 135, 150];
const HISTORIAL_MAX = 60; // ~21 s de muestras a 350 ms

/* Paleta de estado (sobria, sin neón) */
const COLOR_NIVEL: Record<TriajeInfo['nivel_triaje'], { bg: string; fg: string; line: string }> = {
  VERDE: { bg: '#1f3a2b', fg: '#7fc79a', line: '#3f7a57' },
  AMARILLO: { bg: '#3d3218', fg: '#e8c25a', line: '#8a7230' },
  ROJO: { bg: '#43251a', fg: '#ef8d5c', line: '#9a4f2e' },
  'CRÍTICO': { bg: '#4a1c1f', fg: '#ff7a7a', line: '#b53a40' },
};

/* ============================================================================
 * COMPONENTE PRINCIPAL
 * ============================================================================ */
export default function Dashboard() {
  const [modo, setModo] = useState<'manual' | 'ia'>('manual');
  const [escenario, setEscenario] = useState<Escenario>('normal');
  const [arduinoConectado, setArduinoConectado] = useState(false);
  const [puertoSerial, setPuertoSerial] = useState<string>('—');
  const [backendOnline, setBackendOnline] = useState(false);
  const [reloj, setReloj] = useState(() => new Date().toLocaleTimeString('es-PE', { hour12: false }));

  const [sensores, setSensores] = useState<Sensores>({ temp: 0, hum: 0, gas: 0, dist: 0 });
  const [radar, setRadar] = useState<DatosRadar>({
    angulo_actual: 90,
    mapa: Object.fromEntries(ANGULOS_BARRIDO.map(a => [String(a), 150])),
  });
  const [biomarcadores, setBiomarcadores] = useState<Biomarcadores>({
    estado_victima: 'SIN VÍCTIMA EN CAMPO VISUAL',
    indice_movimiento: 0,
    frecuencia_respiratoria_rpm: 0,
    signos_vitales_detectados: false,
    confianza_deteccion: 0,
    victimas_detalle: [],
  });
  const [triaje, setTriaje] = useState<TriajeInfo>({
    indice_riesgo: 0,
    riesgo_gas_pct: 0,
    riesgo_termico_pct: 0,
    confinamiento_pct: 0,
    indice_calor_c: 0,
    area_libre_m2: 0,
    vector_escape_deg: 90,
    ventana_supervivencia_min: 0,
    nivel_triaje: 'VERDE',
    color_triaje: 'emerald',
    recomendacion: 'Esperando telemetría del robot…',
  });
  const [caras, setCaras] = useState(0);
  const [logs, setLogs] = useState<{ t: string; msg: string }[]>([]);

  // Historiales reales para las mini-gráficas
  const [hist, setHist] = useState<{ gas: number[]; temp: number[]; dist: number[]; mov: number[]; itra: number[] }>({
    gas: [], temp: [], dist: [], mov: [], itra: [],
  });

  const consolaRef = useRef<HTMLDivElement>(null);

  // Reloj
  useEffect(() => {
    const id = setInterval(() => setReloj(new Date().toLocaleTimeString('es-PE', { hour12: false })), 1000);
    return () => clearInterval(id);
  }, []);

  // Polling de telemetría
  useEffect(() => {
    const id = setInterval(async () => {
      try {
        const res = await fetch(`${API}/api/estado`);
        const data = await res.json();

        setBackendOnline(true);
        setSensores(data.sensores);
        setCaras(data.caras);
        setArduinoConectado(Boolean(data.arduino_conectado));
        if (data.puerto_serial) setPuertoSerial(data.puerto_serial);
        if (data.modo) setModo(data.modo);
        if (data.escenario_simulacion) setEscenario(data.escenario_simulacion);
        if (data.radar) setRadar(data.radar);
        if (data.biomarcadores) setBiomarcadores(data.biomarcadores);
        if (data.triaje) setTriaje(data.triaje);

        setHist(h => {
          const push = (arr: number[], v: number) => [...arr, v].slice(-HISTORIAL_MAX);
          return {
            gas: push(h.gas, data.sensores?.gas ?? 0),
            temp: push(h.temp, data.sensores?.temp ?? 0),
            dist: push(h.dist, data.sensores?.dist ?? 0),
            mov: push(h.mov, data.biomarcadores?.indice_movimiento ?? 0),
            itra: push(h.itra, data.triaje?.indice_riesgo ?? 0),
          };
        });

        if (data.log) {
          setLogs(prev => {
            if (prev.length && prev[prev.length - 1].msg === data.log) return prev;
            const t = new Date().toLocaleTimeString('es-PE', { hour12: false });
            return [...prev, { t, msg: data.log }].slice(-40);
          });
        }
      } catch {
        setBackendOnline(false);
      }
    }, 350);
    return () => clearInterval(id);
  }, []);

  useEffect(() => {
    if (consolaRef.current) consolaRef.current.scrollTop = consolaRef.current.scrollHeight;
  }, [logs]);

  const enviarComando = useCallback(async (cmd: string) => {
    const siempre = ['ia', 'manual', 'P', 'S'];
    if (modo !== 'manual' && !siempre.includes(cmd) && !cmd.startsWith('sim_')) return;
    try {
      await fetch(`${API}/api/comando/${cmd}`);
    } catch (e) {
      console.error('Error enviando comando:', e);
    }
  }, [modo]);

  // Teclado WASD
  useEffect(() => {
    if (modo !== 'manual') return;
    const map: Record<string, string> = { w: 'W', s: 'B', a: 'L', d: 'R' };
    const down = (e: KeyboardEvent) => { const c = map[e.key.toLowerCase()]; if (c) enviarComando(c); };
    const up = (e: KeyboardEvent) => { if (map[e.key.toLowerCase()]) enviarComando('S'); };
    window.addEventListener('keydown', down);
    window.addEventListener('keyup', up);
    return () => {
      window.removeEventListener('keydown', down);
      window.removeEventListener('keyup', up);
    };
  }, [modo, enviarComando]);

  const cambiarModo = async (m: 'manual' | 'ia') => { await enviarComando(m); setModo(m); };
  const cambiarEscenario = async (e: Escenario) => { await enviarComando(`sim_${e}`); setEscenario(e); };

  const nivel = COLOR_NIVEL[triaje.nivel_triaje] ?? COLOR_NIVEL.VERDE;
  const victimas = biomarcadores.victimas_detalle ?? [];

  return (
    <main className="min-h-screen bg-[#121314] text-[#e6e4df] p-3 md:p-5">
      <div className="max-w-[1500px] mx-auto space-y-3">

        {/* ── BARRA SUPERIOR ───────────────────────────────────────────── */}
        <header className="flex flex-col lg:flex-row lg:items-end justify-between gap-3 pb-3 border-b border-[#2a2c2f]">
          <div className="flex items-end gap-4">
            <LogoRobot />
            <div>
              <h1 className="text-[22px] leading-none font-semibold tracking-tight">
                Rescate-01
                <span className="ml-2 text-[13px] font-normal text-[#8a8780]">estación de operador</span>
              </h1>
              <p className="text-[12px] text-[#8a8780] mt-1">
                Exploración de espacios confinados · barrido acústico · triaje preliminar
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2 text-[12px]">
            <Estado ok={backendOnline} label="Servidor" valor={backendOnline ? ':5000' : 'sin enlace'} />
            <Estado
              ok={arduinoConectado}
              warn={!arduinoConectado}
              label="Arduino"
              valor={arduinoConectado ? puertoSerial : 'simulado'}
            />
            <div className="px-2.5 py-1 border border-[#2a2c2f] rounded-sm font-mono tnum text-[#cfccc5]">
              {reloj}
            </div>
          </div>
        </header>

        {/* ── FRANJA DE TRIAJE ─────────────────────────────────────────── */}
        <section
          className="grid grid-cols-1 lg:grid-cols-12 border rounded-sm overflow-hidden"
          style={{ borderColor: nivel.line, background: '#17181a' }}
        >
          <div
            className="lg:col-span-2 px-4 py-3 flex flex-col justify-center"
            style={{ background: nivel.bg, color: nivel.fg }}
          >
            <span className="text-[11px] uppercase tracking-[0.12em] opacity-80">Triaje START</span>
            <span className={`text-[28px] font-bold leading-tight ${triaje.nivel_triaje === 'CRÍTICO' ? 'animate-pulse' : ''}`}>
              {triaje.nivel_triaje}
            </span>
          </div>

          <div className="lg:col-span-4 px-4 py-3 border-t lg:border-t-0 lg:border-l border-[#2a2c2f]">
            <span className="text-[11px] uppercase tracking-[0.12em] text-[#8a8780]">Recomendación</span>
            <p className="text-[14px] font-medium leading-snug mt-0.5">{triaje.recomendacion}</p>
            <p className="text-[12px] text-[#8a8780] mt-1">
              {caras > 0 ? `${caras} persona(s) en cámara · ${biomarcadores.estado_victima}` : 'Nadie en el campo visual.'}
            </p>
          </div>

          <div className="lg:col-span-3 px-4 py-3 border-t lg:border-t-0 lg:border-l border-[#2a2c2f]">
            <div className="flex items-baseline justify-between">
              <span className="text-[11px] uppercase tracking-[0.12em] text-[#8a8780]">Índice de riesgo (ITRA)</span>
              <span className="font-mono tnum text-[20px] font-semibold">{triaje.indice_riesgo.toFixed(1)}</span>
            </div>
            {/* Barra apilada: aporte ponderado de cada componente */}
            <BarraComponentes
              partes={[
                { label: 'Gas', valor: triaje.riesgo_gas_pct * 0.55, color: '#c9773a' },
                { label: 'Térmico', valor: triaje.riesgo_termico_pct * 0.25, color: '#b9a046' },
                { label: 'Confinamiento', valor: triaje.confinamiento_pct * 0.2, color: '#6f8796' },
              ]}
            />
            <Sparkline datos={hist.itra} max={100} color={nivel.fg} alto={22} />
          </div>

          <div className="lg:col-span-3 grid grid-cols-3 border-t lg:border-t-0 lg:border-l border-[#2a2c2f]">
            <Dato titulo="Aire respirable" valor={`${triaje.ventana_supervivencia_min}`} unidad="min" />
            <Dato titulo="Área libre" valor={triaje.area_libre_m2.toFixed(2)} unidad="m²" borde />
            <Dato titulo="Ruta libre" valor={`${triaje.vector_escape_deg}`} unidad="°" borde />
          </div>
        </section>

        {/* ── CUERPO ───────────────────────────────────────────────────── */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-3">

          {/* Columna izquierda */}
          <div className="lg:col-span-7 space-y-3">
            <Panel
              n="01"
              titulo="Cámara"
              icono={<IcoCamara />}
              extra={
                <span className="text-[12px] text-[#8a8780]">
                  modo <b className="text-[#e6e4df] font-medium">{modo === 'ia' ? 'autónomo' : 'manual'}</b>
                </span>
              }
            >
              <div className="relative bg-black aspect-video border border-[#2a2c2f]">
                <img src={`${API}/video_feed`} alt="Video del robot" className="w-full h-full object-cover" />
                {!backendOnline && (
                  <div className="absolute inset-0 flex items-center justify-center text-[13px] text-[#8a8780] bg-black/80">
                    Sin señal de video — inicia <code className="mx-1 font-mono text-[#e8a33d]">python backend-python/main.py</code>
                  </div>
                )}
              </div>

              {/* Tabla de personas detectadas */}
              <div className="mt-2 border border-[#2a2c2f]">
                <div className="grid grid-cols-12 text-[11px] uppercase tracking-wider text-[#8a8780] bg-[#17181a] px-3 py-1.5">
                  <span className="col-span-1">#</span>
                  <span className="col-span-6">Estado observado</span>
                  <span className="col-span-2 text-right">Resp.</span>
                  <span className="col-span-3 text-right">Movimiento</span>
                </div>
                {victimas.length === 0 ? (
                  <div className="px-3 py-2.5 text-[13px] text-[#8a8780]">Sin detecciones.</div>
                ) : (
                  victimas.map(v => (
                    <div
                      key={v.id}
                      className="grid grid-cols-12 items-center px-3 py-2 text-[13px] border-t border-[#2a2c2f]"
                      style={v.critica && victimas.length > 1 ? { background: '#2b1a1a' } : undefined}
                    >
                      <span className="col-span-1 font-mono">{v.id}</span>
                      <span className="col-span-6 truncate">
                        {v.critica && victimas.length > 1 && (
                          <span className="mr-2 text-[10px] px-1.5 py-px rounded-sm bg-[#b53a40] text-white align-middle">
                            PRIORIDAD
                          </span>
                        )}
                        {v.estado.toLowerCase()}
                      </span>
                      <span className="col-span-2 text-right font-mono tnum">~{v.rpm}/min</span>
                      <span className="col-span-3 flex items-center justify-end gap-2">
                        <span className="w-16 h-1.5 bg-[#2a2c2f]">
                          <span className="block h-full bg-[#e8a33d]" style={{ width: `${Math.min(100, v.mov)}%` }} />
                        </span>
                        <span className="font-mono tnum w-12 text-right">{v.mov.toFixed(1)}%</span>
                      </span>
                    </div>
                  ))
                )}
              </div>
              <p className="mt-1.5 text-[11px] text-[#6f6c66]">
                Resp. y movimiento se estiman por variación de píxeles en la zona del tórax; son valores orientativos, no diagnósticos médicos.
              </p>
            </Panel>

            <Panel n="02" titulo="Control de movimiento" icono={<IcoVolante />}>
              <div className="flex flex-col md:flex-row gap-5 md:items-center justify-between">
                <div className="space-y-3">
                  <div className="inline-flex border border-[#2a2c2f] rounded-sm overflow-hidden text-[13px]">
                    <Segmento activo={modo === 'manual'} onClick={() => cambiarModo('manual')}>Manual</Segmento>
                    <Segmento activo={modo === 'ia'} onClick={() => cambiarModo('ia')}>Autónomo</Segmento>
                  </div>
                  <p className="text-[12px] text-[#8a8780] max-w-sm leading-relaxed">
                    Teclas <Kbd>W</Kbd><Kbd>A</Kbd><Kbd>S</Kbd><Kbd>D</Kbd> o los botones. El Arduino frena solo si
                    detecta un obstáculo a menos de 18 cm al frente.
                  </p>
                  <button
                    onClick={() => enviarComando('S')}
                    className="flex items-center gap-2 px-3.5 py-2 bg-[#8f2a2f] hover:bg-[#a83238] active:translate-y-px text-white text-[13px] font-semibold rounded-sm border border-[#c2474d]"
                  >
                    <IcoStop /> Parada de emergencia
                  </button>
                </div>

                <div className={`grid grid-cols-3 gap-1.5 w-[168px] shrink-0 ${modo !== 'manual' ? 'opacity-30 pointer-events-none' : ''}`}>
                  <span />
                  <Flecha rot={0} cmd="W" enviar={enviarComando} />
                  <span />
                  <Flecha rot={-90} cmd="L" enviar={enviarComando} />
                  <Flecha rot={180} cmd="B" enviar={enviarComando} />
                  <Flecha rot={90} cmd="R" enviar={enviarComando} />
                </div>
              </div>
            </Panel>
          </div>

          {/* Columna derecha */}
          <div className="lg:col-span-5 space-y-3">
            <Panel
              n="03"
              titulo="Sonar de barrido"
              icono={<IcoSonar />}
              extra={
                <button
                  onClick={() => enviarComando('P')}
                  className="flex items-center gap-1.5 text-[12px] px-2 py-0.5 border border-[#2a2c2f] hover:border-[#4a4c50] rounded-sm text-[#cfccc5]"
                >
                  <IcoPausa /> pausar / reanudar
                </button>
              }
            >
              <RadarSonar radar={radar} vectorEscape={triaje.vector_escape_deg} />
              <div className="grid grid-cols-3 text-[12px] mt-2 border-t border-[#2a2c2f] pt-2 text-[#8a8780]">
                <span>servo <b className="font-mono tnum text-[#e6e4df] font-medium">{radar.angulo_actual}°</b></span>
                <span className="text-center">ruta <b className="font-mono tnum text-[#e8a33d] font-medium">{triaje.vector_escape_deg}°</b></span>
                <span className="text-right">área <b className="font-mono tnum text-[#e6e4df] font-medium">{triaje.area_libre_m2.toFixed(2)} m²</b></span>
              </div>
            </Panel>

            <Panel n="04" titulo="Sensores" icono={<IcoSensor />}>
              <div className="divide-y divide-[#2a2c2f]">
                <FilaSensor
                  icono={<IcoTermometro />}
                  nombre="Temperatura"
                  fuente="DHT22 · D4"
                  valor={sensores.temp.toFixed(1)}
                  unidad="°C"
                  hist={hist.temp}
                  max={50}
                  alerta={sensores.temp >= 36}
                />
                <FilaSensor
                  icono={<IcoGota />}
                  nombre="Humedad"
                  fuente="DHT22 · D4"
                  valor={sensores.hum.toFixed(0)}
                  unidad="%"
                  hist={[]}
                  max={100}
                />
                <FilaSensor
                  icono={<IcoGas />}
                  nombre="Gas / humo"
                  fuente="MQ-2 · A0 (lectura ADC)"
                  valor={String(sensores.gas)}
                  unidad="/1023"
                  hist={hist.gas}
                  max={1023}
                  alerta={sensores.gas > 500}
                />
                <FilaSensor
                  icono={<IcoRegla />}
                  nombre="Distancia frontal"
                  fuente="HC-SR04 · D5/D6"
                  valor={String(sensores.dist)}
                  unidad="cm"
                  hist={hist.dist}
                  max={200}
                  alerta={sensores.dist > 0 && sensores.dist < 30}
                />
              </div>
            </Panel>

            <Panel
              n="05"
              titulo="Registro"
              icono={<IcoLista />}
              extra={
                <div className="flex items-center gap-1 text-[11px]">
                  <span className="text-[#6f6c66] mr-1">simular:</span>
                  {([
                    ['normal', 'normal'],
                    ['fuga_gas', 'fuga'],
                    ['colapso_critico', 'colapso'],
                  ] as [Escenario, string][]).map(([k, l]) => (
                    <button
                      key={k}
                      onClick={() => cambiarEscenario(k)}
                      className={`px-1.5 py-px rounded-sm border ${
                        escenario === k ? 'border-[#e8a33d] text-[#e8a33d]' : 'border-[#2a2c2f] text-[#8a8780] hover:text-[#e6e4df]'
                      }`}
                    >
                      {l}
                    </button>
                  ))}
                </div>
              }
            >
              <div ref={consolaRef} className="h-40 overflow-y-auto font-mono text-[12px] leading-relaxed bg-[#0f1011] border border-[#2a2c2f] p-2">
                {logs.length === 0 ? (
                  <span className="text-[#6f6c66]">sin eventos todavía</span>
                ) : (
                  logs.map((l, i) => (
                    <div key={i} className="flex gap-2">
                      <span className="text-[#6f6c66] tnum shrink-0">{l.t}</span>
                      <span className="text-[#cfccc5]">{l.msg}</span>
                    </div>
                  ))
                )}
              </div>
              {!arduinoConectado && (
                <p className="mt-1.5 text-[11px] text-[#6f6c66]">
                  Los botones de simulación solo afectan al modo simulado (sin Arduino conectado).
                </p>
              )}
            </Panel>
          </div>
        </div>
      </div>
    </main>
  );
}

/* ============================================================================
 * PIEZAS DE INTERFAZ
 * ============================================================================ */
function Panel({ n, titulo, icono, extra, children }: {
  n: string; titulo: string; icono: React.ReactNode; extra?: React.ReactNode; children: React.ReactNode;
}) {
  return (
    <section className="bg-[#1a1b1d] border border-[#2a2c2f] rounded-sm">
      <div className="flex items-center justify-between px-3 py-2 border-b border-[#2a2c2f]">
        <div className="flex items-center gap-2 text-[13px]">
          <span className="font-mono text-[11px] text-[#e8a33d]">{n}</span>
          <span className="text-[#8a8780]">{icono}</span>
          <h2 className="font-medium">{titulo}</h2>
        </div>
        {extra}
      </div>
      <div className="p-3">{children}</div>
    </section>
  );
}

function Estado({ ok, warn, label, valor }: { ok: boolean; warn?: boolean; label: string; valor: string }) {
  const color = ok ? '#7fc79a' : warn ? '#e8c25a' : '#ff7a7a';
  return (
    <div className="flex items-center gap-2 px-2.5 py-1 border border-[#2a2c2f] rounded-sm">
      <span className="w-1.5 h-1.5 rounded-full" style={{ background: color }} />
      <span className="text-[#8a8780]">{label}</span>
      <span className="font-mono">{valor}</span>
    </div>
  );
}

function Dato({ titulo, valor, unidad, borde }: { titulo: string; valor: string; unidad: string; borde?: boolean }) {
  return (
    <div className={`px-3 py-3 flex flex-col justify-center ${borde ? 'border-l border-[#2a2c2f]' : ''}`}>
      <span className="text-[11px] text-[#8a8780] leading-tight">{titulo}</span>
      <span className="mt-1">
        <span className="font-mono tnum text-[22px] font-semibold">{valor}</span>
        <span className="text-[12px] text-[#8a8780] ml-1">{unidad}</span>
      </span>
    </div>
  );
}

function BarraComponentes({ partes }: { partes: { label: string; valor: number; color: string }[] }) {
  return (
    <div className="mt-1.5">
      <div className="flex h-2 bg-[#2a2c2f] overflow-hidden">
        {partes.map(p => (
          <span key={p.label} style={{ width: `${Math.max(0, p.valor)}%`, background: p.color }} />
        ))}
      </div>
      <div className="flex gap-3 mt-1 text-[11px] text-[#8a8780]">
        {partes.map(p => (
          <span key={p.label} className="flex items-center gap-1">
            <span className="w-2 h-2" style={{ background: p.color }} />
            {p.label} <span className="font-mono tnum text-[#cfccc5]">{p.valor.toFixed(0)}</span>
          </span>
        ))}
      </div>
    </div>
  );
}

function Sparkline({ datos, max, color, alto = 26 }: { datos: number[]; max: number; color: string; alto?: number }) {
  const ancho = 200;
  if (datos.length < 2) return <div style={{ height: alto }} className="mt-1.5" />;
  const paso = ancho / (HISTORIAL_MAX - 1);
  const offset = (HISTORIAL_MAX - datos.length) * paso;
  const pts = datos
    .map((v, i) => `${(offset + i * paso).toFixed(1)},${(alto - (Math.min(max, Math.max(0, v)) / max) * (alto - 2) - 1).toFixed(1)}`)
    .join(' ');
  return (
    <svg viewBox={`0 0 ${ancho} ${alto}`} preserveAspectRatio="none" className="w-full mt-1.5" style={{ height: alto }}>
      <polyline points={pts} fill="none" stroke={color} strokeWidth="1.25" vectorEffect="non-scaling-stroke" />
    </svg>
  );
}

function FilaSensor({ icono, nombre, fuente, valor, unidad, hist, max, alerta }: {
  icono: React.ReactNode; nombre: string; fuente: string; valor: string; unidad: string;
  hist: number[]; max: number; alerta?: boolean;
}) {
  return (
    <div className="grid grid-cols-12 items-center gap-2 py-2">
      <div className="col-span-5 flex items-center gap-2.5">
        <span className={alerta ? 'text-[#ff7a7a]' : 'text-[#8a8780]'}>{icono}</span>
        <div className="leading-tight">
          <div className="text-[13px]">{nombre}</div>
          <div className="text-[11px] text-[#6f6c66]">{fuente}</div>
        </div>
      </div>
      <div className="col-span-4">
        {hist.length > 0 && <Sparkline datos={hist} max={max} color={alerta ? '#ff7a7a' : '#8a8780'} alto={22} />}
      </div>
      <div className="col-span-3 text-right">
        <span className={`font-mono tnum text-[18px] font-semibold ${alerta ? 'text-[#ff7a7a]' : ''}`}>{valor}</span>
        <span className="text-[11px] text-[#8a8780] ml-1">{unidad}</span>
      </div>
    </div>
  );
}

function Segmento({ activo, onClick, children }: { activo: boolean; onClick: () => void; children: React.ReactNode }) {
  return (
    <button
      onClick={onClick}
      className={`px-4 py-1.5 ${activo ? 'bg-[#e8a33d] text-[#1a1408] font-semibold' : 'text-[#8a8780] hover:text-[#e6e4df]'}`}
    >
      {children}
    </button>
  );
}

function Kbd({ children }: { children: React.ReactNode }) {
  return (
    <kbd className="inline-block font-mono text-[11px] px-1.5 mx-0.5 border border-[#3a3c40] border-b-2 rounded-sm text-[#cfccc5]">
      {children}
    </kbd>
  );
}

function Flecha({ rot, cmd, enviar }: { rot: number; cmd: string; enviar: (c: string) => void }) {
  const on = () => enviar(cmd);
  const off = () => enviar('S');
  return (
    <button
      onMouseDown={on}
      onMouseUp={off}
      onMouseLeave={off}
      onTouchStart={on}
      onTouchEnd={off}
      className="aspect-square bg-[#222326] hover:bg-[#2a2c2f] active:bg-[#e8a33d] active:text-[#1a1408] border border-[#33353a] border-b-[3px] active:border-b active:translate-y-[2px] rounded-sm flex items-center justify-center text-[#cfccc5] select-none"
      aria-label={`Mover ${cmd}`}
    >
      <svg width="20" height="20" viewBox="0 0 20 20" style={{ transform: `rotate(${rot}deg)` }}>
        <path d="M10 3 L16 11 H12 V17 H8 V11 H4 Z" fill="currentColor" />
      </svg>
    </button>
  );
}

/* ============================================================================
 * SONAR (canvas)
 * ============================================================================ */
function RadarSonar({ radar, vectorEscape }: { radar: DatosRadar; vectorEscape: number }) {
  const ref = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = ref.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    // Nitidez en pantallas HiDPI
    const dpr = window.devicePixelRatio || 1;
    const W = 420, H = 230;
    canvas.width = W * dpr;
    canvas.height = H * dpr;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

    const cx = W / 2, cy = H - 18;
    const R = Math.min(cx - 30, cy - 14);
    const polar = (ang: number, cm: number) => {
      const r = (Math.min(200, Math.max(0, cm)) / 200) * R;
      const a = (ang * Math.PI) / 180;
      return [cx - Math.cos(a) * r, cy - Math.sin(a) * r];
    };

    ctx.clearRect(0, 0, W, H);
    ctx.font = '10px Consolas, monospace';

    // Anillos
    [50, 100, 150, 200].forEach(cm => {
      const r = (cm / 200) * R;
      ctx.beginPath();
      ctx.arc(cx, cy, r, Math.PI + (Math.PI / 6), 2 * Math.PI - (Math.PI / 6));
      ctx.strokeStyle = '#2f3134';
      ctx.lineWidth = 1;
      ctx.stroke();
      ctx.fillStyle = '#6f6c66';
      ctx.fillText(`${cm}`, cx + 3, cy - r - 2);
    });

    // Radiales y etiquetas
    ANGULOS_BARRIDO.forEach(ang => {
      const [x, y] = polar(ang, 200);
      ctx.beginPath();
      ctx.moveTo(cx, cy);
      ctx.lineTo(x, y);
      ctx.strokeStyle = '#25272a';
      ctx.stroke();
      const [lx, ly] = polar(ang, 216);
      ctx.fillStyle = '#6f6c66';
      ctx.textAlign = 'center';
      ctx.fillText(`${ang}°`, lx, ly + 3);
      ctx.textAlign = 'left';
    });

    // Contorno medido
    ctx.beginPath();
    ctx.moveTo(cx, cy);
    ANGULOS_BARRIDO.forEach(ang => {
      const [x, y] = polar(ang, radar.mapa[String(ang)] ?? 150);
      ctx.lineTo(x, y);
    });
    ctx.closePath();
    ctx.fillStyle = 'rgba(207, 204, 197, 0.07)';
    ctx.fill();
    ctx.strokeStyle = '#8a8780';
    ctx.lineWidth = 1.25;
    ctx.stroke();

    // Ruta sugerida
    const [ex, ey] = polar(vectorEscape, 185);
    ctx.save();
    ctx.setLineDash([5, 4]);
    ctx.beginPath();
    ctx.moveTo(cx, cy);
    ctx.lineTo(ex, ey);
    ctx.strokeStyle = '#e8a33d';
    ctx.lineWidth = 1.5;
    ctx.stroke();
    ctx.restore();

    // Haz actual del servo
    const [bx, by] = polar(radar.angulo_actual, 200);
    ctx.beginPath();
    ctx.moveTo(cx, cy);
    ctx.lineTo(bx, by);
    ctx.strokeStyle = '#e6e4df';
    ctx.lineWidth = 1;
    ctx.stroke();

    // Puntos de eco
    ANGULOS_BARRIDO.forEach(ang => {
      const cm = radar.mapa[String(ang)] ?? 150;
      const [x, y] = polar(ang, cm);
      ctx.beginPath();
      if (cm < 40) {
        ctx.fillStyle = '#ff7a7a';
        ctx.fillRect(x - 3.5, y - 3.5, 7, 7); // cuadrado = peligro
      } else {
        ctx.arc(x, y, ang === radar.angulo_actual ? 3.5 : 2.5, 0, Math.PI * 2);
        ctx.fillStyle = cm < 85 ? '#e8c25a' : '#cfccc5';
        ctx.fill();
      }
    });

    // Robot
    ctx.fillStyle = '#e8a33d';
    ctx.fillRect(cx - 6, cy - 4, 12, 8);
  }, [radar, vectorEscape]);

  return (
    <div className="bg-[#0f1011] border border-[#2a2c2f]">
      <canvas ref={ref} style={{ width: '100%', aspectRatio: '420 / 230' }} />
      <div className="flex gap-4 px-2 pb-1.5 text-[11px] text-[#6f6c66]">
        <span className="flex items-center gap-1"><span className="w-2 h-2 rounded-full bg-[#cfccc5]" /> libre</span>
        <span className="flex items-center gap-1"><span className="w-2 h-2 rounded-full bg-[#e8c25a]" /> &lt;85 cm</span>
        <span className="flex items-center gap-1"><span className="w-2 h-2 bg-[#ff7a7a]" /> &lt;40 cm</span>
        <span className="flex items-center gap-1"><span className="w-3 border-t border-dashed border-[#e8a33d]" /> ruta sugerida</span>
      </div>
    </div>
  );
}

/* ============================================================================
 * ICONOS (SVG dibujados a mano, trazo 1.5 px)
 * ============================================================================ */
const S = { width: 16, height: 16, viewBox: '0 0 16 16', fill: 'none', stroke: 'currentColor', strokeWidth: 1.5, strokeLinecap: 'round' as const, strokeLinejoin: 'round' as const };

function LogoRobot() {
  return (
    <svg width="38" height="38" viewBox="0 0 38 38" className="shrink-0">
      <rect x="1" y="1" width="36" height="36" rx="2" fill="#1a1b1d" stroke="#2a2c2f" />
      {/* chasis con orugas */}
      <rect x="8" y="16" width="22" height="9" rx="1.5" fill="none" stroke="#e8a33d" strokeWidth="1.6" />
      <circle cx="12" cy="28" r="2.4" fill="none" stroke="#cfccc5" strokeWidth="1.4" />
      <circle cx="19" cy="28" r="2.4" fill="none" stroke="#cfccc5" strokeWidth="1.4" />
      <circle cx="26" cy="28" r="2.4" fill="none" stroke="#cfccc5" strokeWidth="1.4" />
      {/* mástil del sonar */}
      <path d="M19 16 V11" stroke="#cfccc5" strokeWidth="1.4" />
      <path d="M14 9 Q19 4 24 9" fill="none" stroke="#e8a33d" strokeWidth="1.4" />
      <path d="M16.5 10.5 Q19 8 21.5 10.5" fill="none" stroke="#e8a33d" strokeWidth="1.4" />
    </svg>
  );
}
function IcoCamara() {
  return <svg {...S}><rect x="1.5" y="4.5" width="10" height="8" rx="1" /><path d="M11.5 7.5 L14.5 5.5 V11.5 L11.5 9.5" /></svg>;
}
function IcoVolante() {
  return <svg {...S}><circle cx="8" cy="8" r="6" /><circle cx="8" cy="8" r="1.5" /><path d="M2.5 7 H6.5 M9.5 7 H13.5 M8 9.5 V14" /></svg>;
}
function IcoSonar() {
  return <svg {...S}><path d="M8 14 L8 13" /><path d="M5 11 A4 4 0 0 1 11 11" /><path d="M3 8.5 A7 7 0 0 1 13 8.5" /><path d="M1.5 6 A9.5 9.5 0 0 1 14.5 6" /></svg>;
}
function IcoSensor() {
  return <svg {...S}><rect x="4" y="4" width="8" height="8" rx="1" /><path d="M6 1.5 V4 M10 1.5 V4 M6 12 V14.5 M10 12 V14.5 M1.5 6 H4 M1.5 10 H4 M12 6 H14.5 M12 10 H14.5" /></svg>;
}
function IcoLista() {
  return <svg {...S}><path d="M5.5 4 H14 M5.5 8 H14 M5.5 12 H11" /><path d="M2 4 H2.5 M2 8 H2.5 M2 12 H2.5" /></svg>;
}
function IcoTermometro() {
  return <svg {...S}><path d="M6.5 9.5 V3 A1.5 1.5 0 0 1 9.5 3 V9.5 A3 3 0 1 1 6.5 9.5 Z" /><path d="M8 7 V11.5" /></svg>;
}
function IcoGota() {
  return <svg {...S}><path d="M8 1.8 C5 6 3.8 8 3.8 10 A4.2 4.2 0 0 0 12.2 10 C12.2 8 11 6 8 1.8 Z" /></svg>;
}
function IcoGas() {
  return <svg {...S}><path d="M2 6 C4 4.5 5.5 7.5 8 6 S12 4.5 14 6" /><path d="M2 10 C4 8.5 5.5 11.5 8 10 S12 8.5 14 10" /><path d="M4 13.5 C5.5 12.5 7 14.5 9 13.5" /></svg>;
}
function IcoRegla() {
  return <svg {...S}><rect x="1.5" y="5.5" width="13" height="5" rx="0.5" /><path d="M4 5.5 V7.5 M6.5 5.5 V8.5 M9 5.5 V7.5 M11.5 5.5 V8.5" /></svg>;
}
function IcoPausa() {
  return <svg {...S} width={12} height={12}><path d="M5.5 3.5 V12.5 M10.5 3.5 V12.5" /></svg>;
}
function IcoStop() {
  return <svg {...S}><path d="M5.5 1.5 H10.5 L14.5 5.5 V10.5 L10.5 14.5 H5.5 L1.5 10.5 V5.5 Z" /><path d="M5.5 8 H10.5" /></svg>;
}

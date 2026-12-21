# Arquitectura

## Rol del plano de control

El plano de control no ejecuta inferencia visual. Su responsabilidad es consumir evidencia normalizada del plano de medios, evaluar patrones definidos para condiciones de riesgo y producir eventos internos trazables.

El plano de control opera en dos caminos: **replay offline DBE** (relee `detections.jsonl` del plano de medios; el camino original, que permitio validar logica de patrones y contratos sin infraestructura) y **runtime live EBE** (`runtime/live.py` + `sources/bus.py`, ADR-0007: consume el bus ZeroMQ del media-plane con corrida 1:1 que cierra por `run_finished`). Ademas expone un **servicio HTTP** FastAPI en `:8081` (`eovrt-control serve`, ADR-0008) desde el cual la webconsole y el runner disparan ambos tipos de corrida.

## Componentes

El nucleo `eovrt_control` (paquete liviano, CLI `eovrt-control`) contiene:

- `sources`: lectura de eventos del plano de medios desde JSONL y desde el bus ZeroMQ (`bus.py`), mas la identidad por sujeto (`tracking.py`, se activa por corrida).
- `contracts`: modelos Pydantic para eventos de entrada, cambios de estado, alertas, progreso de patron, metricas y errores.
- `engine`: motor de patrones y evaluadores por familia de patron.
- `sinks`: escritura append-only en JSONL, resumen de corrida y export de `alerts.csv`.
- `runtime`: orquestacion de una corrida completa (replay y live).
- `service`: servicio HTTP FastAPI (`serve`, `:8081`): dispara corridas, expone estado y artefactos.
- `transport`: publisher del bus de alertas (`control.alert.v1`, XPUB `:5558`, apagado por default).
- `evaluation`: evaluacion temporal de alertas contra ground truth (`evaluate-alerts`).
- `metrics`: instrumentacion de latencia `t_capture->alert` (ADR-0006).
- `tools`: utilitarios offline (p. ej. `track_detections`).
- `cli`: interfaz local para replay, live, evaluacion, export de alertas y serve.

Las herramientas experimentales viven en un paquete separado `eovrt_labs` (CLI `eovrt-labs`, extra `.[labs]`): el generador de detecciones con inferencia real y la visualizacion de alertas sobre video. `eovrt_labs` depende del nucleo solo para los contratos y el export de alertas; el nucleo no depende de labs. Asi el plano de control se instala y ejecuta sin torch ni OpenCV.

## Cadena conceptual

```text
condicion -> patron -> evidencia perceptual -> estado de patron -> alerta interna
```

Una deteccion no es una alerta. Una alerta se emite solo cuando el motor confirma que la evidencia satisface el patron configurado.

## Evaluacion CR-01/CR-02

El plano de medios produce evidencia positiva para `person`, `helmet` y `vest`. Por eso, el plano de control infiere ausencia de EPP de forma indirecta:

1. toma cada deteccion `person` como sujeto;
2. define una region esperada dentro de la caja de la persona;
3. asocia el EPP requerido cuyo centro cae en esa region, con matching **1:1 de cardinalidad maxima** (algoritmo de Kuhn por caminos aumentantes, sin costos; desde 2026-07-07, en reemplazo de un greedy por cercania que fabrico un CR-01 falso; verificado contra `scipy` el 2026-12-20, ver `operacion/datos/regiones-espaciales-2026-12/` en el repo docs): cada casco/chaleco valida a lo sumo a una persona, cubriendo a la mayor cantidad posible de sujetos; cada persona prueba primero el EPP mas cercano al centro de su region. Un EPP ajeno no puede cubrir a dos personas a la vez, y con cajas superpuestas no le "roba" el EPP a su dueno si hay otro disponible. Si dos personas se disputan un solo EPP, se lo queda la primera del evento (el orden del detector): la cercania no desempata entre personas. Garantiza la maxima cobertura dentro del grafo construido, no que cada EPP quede con su dueno fisico: una arista falsa (casco detectado donde no lo hay, en la mano o de un vecino) tambien se usa, y en la duda la regla da por cubierto;
4. si el sujeto queda sin EPP asociado, genera evidencia positiva del patron `person_without_*`.

Las regiones del pattern set oficial `cr01_cr02_v2` son fracciones de la caja de la persona que da el detector: CR-01 busca el casco en el 0-45 % del alto con un margen de 12 % por lado, y CR-02 el chaleco en el 25-85 % con 8 %. Son una heuristica geometrica que entro con el primer commit y no se calibro (2026-12-20: se declara, no se cambia). Con el cuerpo entero a la vista, la region de la cabeza llega casi a la cintura, asi que un casco en la mano a esa altura cuenta como puesto. El criterio del centro tampoco se comparo con otro: equivale a pedir al menos la mitad del EPP dentro de la region en cada eje, sin umbral que elegir (el IoU no sirve porque castiga la diferencia de tamanos).

Esta aproximacion es intencionalmente simple. Es apta para primeras corridas DBE, pero no reemplaza tracking, segmentacion, calibracion por escena ni validacion estadistica posterior.

## Persistencia temporal

El motor de patrones confirma y resuelve condiciones mediante ventanas basadas en `timestamp_ms` cuando la evidencia del plano de medios lo provee. Los umbrales `confirm_after_ms` y `resolve_after_ms` son el criterio preferido para video; `confirm_after_frames` y `resolve_after_frames` quedan como fallback para fixtures o artefactos historicos sin timestamp.

Dos mecanismos opcionales complementan el ciclo de estados:

- **Expiracion de sujetos ausentes** (`subject_absent_timeout_ms`/`_frames`): un sujeto en estado activo que deja de observarse mas alla del timeout pasa a `resolved`, evitando estados colgados indefinidamente.
- **Cooldown de re-alerta** (`realert_cooldown_ms`/`_frames`): tras un ciclo `resolved -> confirmed`, no se emite una nueva alerta para el mismo (patron, sujeto) dentro de la ventana de cooldown; el cambio de estado si se registra. Reduce alertas duplicadas por parpadeos de deteccion. **La plataforma no lo usa** (ADR-0011): el pattern set oficial `cr01_cr02_v2` emite en cada confirmacion y las `re_alerts` no se cuentan como falsos positivos; queda como capacidad del motor. ✎ 2026-08-28: dicho con precision — **capacidad presente en el codigo, desactivada por default y no configurada en `cr01_cr02_v2`**; la supresion de re-notificacion que si opera en la plataforma vive en el **distribuidor** (`e-ovrt_alert-distribution`, clave `(condition_id, source_id)`, ventana de 30 s), no en este motor (ADR-0011; `docs/operacion/130`).

Ambos son opt-in (sin valor configurado, el comportamiento es el historico).

## Identidad por sujeto

El plano de control no realiza tracking por default: la identidad por sujeto se activa por corrida, con `input.track_persons: true` (`sources/tracking.py`; p. ej. `configs/smoke_ebe_b.yaml`). Ningun productor del plano de medios emite `track_id`, asi que la identidad la asigna este decorador en la entrada.

✎ 2026-12-07. Que venga apagada es para que ninguna corrida la use sin declararlo, no porque sea accesoria. Con ella corre la **lectura por sujeto**, una de las dos lecturas de la misma regla (ADR-021 del proyecto): por escena cuando hay una persona, por sujeto cuando hay varias. De la lectura por sujeto salen la cifra del rodaje y la de obra real que informa la evaluacion. Las metricas MOT quedan fuera de alcance: la identidad se mide por su efecto sobre las alertas, por la fragmentacion y por cuantas detecciones de persona quedan sin juzgar. Cuando los patrones exigen persistencia multi-frame pero las personas solo traen ids autogenerados (`det_NNN`), el replay lo advierte en `summary.warnings`.

✎ 2026-11-23. `TrackingSource` es un decorador de la fuente de eventos: mantiene un asociador por `source_id` y le agrega `track_id` a las detecciones de persona antes de que lleguen al motor. No toca las cajas ni las confianzas, asi que la lectura por sujeto corre sobre las mismas detecciones que la lectura por escena. El asociador se elige con `input.tracker`:

```yaml
input:
  track_persons: true
  tracker:
    type: botsort        # botsort (por defecto) | bytetrack | simple_iou
    params: {}           # opcional; solo los parametros que admite ese asociador
```

| `type` | Que es | Parametros (valor por defecto) |
|---|---|---|
| `botsort` | BoT-SORT sin re-identificacion ni compensacion de camara. Es el de la plataforma. Kalman y asignacion de costo minimo en cada ronda (`lap.lapjv`, Jonker-Volgenant), como el original. | `track_high_thresh` 0,6 · `track_low_thresh` 0,1 · `new_track_thresh` 0,7 · `match_thresh` 0,8 · `lost_ms` 1000 |
| `bytetrack` | ByteTrack. Contraste. Asignacion de costo minimo (`scipy.optimize.linear_sum_assignment`). | `track_thresh` 0,5 · `match_thresh` 0,8 · `lost_ms` 1000 |
| `simple_iou` | El asociador anterior, propio (IoU, centro y area con pesos fijos; asignacion greedy). Contraste. | `iou_threshold`, `max_lost_ms`, `max_lost_frames`, `center_gate_ratio`, `area_ratio_min`, `min_score` |

- **Por que BoT-SORT.** Se eligio entre los asociadores que trabajan solo con detecciones (SORT, ByteTrack, OC-SORT y BoT-SORT), con una regla escrita antes de medir. Los que usan apariencia quedan afuera por diseño: el plano de control no recibe la imagen, y la identidad que maneja es temporal, no personal.
- **Valores del repositorio de origen, sin ajustar** con los bancos de evaluacion.
- **El gating de BoT-SORT es el tope de costo de cada ronda** (0,8 · 0,5 · 0,7). `lap.lapjv` no asigna un par que lo supera, y el track queda sin pareja en vez de aceptar una deteccion incompatible. El criterio es la superposicion (IoU) con la caja que predice el filtro de Kalman, mezclada con la confianza en las rondas 1 y 3. No hay compuerta por distancia, por tamaño, por incertidumbre (Mahalanobis) ni por apariencia. (El `simple_iou` de contraste si tiene compuertas por centro y por area.)
- **Codigo de terceros.** `trackers/_vendor/` trae el codigo copiado de sus repositorios (licencia MIT), **recortado a lo que la plataforma ejecuta** (✎ 2026-12-19: sin re-identificacion, compensacion de camara ni la compuerta de Mahalanobis; mismas identidades antes y despues), con `PROCEDENCIA.md` y la licencia en cada carpeta. Los adaptadores (`trackers/botsort.py`, `trackers/bytetrack.py`) lo llevan a la interfaz de la plataforma. `tests/test_botsort_tracker.py` y `tests/test_bytetrack_tracker.py` comparan sus identidades con las de las implementaciones de referencia (`tests/fixtures/`).
- **La memoria se declara en milisegundos** (`lost_ms`) y se pasa a cuadros con la cadencia medida del flujo. A cadencia constante da el valor del original.
- **Quien no llega a tener track no se juzga por sujeto.** BoT-SORT abre un track recien cuando ve a la persona con confianza 0,7. Antes de eso la deteccion recibe un id de un solo cuadro (`untracked_<cuadro>_<k>`), que no acumula tiempo. Toda cifra por sujeto se lee junto con la fraccion de detecciones de persona que quedo sin identidad.
- **Dependencias:** numpy, scipy y lap, declaradas en `pyproject.toml`.
- **Fuera de linea:** `python -m eovrt_control.tools.track_detections --tracker botsort [--param NOMBRE=VALOR]` aplica el mismo asociador a un `detections.jsonl`.

## Persistencia de artefactos

Se usa JSONL append-only para conservar bajo el costo de cambio. Una base de datos mas robusta puede incorporarse luego cuando la logica este estabilizada y haya necesidades claras de consulta, retencion o integracion.


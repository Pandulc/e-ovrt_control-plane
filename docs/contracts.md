# Contratos: qué entra, qué sale y cómo se lo piden

Los formatos que comparte el plano de control con el resto de la plataforma. La definición exacta está en el código, en
`src/eovrt_control/contracts/`; qué hace el motor con todo esto se explica en [cómo funciona](architecture.md).

- [Qué entra: las detecciones](#qué-entra-las-detecciones)
- [Cómo usar un dato nuevo del evento](#cómo-usar-un-dato-nuevo-del-evento)
- [La configuración de una corrida](#la-configuración-de-una-corrida)
- [Qué deja cada corrida](#qué-deja-cada-corrida)
- [La alerta](#la-alerta)
- [El resumen de la corrida](#el-resumen-de-la-corrida)
- [La API HTTP](#la-api-http)
- [Los dos buses de mensajes](#los-dos-buses-de-mensajes)

## Qué entra: las detecciones

Un evento por cuadro, con el formato `media.detection.v1` que escribe el plano de medios. Es el mismo por archivo y por bus:

```json
{
  "schema_version": "media.detection.v1",
  "run_id": "run_20261107_144900",
  "unit_id": "frame_000219",
  "source": {"source_id": "camara_1", "source_type": "video_frame", "frame_index": 219, "timestamp_ms": 7300.0,
             "width": 1920, "height": 1080},
  "model": {"name": "grounding_dino", "model_id": "IDEA-Research/grounding-dino-tiny", "device": "cuda"},
  "prompts": {"prompt_set_id": "cr01_cr02_v2_short"},
  "detections": [
    {"detection_id": "det_000001", "label": "person", "confidence": 0.81, "bbox_xyxy": [612.0, 188.0, 840.0, 902.0]}
  ],
  "timing": {"inference_ms": 61.0, "total_ms": 74.0}
}
```

Lo que usa el motor:

| Campo | Para qué |
|---|---|
| `source.source_id` | Separar las cuentas de cada cámara o video |
| `source.timestamp_ms` | Medir cuánto se sostiene la falta. Si no está, se cuentan cuadros |
| `detections[].label` o `prompt_id` | Reconocer personas, cascos y chalecos |
| `detections[].confidence` y `bbox_xyxy` | Aplicar los umbrales y las regiones. La caja va en píxeles: izquierda, arriba, derecha, abajo |
| `detections[].area_px` | Aplicar la superficie mínima. Si no está, se calcula de la caja |
| `detections[].track_id` | Saber quién es quién en la lectura por sujeto. El plano de medios lo deja vacío y lo completa el plano de control cuando la corrida lo pide |

- **`detection_id` no es una identidad.** Vale para un solo cuadro.
- **Las clases tienen sinónimos**, sin distinguir mayúsculas ni guiones bajos. Persona: `person`, `worker`, `human`, `people`.
  Casco: `helmet`, `hardhat`, `safety helmet`, `protective helmet`. Chaleco: `vest`, `safety vest`, `reflective vest`,
  `high visibility vest`, `high-visibility vest`.
  - Para la lectura por sujeto, la persona tiene que llegar como `person`, en minúsculas: el seguimiento no reconoce los
    sinónimos.
  - `hard hat`, con espacio o con guion bajo, no está en la lista. Un casco que llegue con ese nombre, y sin `helmet` en
    `prompt_id`, se cuenta como faltante. Conviene usar `helmet` como etiqueta; la frase que se le pide al modelo puede ser otra.
- **Un campo que no conoce se ignora.** El plano de medios puede sumar un dato al evento sin que haya que actualizar este
  servicio. Para que la regla lo use, hay que [declararlo](#cómo-usar-un-dato-nuevo-del-evento).
- **Una línea que no se puede leer no corta la corrida.** Queda en `errors.jsonl`, con su número, y suma en `units_failed`. La
  excepción es un archivo que no esté en UTF-8: ese sí la corta.
- **Se aceptan archivos de versiones anteriores** del plano de medios, con `source_path`, `model_adapter`, `prompt_version` y
  `timing_ms` sueltos.

## Cómo usar un dato nuevo del evento

Si el plano de medios suma un dato a cada detección, por ejemplo la velocidad, acá se ignora hasta que se lo declare. Para que
la regla lo use y la alerta lo lleve se tocan tres lugares de `src/eovrt_control/`:

1. **Recibirlo.** Un campo opcional en `Detection`, en `contracts/media.py`: `speed_mps: float | None = None`.
2. **Usarlo.** El evaluador que decide cada cuadro, en `engine/evaluators/`, ya recibe la detección entera. Si hace falta un
   umbral, se declara en `config.py` y se escribe en el conjunto de reglas.
3. **Mostrarlo en la alerta.** El mismo campo en `EvidenceRef`, en `contracts/pattern.py`, y en la función `_evidence_ref`, de
   `engine/evaluators/spatial_absence.py`, que copia los datos de la persona a la evidencia. De ahí pasa solo a `alerts.jsonl`,
   a `pattern_events.jsonl` y a la alerta que sale por el bus.

Como el campo es opcional, la versión del formato no cambia: las corridas viejas se siguen leyendo, y la distribución no falla
por un campo que no usa. Así entró `track_id` en la detección. La velocidad es un ejemplo: no está hecha.

Los otros dos tramos: cómo [agrega el dato el plano de medios](https://github.com/simonll4/e-ovrt-vdp-media-plane/blob/main/docs/contracts.md#cómo-sumar-un-dato-al-evento) y cómo [llega al aviso](https://github.com/simonll4/e-ovrt-vdp-alert-distribution/blob/main/docs/04-contratos-y-artefactos.md#cómo-sumar-un-dato-al-aviso).

## La configuración de una corrida

Un archivo YAML. Los de `configs/` sirven de punto de partida ([cuál para qué](../configs/README.md)). Esto es lo que lleva una corrida fuera de línea:

```yaml
run:
  name: mi_corrida             # da nombre a la carpeta; con `id` el nombre queda fijo
  scenario: DBE                # una etiqueta: DBE, fuera de línea, o EBE, en vivo
input:
  type: media_jsonl            # media_jsonl, un archivo, o bus, en vivo
  path: ../detections.jsonl
  track_persons: false         # true para la lectura por sujeto
patterns:
  file: patterns/cr01_cr02_v2.yaml
  active_ids: [CR-01, CR-02]   # si falta, se aplican todas las reglas del archivo
outputs:
  base_dir: ../runs
alert_bus:
  enabled: false               # true para publicar también las alertas en el puerto 5558
```

Algunos archivos de `configs/` traen también `outputs.save_…` y `logging.level`. Hoy no tienen efecto: la corrida deja siempre
todos sus archivos, y los avisos salen por consola.

Las rutas relativas se buscan desde la carpeta del propio archivo de configuración. `eovrt-control validate-config <config>`
la revisa sin correrla: no se fija si existe el archivo de detecciones. Para una corrida en vivo, el modelo es
`configs/live_ebe_cr01_cr02.yaml`.

**Una clave opcional mal escrita no da error: se ignora y vale el valor por defecto.** Ni el servicio ni `validate-config` lo
avisan; la excepción es `input.tracker.params`, que sí rechaza lo que no conoce. Para saber con qué corrió, mirá
`effective_config.yaml` en la carpeta de la corrida: ahí están los valores que valieron, por ejemplo `track_persons` y
`alert_bus.enabled`. De las reglas guarda solo la ruta del archivo: lo que esté mal escrito en un conjunto de reglas no se ve ahí.
Por HTTP, además, `run.name` y `run.id` solo aceptan letras sin acento, números, `_` y `-`.

## Qué deja cada corrida

Una carpeta, `runs/<corrida>/`:

| Archivo | Qué tiene | Formato |
|---|---|---|
| `alerts.jsonl` | Una línea por alerta | `control.alert.v1` |
| `alerts.csv` | Las mismas alertas, para abrir en una planilla | — |
| `pattern_events.jsonl` | Cada cambio de estado de cada cuenta: empezó, se confirmó, sigue, terminó | `control.pattern_state.v1` |
| `pattern_progress.jsonl` | Mientras cuenta, cuánto va y cuánto falta para confirmar (`progress`, de 0 a 1) | `control.pattern_progress.v1` |
| `metrics.jsonl` | Una línea por cuadro: cuántas detecciones llegaron, cuántas personas se juzgaron, cuántas cuentas estaban en falta y cuánto tardó el motor. Las personas se suman por regla (`subjects_count`): con dos reglas, una persona cuenta dos. Las faltas (`pattern_evidence_count`) son cuentas, no personas: por escena, una por regla como máximo. El tiempo no incluye el seguimiento de personas ni la escritura | `control.metric.v1` |
| `errors.jsonl` | Lo que no se pudo leer | `control.error.v1` |
| `summary.json` | El resumen | `control.summary.v1` |
| `effective_config.yaml` | La configuración con que corrió, con los valores por defecto ya completos | — |

La carpeta se llama como `run.id`, si la configuración lo fija. Si no, `<run.name>_<fecha y hora UTC>`, y por HTTP se agregan
seis caracteres para que no se repita. Volver a correr por línea de comandos con el mismo `run.id` reemplaza la corrida
anterior; por HTTP se rechaza.

`eovrt-control export-alerts-csv --alerts <archivo> --output <archivo.csv>` vuelve a armar la planilla.

## La alerta

```json
{
  "schema_version": "control.alert.v1",
  "control_run_id": "simulated_cr01_cr02_temporal",
  "media_run_id": "simulated-media-cr01-cr02-temporal",
  "alert_id": "31897c07-39ee-5c25-ac54-84c001688870",
  "pattern_id": "CR-01",
  "condition_id": "CR-01",
  "severity": "medium",
  "state": "open",
  "source_id": "sim-risk-stream",
  "subject_key": "CR-01:sim-risk-stream",
  "unit_id": "frame_0004",
  "frame_index": 4,
  "timestamp_ms": 2000.0,
  "evidence": {
    "subject": {"detection_id": "worker_a", "label": "person", "confidence": 0.92, "bbox_xyxy": [100.0, 100.0, 260.0, 620.0]},
    "missing_class": "helmet",
    "subjects_in_evidence": 1
  },
  "subjects_in_evidence_max": 2,
  "first_evidence_unit_id": "frame_0002",
  "first_evidence_frame_index": 2
}
```

Es la primera alerta del ejemplo del README, con los campos que más se usan. La severidad sale del conjunto de reglas: en el
ejemplo, la falta de casco es `medium`; con la regla de la plataforma es `high`.

| Campo | Qué es |
|---|---|
| `alert_id` | Se calcula a partir de la corrida, el cuadro, la regla y la cuenta. Repetir la misma corrida con el mismo `run.id` da el mismo valor |
| `subject_key` | De quién es la cuenta: `<regla>:<cámara>` por escena, `<regla>:<cámara>:<persona>` por sujeto |
| `timestamp_ms` · `frame_index` | Cuándo se confirmó: la posición en el video, en milisegundos. Con una cámara, la hora del cuadro, en milisegundos desde 1970 |
| `first_evidence_*` | El cuadro donde empezó la cuenta |
| `evidence.subject` | La persona en falta que el detector vio con más confianza en ese cuadro. Las demás van en `evidence.supporting` |
| `subjects_in_evidence_max` | Cuántas personas en falta hubo a la vez, como máximo, desde que empezó la cuenta |
| `first_evidence_ms` · `alert_registered_ms` | Marcas del reloj interno del proceso. No son una fecha ni un tiempo del video: sirven para medir cuánto pasó entre la primera falta y la alerta |

Una alerta dice que se cumplió la regla. No dispara ninguna acción ni es una sanción.

## El resumen de la corrida

`summary.json` trae los totales (`units_processed`, `units_failed`, `alerts_count`, `errors_count`), las rutas de los
archivos, los tiempos del motor y dos avisos que conviene mirar antes de usar los números:

**`degraded`: algo faltó.** La causa está en `degradation_causes`:

| Causa | Qué pasó |
|---|---|
| `bus_dropped_events` | Se perdieron eventos del bus. Cuántos, en `bus_dropped_events` |
| `no_track_id` | Se pidió la lectura por sujeto y llegaron personas sin identidad: esos cuadros se leyeron por escena |
| `coverage_memory_unsupported_scene` | Se pidió la memoria de cobertura en una lectura por escena, donde no se aplica |

**Lo que `degraded` no dice.** Algunas cosas dejan la corrida incompleta sin marcarla:

- el plano de medios dejó de mandar: `BusIdleTimeout` en `errors.jsonl`;
- se apagó el servicio: `BusStopRequested`, en el mismo archivo;
- no se pudo abrir el puerto de las alertas, o faltó el aviso de fin y la corrida se cerró por consulta a la API: estas dos solo se
  ven en la salida por consola.

Mirá siempre `errors_count` y `units_processed`. El campo `warnings` está siempre vacío.

**`pattern_evaluation`: si la regla se podía aplicar.** ([ADR-0006](decisions/ADR-0006-estados-de-aplicabilidad-de-metricas.md),
[ADR-0013](decisions/ADR-0013-aplicabilidad-por-temporalidad-de-fuente.md))

| Estado | Qué significa |
|---|---|
| `computed` | Se aplicó normalmente |
| `applicable_not_computed` | No se procesó ningún cuadro: archivo inexistente, vacío o ilegible |
| `not_applicable` | Eran imágenes sueltas. No hay tiempo que medir: la alerta sale en el acto, sin esperar los 4 o 7 segundos |
| `not_interpretable` | Se mezclaron tipos de fuente distintos, como video e imágenes sueltas |

## La API HTTP

`eovrt-control serve` atiende en `http://localhost:8081` (`--host` y `--port` lo cambian). La lista interactiva está en
`/docs`. Las corridas se guardan en `runs/`, dentro de la carpeta desde donde se arrancó, o donde diga la variable de entorno
`EOVRT_CONTROL_RUNS_DIR`.

| Pedido | Qué hace |
|---|---|
| `GET /healthz` · `GET /readyz` | Dicen si el servicio está vivo y listo |
| `POST /api/runs` | Inicia una corrida. Atiende una por vez |
| `GET /api/runs` | Lista las corridas terminadas. `?media_run_id=` filtra por la corrida del plano de medios |
| `GET /api/runs/current` | Qué está pasando ahora: avance, alertas activas y cuentas en curso |
| `GET /api/runs/{id}` | Una corrida, con su resumen |
| `DELETE /api/runs/{id}` | Borra la carpeta de una corrida terminada |
| `GET /api/runs/{id}/alerts` | Sus alertas |
| `GET /api/runs/{id}/pattern-events` | Sus cambios de estado |
| `GET /api/runs/{id}/pattern-progress` | El avance de sus cuentas |
| `GET /api/runs/{id}/received-units` | Los cuadros que procesó |
| `GET /api/config` | La configuración de la corrida activa o de la última |

Los cuatro pedidos de detalle aceptan `?limit=`, que devuelve las primeras líneas.

`status` sirve mientras la corrida está en curso. En el listado viene siempre vacío (`null`), y en una corrida terminada dice
`succeeded` siempre que haya resumen: significa que cerró, no que esté completa.

La API no pide usuario ni clave y escucha en todas las interfaces de red: `--host 127.0.0.1` la deja solo en tu equipo.

En `GET /api/runs/current`, `episodes` trae todas las cuentas abiertas. Por sujeto incluye las de quienes todavía no tienen
identidad (`untracked_…`): duran un solo cuadro y no se borran hasta que termina la corrida, así que con mucha gente la lista
llega a decenas de miles. Para mostrar el estado conviene ignorar esas claves, o usar `patterns`, que trae solo las alertas
activas.

**Para iniciar una corrida** se manda `mode` (`replay`, fuera de línea, o `live`, en vivo) y la configuración, de una de dos
formas ([ADR-0009](decisions/ADR-0009-config-por-referencia-o-payload.md)):

```bash
# un archivo que el servicio puede leer
curl -X POST http://localhost:8081/api/runs -H 'content-type: application/json' \
  -d '{"mode": "replay", "config_path": "configs/replay_simulated_cr01_cr02_temporal.yaml"}'
```

- `config_path`: la ruta de un archivo de configuración. Si es relativa, se busca desde la carpeta donde arrancó el servicio.
- `config`: la configuración completa. En ese caso, `patterns.file` e `input.path` tienen que ser rutas absolutas.

Ese ejemplo tiene el nombre fijo. Si ya se corrió, responde 422 hasta que se borre la corrida anterior:
`curl -X DELETE http://localhost:8081/api/runs/simulated_cr01_cr02_temporal`.

`experiment_id` es opcional: marca la corrida como parte de un experimento y viaja en las alertas y los demás registros. La
carpeta de salida la decide el servicio, aunque la configuración diga otra cosa.

| Respuesta | Cuándo |
|---|---|
| 201, con `control_run_id` | La corrida empezó. Si es en vivo, además ya está escuchando el bus |
| 409, con `active_run_id` | Ya hay una corrida en curso |
| 422 | La configuración no sirve, el pedido trae un campo desconocido al lado de `mode` y `config`, o se repite el `run.id` de una corrida terminada |
| 404 | No existe esa corrida, o no hay ninguna activa |

Mientras una corrida está en curso, conviene mirar `/api/runs/current`: los archivos se escriben con demora. Una corrida que
falla no deja resumen, así que después el servicio la da por desconocida y tampoco la puede borrar: la carpeta queda, y hay que
borrarla a mano. La causa está en su salida por consola.

## Los dos buses de mensajes

Los mensajes viajan por ZeroMQ, con el mismo sobre en los dos buses (`bus.envelope.v1`, en msgpack): `topic`, `key`, `seq`,
`ts_publish_ms` y `payload`, que es la línea JSON tal como queda en el archivo. `seq` numera los mensajes de cada corrida: un
salto quiere decir que se perdió alguno.

| | Entrada: detecciones | Salida: alertas |
|---|---|---|
| Dirección | `tcp://<plano de medios>:5557` | `tcp://0.0.0.0:5558` |
| Quién publica y quién escucha | Publica el plano de medios, escucha este | Publica este, escucha la distribución |
| Mensajes | `media.detection.v1.<corrida>` | `control.alert.v1.<corrida>` |
| Aviso de fin | `run.lifecycle.v1.<corrida>`, con `run_finished` | El mismo |
| Se configura en | `input.type: bus` e `input.bus` | `alert_bus` |
| Por defecto | Se usa al correr en vivo | **Apagado**: con `alert_bus.enabled: false` no sale ninguna alerta por el bus |

**Quién arranca primero.** Lo que se publica antes de que alguien escuche se pierde. Para una corrida en vivo:

1. El plano de control. Cuando responde 201 ya está escuchando.
2. La distribución, que necesita el `control_run_id`.
3. El plano de medios, con su bus prendido y con espera: `"bus": {"enabled": true, "wait_for_subscriber_ms": 10000}`. Sin esa
   espera, los primeros cuadros pueden salir antes de que la conexión termine de armarse y se pierden, sobre todo con un video.

Lo mismo vale para las alertas. En la configuración de este servicio va
`alert_bus: {enabled: true, wait_for_subscriber_ms: 10000}`: espera hasta 10 segundos a que la distribución escuche y después
sigue igual. Por defecto es 0: no espera.

**Cuándo termina una corrida en vivo.** Con el aviso de fin del plano de medios. Si no llega, por consulta a su API
(`input.bus.finish.poll_url`, opcional) o después de cinco minutos sin mensajes (`idle_timeout_s`), que se cuentan también desde
el arranque: si el plano de medios tarda más, la corrida cierra sin haber recibido nada. No hay un pedido para cortarla.

**Si se pierde algo en la entrada.** Los saltos de `seq` se cuentan y marcan la corrida como degradada. Un salto se ve recién
cuando llega un mensaje posterior: lo que se pierde al final, junto con el aviso de fin, no se cuenta. Por eso, para dar por
completa una corrida en vivo hacen falta tres cosas: `bus_dropped_events` en 0, `errors.jsonl` sin `BusIdleTimeout` y la misma
cantidad de cuadros que la corrida del plano de medios. La última es la decisiva: si la corrida cerró por consulta a la API, no
queda ningún error escrito.

**Si se pierde algo en la salida.** La alerta se escribe primero en el archivo y después se publica: si la cola del bus está llena
no sale, pero queda en el archivo, y quien escucha ve el salto de `seq`. El archivo se termina de guardar al cerrar la corrida: si
el proceso se corta de golpe, pueden faltar las últimas líneas. Se recuperan volviendo a correr la regla sobre el
`detections.jsonl` del plano de medios, que sí se guarda cuadro por cuadro.

**Si se cae un servicio entero**, qué se pierde, cómo se nota y cómo se recupera está en una sola tabla, para todos los tramos:
[Si algo se cae](https://github.com/simonll4/e-ovrt-vdp-alert-distribution/blob/main/docs/05-integracion-con-la-plataforma.md#si-algo-se-cae).

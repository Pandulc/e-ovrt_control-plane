# Cómo funciona el plano de control

Qué decide el motor de reglas, con qué criterio y hasta dónde llega. Para instalarlo y correr un ejemplo está el
[README](../README.md); para los formatos de entrada y salida, la API y los buses, [contratos](contracts.md).

- [Qué hace y qué no](#qué-hace-y-qué-no)
- [Tres maneras de correrlo](#tres-maneras-de-correrlo)
- [Qué decide en cada cuadro](#qué-decide-en-cada-cuadro)
- [Cuándo confirma una alerta](#cuándo-confirma-una-alerta)
- [Las dos lecturas: por escena y por sujeto](#las-dos-lecturas-por-escena-y-por-sujeto)
- [Cómo sigue a cada persona](#cómo-sigue-a-cada-persona)
- [Los conjuntos de reglas](#los-conjuntos-de-reglas)
- [Límites conocidos](#límites-conocidos)
- [Evaluar las alertas contra una referencia](#evaluar-las-alertas-contra-una-referencia)
- [Las piezas del código](#las-piezas-del-código)
- [Herramientas de laboratorio](#herramientas-de-laboratorio)

## Qué hace y qué no

El detector informa qué ve en cada cuadro y dónde. El plano de control toma esas cajas, se fija si a alguien le falta el casco
o el chaleco y confirma una alerta cuando la falta se sostiene en el tiempo.

```text
detecciones del cuadro → a quién le falta algo → cuánto hace que le falta → alerta
```

Una detección no es una alerta. Una falta en un cuadro suelto tampoco: la alerta sale recién cuando se cumple la regla
completa.

No ve imágenes ni corre modelos. No le avisa a nadie: de eso se ocupa la distribución. No tiene pantalla ni base de datos, no
divide el cuadro en zonas y no toma ninguna medida: deja registrado que se cumplió una condición.

## Tres maneras de correrlo

| Manera | Comando | De dónde lee | Cuándo termina |
|---|---|---|---|
| Fuera de línea | `eovrt-control replay <config>` | El archivo `detections.jsonl` de una corrida del plano de medios | Al llegar al final del archivo |
| En vivo | `eovrt-control live <config>` | El bus de mensajes del plano de medios | Cuando el plano de medios avisa que terminó |
| Como servicio | `eovrt-control serve` | De los dos, según lo que le pidan por HTTP | Queda andando y atiende una corrida por vez |

La consola web y los experimentos de la plataforma usan el servicio. En las configuraciones y en el resto del proyecto, la
corrida fuera de línea se llama DBE y la corrida en vivo, EBE
([los dos escenarios, explicados](https://github.com/simonll4/e-ovrt-vdp/blob/main/plataforma/04-escenarios-dbe-ebe.md)).

El motor es el mismo en los tres casos. El archivo de detecciones es la fuente de verdad y el bus solo transporta: una corrida
en vivo se puede volver a evaluar después desde el archivo ([ADR-0007](decisions/ADR-0007-corrida-live-1a1.md)). Una prueba
compara los dos caminos (`tests/test_bus_parity.py`).

## Qué decide en cada cuadro

Con la regla de la plataforma, el detector busca personas, cascos y chalecos, nunca «persona sin casco». La falta se deduce, en
cinco pasos:

1. **Elegir a quién juzgar.** Cada persona detectada con confianza de 0,35 o más y con una caja de al menos 400 píxeles de
   superficie, unos 20 × 20.
2. **Marcar dónde tendría que estar.** La región es una fracción de la caja de la persona:

   | Regla | Qué busca | Altura, desde arriba | Se descarta a cada lado |
   |---|---|---|---|
   | Persona sin casco (CR-01) | un casco | del 0 al 45 % | 12 % del ancho |
   | Persona sin chaleco (CR-02) | un chaleco | del 25 al 85 % | 8 % del ancho |

3. **Ver qué hay ahí.** Cuentan los cascos o chalecos con confianza de 0,25 o más que tengan el centro de su caja dentro de la
   región.
4. **Repartir uno por persona.** Un casco cubre a una sola persona, y el reparto cubre a todas las que se pueda.
5. **Quien quedó sin cubrir es alguien a quien le falta.** Esa es la evidencia del cuadro.

### El criterio del centro

Pedir que el centro caiga adentro equivale a pedir que al menos la mitad del casco esté en la región, a lo ancho y a lo alto,
sin tener que elegir un umbral. La medida habitual de superposición entre cajas (IoU) no sirve acá: castiga la diferencia de
tamaños, y un casco es mucho más chico que la región donde se lo busca.

### El reparto uno a uno

Es un emparejamiento que cubre a la mayor cantidad posible de personas (cardinalidad máxima, con el algoritmo de Kuhn por
caminos aumentantes). No usa costos: entre dos repartos que cubren a la misma cantidad, no busca el de menor distancia.

- **Qué garantiza.** Que un casco no cubra a dos personas a la vez. Y que, si hay una forma de repartir los cascos que cubre a
  todos, nadie quede descubierto porque otro se llevó el suyo.
- **Qué no garantiza.** Que cada casco quede con su dueño. Solo sabe qué cascos caen en la región de cada persona. Uno en la
  mano, el de un vecino o uno detectado donde no lo hay también cubren: en la duda, la regla da por cubierto.
- **Quién gana una disputa.** Cada persona prueba primero el casco más cercano al centro de su región, pero la cercanía no
  desempata entre personas. Si dos se disputan un solo casco, se lo queda la que el detector entregó primero.

### Valores que no se calibraron

Las regiones, los umbrales de confianza y la superficie mínima se fijaron al construir el motor, como una heurística
geométrica. No se ajustaron con datos, y el criterio del centro no se comparó con otro. Esto es lo que conviene saber de cada
uno:

| Valor | Qué efecto tiene |
|---|---|
| Región de la cabeza, hasta el 45 % | Con el cuerpo entero a la vista llega casi a la cintura. Un casco en la mano a esa altura cuenta como puesto. |
| Confianza del casco o el chaleco, 0,25 | Con los modelos que trae el plano de medios no descarta nada: el detector ya no entrega nada por debajo de ese valor. |
| Confianza de la persona, 0,35 | Sí actúa: a las personas que el detector ve con menos confianza no se las juzga. |
| Superficie mínima, 400 píxeles | Protege de cajas demasiado chicas para distinguir algo. Es un piso de tamaño, no de forma: una caja muy alargada lo pasa. Se mide en el cuadro original, así que depende de la resolución de la cámara. |

## Cuándo confirma una alerta

Cada cuenta pasa por cinco estados:

| Estado | Qué significa |
|---|---|
| `inactive` | Todavía no hubo ninguna falta |
| `candidate` | Hay una falta y se está contando el tiempo |
| `confirmed` | La falta se sostuvo lo necesario: **sale la alerta** |
| `sustained` | La falta sigue. No sale nada nuevo |
| `resolved` | La falta terminó. Si vuelve a empezar, pasa otra vez a `candidate` |

Los tiempos están en `configs/patterns/cr01_cr02_v2.yaml`:

| Parámetro | Sin casco (CR-01) | Sin chaleco (CR-02) | Qué fija |
|---|---|---|---|
| `confirm_after_ms` | 4000 | 7000 | Cuánto se tiene que sostener la falta para confirmar |
| `resolve_after_ms` | 2000 | 3000 | Cuánto se tiene que ver puesto para dar el episodio por terminado |
| `severity` | `high` | `medium` | La severidad que lleva la alerta |

- **Sale una alerta por episodio**, no una por cuadro. Si el episodio termina y la falta vuelve a empezar, es otro episodio y
  otra alerta ([ADR-0011](decisions/ADR-0011-sin-cooldown-en-el-motor.md)).
- **Una interrupción corta no reinicia la cuenta.** Si el casco se ve menos de 2 segundos y se vuelve a perder, la cuenta
  sigue desde donde había empezado. Así se absorben los parpadeos del detector.
- **Si no se ve a nadie, la cuenta queda como estaba, pero el tiempo corre.** Si la persona vuelve al rato y sigue sin casco,
  la alerta puede salir en el acto.
- **El tiempo es el de cada cuadro** (`timestamp_ms`), no el momento en que el motor lo procesa. En un archivo es la posición
  en el video; con una cámara, la hora del sistema cuando el plano de medios leyó el cuadro: si esa hora se ajusta en medio de
  una corrida, la espera real cambia. Si las detecciones llegan sin esa marca, se
  cuentan cuadros (`confirm_after_frames` y `resolve_after_frames`). Con imágenes sueltas no hay tiempo que medir: la alerta
  sale en el acto y el resumen avisa que la regla no era aplicable
  ([ADR-0013](decisions/ADR-0013-aplicabilidad-por-temporalidad-de-fuente.md)).

El motor tiene cuatro opciones más, apagadas en las reglas de la plataforma:

| Opción | Qué haría |
|---|---|
| `subject_absent_timeout_ms` | Dar por terminado el episodio de quien dejó de verse hace rato |
| `realert_cooldown_ms` | Callar por un tiempo las alertas repetidas del mismo caso. No se usa porque decidir cuántas veces avisar es tarea de la distribución ([ADR-0011](decisions/ADR-0011-sin-cooldown-en-el-motor.md)) |
| `coverage_memory_ms` | Seguir dando por cubierto a quien tuvo el casco hace un instante. Solo funciona por sujeto ([ADR-0012](decisions/ADR-0012-sin-memoria-de-cobertura-bajo-escena.md)) |
| `full_height_aspect_ratio` | Con una persona agachada, buscar en toda la caja y no solo en la región |

## Las dos lecturas: por escena y por sujeto

Son dos lecturas de la misma regla, con las mismas regiones, umbrales y tiempos. Cambia quién lleva la cuenta:

| | Por escena | Por sujeto |
|---|---|---|
| Cuentas que se llevan | Una por regla y por cámara | Una por regla, por cámara y por persona |
| Cuándo corresponde | Hay una sola persona en cuadro | Hay varias |
| Dos personas sin casco a la vez | Una alerta | Dos alertas |
| Una deja de estar en falta y empieza otra | La cuenta sigue de una a la otra | Cada una tiene la suya |
| Qué necesita | Nada más | Seguir a cada persona de un cuadro a otro |
| Cómo se pide | `cr01_cr02_v2` | `cr01_cr02_v2_subject` e `input.track_persons: true` |

El seguimiento viene apagado para que ninguna corrida lo use sin declararlo, no porque sea accesorio.

Si se pide la lectura por sujeto y alguna persona llega sin identidad, ese cuadro se lee por escena y la corrida queda marcada
como degradada, con la causa `no_track_id`. Con el seguimiento prendido no pasa, siempre que la etiqueta sea exactamente
`person`: el seguimiento no toma los sinónimos que sí acepta la regla (`worker`, `human`, `people`, `Person`).

## Cómo sigue a cada persona

El plano de medios entrega las cajas sin decir quién es quién. Cuando la corrida lo pide, un paso intermedio
(`sources/tracking.py`) le pone a cada persona un `track_id` antes de que el cuadro llegue al motor. No toca las cajas ni las
confianzas, así que las dos lecturas trabajan sobre las mismas detecciones. Cada cámara tiene su propio seguimiento.

```yaml
input:
  track_persons: true
  tracker:
    type: botsort        # botsort (por defecto) | bytetrack | simple_iou
    params: {}           # solo hace falta para apartarse de los valores por defecto
```

| `type` | Qué es | Parámetros y valor por defecto |
|---|---|---|
| `botsort` | **El de la plataforma.** BoT-SORT sin apariencia ni compensación de movimiento de cámara | `track_high_thresh` 0,6 · `track_low_thresh` 0,1 · `new_track_thresh` 0,7 · `match_thresh` 0,8 · `lost_ms` 1000 |
| `bytetrack` | ByteTrack, para comparar | `track_thresh` 0,5 · `match_thresh` 0,8 · `lost_ms` 1000 |
| `simple_iou` | El método propio de la primera versión, para comparar | `iou_threshold` · `max_lost_ms` · `max_lost_frames` · `center_gate_ratio` · `area_ratio_min` · `min_score` |

**Por qué BoT-SORT.** Se eligió entre los métodos que trabajan solo con las cajas (SORT, ByteTrack, OC-SORT y BoT-SORT), con
una regla escrita antes de medir. Los que comparan la apariencia quedaron afuera por diseño: el plano de control no recibe la
imagen, y la identidad que maneja dura lo que dura el seguimiento; no dice quién es la persona. Por la misma razón corre sin
compensación de movimiento de cámara, que también necesita la imagen. Los valores son los de su repositorio de origen, sin
ajustar.

**Cómo empareja.** Un filtro de Kalman predice dónde va a estar cada persona que ya venía siguiendo, y las cajas nuevas se
emparejan con esas predicciones en tres rondas: primero las cajas de confianza alta, después las de confianza baja y, al
final, lo que sobró con las personas recién aparecidas. Cada ronda elige las parejas de menor costo total (`lap.lapjv`, de
Jonker y Volgenant). El costo mide cuánto les falta a las dos cajas para superponerse del todo; en la primera y la última ronda
pesa también la confianza. Una pareja que supera el tope de su ronda (0,8 · 0,5 · 0,7) no se acepta: antes que unir a dos
personas distintas, deja a una sin pareja. No hay topes por distancia, tamaño, incertidumbre ni apariencia.

**A quién no se juzga.** BoT-SORT empieza a seguir a una persona recién cuando el detector la ve con confianza de 0,7 o más;
después la sigue aunque la confianza baje. Hasta entonces, cada aparición recibe una identidad provisoria de un solo cuadro
(`untracked_<cuadro>_<k>`), que no llega a sumar tiempo. Por eso, toda cifra por sujeto se lee junto con la parte de las
detecciones de persona que quedó sin juzgar.

**Cuánto recuerda.** `lost_ms` es el tiempo que se guarda a una persona que dejó de verse. Se declara en milisegundos y se
pasa a cuadros con el ritmo medido del video, para que valga lo mismo a cualquier cadencia.

**Cómo se evalúa.** Por su efecto en las alertas, por cuánto se cortan las identidades y por cuántas detecciones quedan sin
juzgar. No se calculan las métricas propias del seguimiento de objetos (MOTA, IDF1, HOTA).

**Código de terceros.** `src/eovrt_control/trackers/_vendor/` trae BoT-SORT y ByteTrack copiados de sus repositorios, con
licencia MIT y recortados a lo que se ejecuta. Cada carpeta tiene su licencia y su procedencia
([BoT-SORT](../src/eovrt_control/trackers/_vendor/botsort/PROCEDENCIA.md),
[ByteTrack](../src/eovrt_control/trackers/_vendor/bytetrack/PROCEDENCIA.md)). `tests/test_botsort_tracker.py` y
`tests/test_bytetrack_tracker.py` comparan sus identidades con las de las implementaciones de referencia.

El mismo seguimiento se puede aplicar a un archivo ya escrito:

```bash
python -m eovrt_control.tools.track_detections --in detections.jsonl --out detections_con_track.jsonl
```

Sirve para un archivo de una sola cámara: lleva un único seguimiento para todo el archivo. Con `input.track_persons`, en cambio,
cada cámara tiene el suyo.

## Los conjuntos de reglas

Cada archivo de `configs/patterns/` es un conjunto de reglas (*pattern set*). El de referencia es `cr01_cr02_v2`. Los demás
se definen por lo que cambian respecto de él:

| Conjunto | Qué cambia | Para qué está |
|---|---|---|
| `cr01_cr02_v2` | — | **La regla de la plataforma**, por escena |
| `cr01_cr02_v2_subject` | Una cuenta por persona | **La regla de la plataforma**, por sujeto. La descripción del archivo es de la etapa de desarrollo: dice que esta lectura es «demostrativa» y que la identidad se agrega aparte. Hoy es una de las dos lecturas de la plataforma y la identidad se pide con `input.track_persons: true`. El texto no se corrige porque cada corrida registró la huella del archivo |
| `cr01_cr02_v2_sens_casco` | La región del casco llega al 35 % y el casco pide confianza de 0,50 | Análisis: qué pasa si la regla es más exigente con el casco |
| `cr01_cr02_v2_sens_chaleco` | El chaleco pide confianza de 0,40 | Análisis: lo mismo, con el chaleco |
| `cr01_cr02_v2_sens_c` | Los dos cambios anteriores juntos | Análisis |
| `cr01_cr02_v2_sens_persona070` | La persona pide confianza de 0,70 | Análisis: separa cuánto aporta seguir a cada persona de cuánto aporta no juzgar a quien se ve con poca confianza. Se midió en ALR-02, ALR-08, DEN-02, DEN-04 y DEN-06. La descripción de este archivo y la de su versión `_subject` nombran otras pruebas (ALR-15, ALR-16 y DEN-08 a DEN-11): son números de un plan anterior, y no se corrigen porque cada corrida registró la huella del archivo |
| `cr01_cr02_edir_v1` | La infracción se le pide al detector con una frase | Experimento |
| `cr01_cr02_hyb_or_v1` | Vale la falta deducida o la que informa el detector | Experimento |
| `cr01_bare_head_v1` | Solo la regla del casco, buscando «cabeza descubierta» | Experimento |
| `cr01_cr02_temporal_eval` | Confirma en 1 segundo, cierra en medio y prende tres de las cuatro opciones apagadas | El ejemplo del README y las pruebas |
| `cr01_cr02_v1` | Confirma con un solo cuadro | Reemplazado por `v2`. Queda para pruebas del código |

Los cuatro `sens` tienen también su versión por sujeto, con el mismo nombre terminado en `_subject`.

### Agregar una condición

Si es del mismo tipo (a una persona le falta algo que se lleva puesto), alcanza con la configuración. Con guantes serían tres pasos:

1. **Que el modelo los busque.** La palabra va en el pedido al plano de medios, junto a las otras
   ([Las palabras](https://github.com/simonll4/e-ovrt-vdp-media-plane/blob/main/docs/usage.md#las-palabras)). El `id` es el nombre que va a
   leer la regla:

   ```json
   {"id": "gloves", "phrasings": {"default": ["gloves"]}}
   ```

2. **La regla.** En una copia de `configs/patterns/cr01_cr02_v2.yaml`, por ejemplo `configs/patterns/con_guantes.yaml`, una entrada más
   en `patterns`. El original no se toca: con él corrieron las pruebas finales, que guardaron su huella.

   ```yaml
   - id: SIN-GUANTES
     name: person_without_gloves
     condition_id: SIN-GUANTES
     severity: medium              # si falta, también sale medium
     required_absent_class: gloves
     region: {type: hands, y_min_ratio: 0.35, y_max_ratio: 0.75}
     timing: {confirm_after_ms: 4000, resolve_after_ms: 2000}
   ```

3. **Que la corrida la use.** En la configuración de la corrida, `patterns.file` apunta a la copia y `active_ids` nombra también la
   regla nueva:

   ```yaml
   patterns:
     file: patterns/con_guantes.yaml
     active_ids: [CR-01, CR-02, SIN-GUANTES]
   ```

   Todas las configuraciones de `configs/` traen esa lista. **Una regla que está en el archivo y no en la lista no se aplica, y nada lo
   avisa.** Sin la lista, se aplican todas.

Para comprobarlo, buscá `SIN-GUANTES` en `pattern_progress.jsonl` de la corrida: aparece en cuanto alguien está sin guantes. La alerta
sale igual que las otras, sin tocar el código.

Es un ejemplo, no una regla del proyecto: que la configuración alcance no quiere decir que funcione. Falta comprobar que el modelo vea
ese objeto y elegir la región y los tiempos con mediciones.

Si la condición es de otro tipo (entrar a una zona, acercarse a una máquina), hay que escribir código. Son cuatro lugares:

1. **El evaluador**, en `engine/evaluators/`. Recibe el evento y la regla, y devuelve de quién hay evidencia en ese cuadro
   (`PatternEvaluationResult`).
2. **La configuración**, en `config.py`: un nombre nuevo en la lista de `evidence.strategy` y los parámetros que necesite. Un parámetro que
   no se declara ahí se ignora sin aviso.
3. **Quién lo llama**: `evaluate_pattern`, en `engine/evaluators/__init__.py`, elige el evaluador según ese nombre.
4. **Lo que hoy es obligatorio y ahí no tendría sentido**: `required_absent_class` y `region` en la regla (`config.py`), y `missing_class` en la
   evidencia (`contracts/pattern.py`). Hay que hacerlos opcionales.

Las cuentas en el tiempo, el seguimiento y la entrega de los avisos quedan como están.

### De dónde sale la evidencia

`evidence.strategy` dice cómo se decide que a alguien le falta algo:

- `eind`, por defecto: se deduce, como se explica en [qué decide en cada cuadro](#qué-decide-en-cada-cuadro).
- `edir`: se le pide al detector con una frase, como «construction worker without safety helmet». Si la frase describe a la
  persona entera, su caja tiene que coincidir con la de una persona detectada (`person_iou`); si describe una parte, como
  «bare head», su centro tiene que caer en la región (`region_center`).
- `hyb_or`: alcanza con cualquiera de las dos.

## Límites conocidos

- **Un casco que el detector no ve es, para la regla, un casco que falta.** El motor no distingue «no lo tiene» de «no se
  alcanza a ver». En video de obra real, de ahí sale la mayor parte de las falsas alarmas: ver «¿Qué pasa en obra real?» en los
  [resultados finales](https://github.com/simonll4/e-ovrt-vdp-experimental-setup/blob/main/results/README.md).
- **Un casco en la mano puede contar como puesto**, si está a la altura de la región.
- **Por escena, dos personas pueden sumar para la misma alerta.** Si una se pone el casco justo cuando otra se lo saca, la
  cuenta no se corta. Con varias personas corresponde la lectura por sujeto.
- **Por sujeto, parte de las personas queda sin juzgar:** las que el detector nunca ve con confianza de 0,7.
- **Por sujeto, quien pierde la identidad empieza de cero.** Si una persona se tapa más de un segundo y vuelve con otra
  identidad, la alerta puede demorarse, o repetirse si ya había salido.
- **Un episodio puede quedar abierto.** Si la persona se va del cuadro, el motor no lo da por terminado. Por eso, en corridas
  largas por sujeto con mucha gente, la memoria del motor crece.
- **Está pensado para cámaras fijas y personas de pie.** El seguimiento no corrige el movimiento de la cámara, y las regiones
  suponen una persona erguida. No usa la profundidad ni la postura.

## Evaluar las alertas contra una referencia

`eovrt-control evaluate-alerts` compara las alertas de una corrida con los episodios que anotó una persona mirando el video.
La referencia de los clips del proyecto está en
[e-ovrt_datasets](https://github.com/Pandulc/e-ovrt_datasets/tree/main/datasets/processed/clip_bench/gt), un archivo por clip:

```bash
eovrt-control evaluate-alerts \
  runs/<corrida>/alerts.jsonl \
  ../e-ovrt_datasets/datasets/processed/clip_bench/gt/<clip>.json \
  --detections ../e-ovrt_media-plane/runs/<corrida-de-medios>/detections.jsonl \
  --output runs/<corrida>/evaluacion.json
```

- **Cuándo acierta.** La alerta tiene que caer entre 4 y 10 segundos después del inicio anotado de la falta de casco, o entre
  7 y 20 para la de chaleco. El margen se ensancha en los dos extremos con la tolerancia que declara la
  propia referencia (0,5 s en la del proyecto). Eso no acorta la espera del motor, que cuenta desde su primera evidencia.
- **No mira a quién señala.** La referencia del proyecto marca los episodios para la escena, así que alcanza con que coincidan la
  condición, el clip y el momento. Con varias personas en el cuadro, un acierto puede ser de otra. Si la referencia trae
  episodios por persona (`level: subject`), se compara también la identidad.
- **Qué informa.** Episodios esperados, detectados y perdidos, falsas alarmas, precisión, recall y F1. Las alertas repetidas de
  un mismo episodio se cuentan aparte (`re_alerts`): no son falsas alarmas ni entran en el F1. Son las posteriores al acierto,
  mientras la falta siga abierta en la referencia o no haya vencido la ventana. Las que salen durante una falta anotada más
  corta que la espera de la regla también van aparte (`sub_threshold_count`). Fuera de esos dos casos, en un clip sin
  infracciones cada repetición es una falsa alarma más.
- **Cada evaluación es de un clip.** Para un conjunto de clips se suman los aciertos, las falsas alarmas y los perdidos de los
  que tienen episodios, y con esos totales se calcula una sola precisión, un recall y un F1 (promedio micro). No se promedian
  los F1. Lo hace `aggregate_clip_campaign.py`, en `e-ovrt_datasets`.
- **Un clip sin infracciones** no tiene recall: se informan sus falsas alarmas y cuántas serían por hora.
- **Un episodio demasiado cerca del final del clip** que no recibió su alerta queda fuera del recall (`metric_censored`), porque
  el video termina antes que el plazo para alertar. Si la recibió, cuenta como acierto. En los clips del proyecto no hubo
  ninguno.
- **Con `--detections`** suma dos medidas de lo que vio el detector: cuánto tardó en verse la primera falta (TTFD) y durante qué
  parte del episodio se la vio (SDR). Usa las reglas `cr01_cr02_v2`, salvo que se pasen otras con `--patterns`.

Los plazos son los de la regla de la plataforma y el comando no tiene una opción para cambiarlos: solo la referencia puede
declarar otro mínimo. Por eso no sirve con el ejemplo del README, que tiene los tiempos acortados: a ese lo compara una prueba.

## Las piezas del código

Un cuadro recorre siempre el mismo camino, venga de un archivo o de una cámara:

```text
JsonlSource o BusSource      leen un DetectionEvent por cuadro
  → TrackingSource           le pone track_id a cada persona (solo si la corrida lo pide)
  → PatternEngine.process    decide a quién le falta algo y lleva las cuentas
  → PatternStateChanged · PatternProgress · AlertEvent
  → JsonlSink                los escribe; AlertBusPublisher publica las alertas
  → RunSummary               cierra la corrida
```

El recorrido está en `execute_over_source`, en `runtime/core.py`. Por HTTP, `RunManager` arma la corrida y termina en esa misma
función. Ninguna de estas piezas depende del modelo que generó las cajas: por eso se puede cambiar el detector sin tocar el código
de las reglas.

Cada corrida deja con qué responder:

| Si querés medir… | Mirá |
|---|---|
| Cuántas infracciones detectó y cuántas falsas alarmas dio | `alerts.jsonl` con [`eovrt-control evaluate-alerts`](#evaluar-las-alertas-contra-una-referencia) |
| Por qué salió una alerta | `evidence` y `first_evidence_unit_id` en `alerts.jsonl`, y los cambios de estado en `pattern_events.jsonl` |
| Por qué no salió | `pattern_progress.jsonl`: hasta dónde llegó la cuenta |
| Si se perdieron cuadros | `bus_dropped_events` y `errors_count` en `summary.json`, y si `units_processed` coincide con los cuadros de la corrida del plano de medios |
| Cuánto tarda el motor | `processing_ms` en `metrics.jsonl` |
| Con qué valores corrió | `effective_config.yaml`, y el conjunto de reglas que ese archivo nombra |

El repositorio tiene dos paquetes. `eovrt_control` es el plano de control y se instala sin PyTorch ni OpenCV:

| En `src/eovrt_control/` | Qué hace |
|---|---|
| `cli.py` · `config.py` | Los comandos y el esquema de las configuraciones |
| `contracts/` | Los formatos de lo que entra y lo que sale |
| `sources/` | Lee las detecciones, del archivo o del bus, y les agrega la identidad cuando se pide |
| `trackers/` | Los métodos de seguimiento |
| `engine/` | El motor: `evaluators/` decide cada cuadro y `pattern_engine.py` lleva las cuentas en el tiempo |
| `runtime/` | Arma una corrida y la lleva hasta el final |
| `sinks/` | Escribe los archivos de salida |
| `transport/` | Publica las alertas en el bus |
| `service/` | La API HTTP |
| `evaluation/` | Compara las alertas con una referencia |
| `metrics/` | Calcula cuánto pasa entre la captura y la alerta |
| `tools/` | El seguimiento aplicado a un archivo |

`eovrt_labs` son las herramientas de laboratorio. El plano de control solo toma de ahí el seguimiento `simple_iou`, que no
necesita dependencias pesadas.

Los registros de cada corrida son archivos de texto a los que solo se les agregan líneas (JSONL), sin base de datos
([ADR-0003](decisions/ADR-0003-jsonl-event-store.md)). Qué tiene cada uno está en
[contratos](contracts.md#qué-deja-cada-corrida).

## Herramientas de laboratorio

Sirven para probar el motor con un modelo de verdad sin levantar el plano de medios. No forman parte de la plataforma ni de
sus resultados. Necesitan `pip install -e ".[labs]"`, que baja PyTorch, y conviene tener una GPU.

**Generar detecciones** a partir de un video o de una carpeta de imágenes:

```bash
eovrt-labs generate-detections --input video.mp4 --output detections.jsonl --backend gdino
```

`--backend` elige el modelo: `gdino` (Grounding DINO tiny, por defecto), `yoloe` (YOLOE-26s) o `yolo-ppe` (un modelo ya
entrenado para casco y chaleco). Los ajustes finos van en un archivo aparte, con `--tuning configs/tuning/example.yaml`. Para
aplicarle la regla al resultado, se apunta `input.path` de `configs/replay_dbe_cr01_cr02.yaml` a ese archivo. La lectura por
sujeto pide además `input.track_persons: true`: la opción `--track` de este comando no alcanza, porque nombra a las personas en
`detection_id` y la regla mira `track_id`.

**Dibujar las alertas** sobre el video:

```bash
eovrt-labs draw-alert-frames --video video.mp4 --alerts runs/<corrida>/alerts.csv --output-dir runs/<corrida>/alertas_dibujadas
```

Deja una imagen por cada cuadro con alertas, un índice (`index.csv`) y el detalle (`alerts_details.csv`). También acepta
`alerts.jsonl` y `pattern_events.jsonl`.

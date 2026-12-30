# e-ovrt_control-plane

**El motor de reglas: decide cuándo la falta de un casco o de un chaleco se convierte en una alerta.**

> Es una parte de **[E-OVRT-VDP](https://github.com/simonll4/e-ovrt-vdp)**, una plataforma experimental que mira video de
> obra y avisa cuando una persona está sin casco o sin chaleco de alta visibilidad.
>
> [Qué es el proyecto](https://github.com/simonll4/e-ovrt-vdp) ·
> [Resultados finales](https://github.com/simonll4/e-ovrt-vdp-experimental-setup/blob/main/results/README.md) ·
> [Levantar la plataforma completa](https://github.com/simonll4/e-ovrt-vdp-experimental-setup/blob/main/infra/platform/README.md) ·
> [El informe](https://github.com/simonll4/e-ovrt-vdp/blob/main/informe/README.md)

Recibe, cuadro por cuadro, las cajas de las personas, los cascos y los chalecos que encontró el detector. Se fija si a alguien
le falta algo y confirma una alerta recién cuando la falta se sostiene varios segundos. Deja las alertas en archivos y, si se
activa, también las publica en un bus de mensajes.

No ve imágenes: trabaja solo con las cajas y sus confianzas. Tampoco le avisa a nadie: de eso se ocupa la distribución.

## Cómo funciona

```text
detecciones del cuadro → ¿a quién le falta algo? → ¿la falta se sostiene? → una alerta por episodio
 archivo o bus :5557        casco · chaleco             4 s · 7 s            archivo y bus :5558
```

El detector solo informa lo que ve; la falta se deduce. A cada persona se le busca un casco en la parte alta de su caja y un
chaleco en el torso. Por eso, un casco que el detector no ve cuenta igual que uno que no está.

| Regla | La alerta se confirma si la falta se sostiene | El episodio termina si se lo ve puesto | Severidad |
|---|---|---|---|
| Persona sin casco (CR-01) | 4 segundos | 2 segundos | alta |
| Persona sin chaleco (CR-02) | 7 segundos | 3 segundos | media |

Sale **una alerta por episodio**, no una por cuadro. Si el casco aparece un instante y se vuelve a perder, la cuenta sigue. Si
la falta termina y más tarde vuelve a empezar, es otro episodio y otra alerta.

La misma regla se lee de dos formas, y cada corrida declara cuál usa:

- **Por escena:** una sola cuenta para todo el cuadro. Alcanza cuando hay una persona.
- **Por sujeto:** una cuenta para cada persona. Para seguir a cada una de un cuadro a otro usa BoT-SORT, un método publicado
  que acá trabaja con las cajas, sin mirar la imagen. Es la que corresponde cuando hay varias personas.

Cada archivo de `configs/patterns/` es un conjunto de reglas:

| Conjunto | Para qué está |
|---|---|
| `cr01_cr02_v2` · `cr01_cr02_v2_subject` | **Los de la plataforma**: la misma regla, por escena y por sujeto |
| `cr01_cr02_v2_sens_*` | Variantes de análisis: mueven algún umbral para medir cuánto pesa |
| `cr01_cr02_edir_v1` · `cr01_cr02_hyb_or_v1` · `cr01_bare_head_v1` | Variantes de experimentos: usan que el detector busque la infracción misma, como «persona sin casco» |
| `cr01_cr02_temporal_eval` · `cr01_cr02_v1` | Solo para el ejemplo y para las pruebas del código; a la `v1` la reemplazó la `v2` |

## Probarlo

Alcanza con Python 3.11 o superior: no hace falta cámara, ni GPU, ni los otros repositorios. Si tu equipo tiene una versión anterior,
[`uv`](https://docs.astral.sh/uv/) consigue la que hace falta: en lugar de `python3 -m venv .venv`, `uv venv --python 3.11 --seed .venv`.

```bash
git clone https://github.com/Pandulc/e-ovrt_control-plane.git
cd e-ovrt_control-plane
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
eovrt-control replay configs/replay_simulated_cr01_cr02_temporal.yaml
```

El ejemplo lee las detecciones de [una escena inventada](fixtures/simulated_media/cr01_cr02_temporal/README.md): seis segundos,
tres personas. Tiene que terminar así:

```text
Control run: simulated_cr01_cr02_temporal
Unidades procesadas: 12
Alertas: 2
```

Las «unidades» son cuadros. Las dos alertas quedan en `runs/simulated_cr01_cr02_temporal/alerts.csv`: falta de casco a los
2 segundos y falta de chaleco a los 2,5. Para que la escena sea corta, este ejemplo confirma al segundo; la regla de la
plataforma espera 4 y 7 segundos.

Con [e-ovrt-vdp-alert-distribution](https://github.com/simonll4/e-ovrt-vdp-alert-distribution#probarlo) instalado al lado, el tramo que sigue
toma esas dos alertas y arma los avisos, sin enviarlos:

```bash
cd ../e-ovrt_alert-distribution
.venv/bin/eovrt-distribute replay --alerts ../e-ovrt_control-plane/runs/simulated_cr01_cr02_temporal/alerts.jsonl \
  --out-dir runs/desde-control --config configs/example.yaml
cd -
```

Las pruebas se corren así:

```bash
python -m pytest -q                                              # todas las del plano de control
python -m pytest -q tests/test_temporal_evaluation.py -k f1_one  # el ejemplo contra las alertas que tiene que dar
```

Cada tanto, la primera se corta a la mitad por un aborto de la biblioteca ZeroMQ en una prueba de carga del bus. Si no imprime
el total, se repite.

Lo que sigue necesita algo más:

| Si querés… | Comando | Qué hace falta |
|---|---|---|
| Aplicar la regla a un video ya procesado | `eovrt-control replay configs/replay_dbe_cr01_cr02.yaml` | Una corrida del plano de medios: en `input.path` va la ruta de su `detections.jsonl` |
| Dejar andando el servicio | `eovrt-control serve` | Nada: queda en `http://localhost:8081`, con la API en `/docs` |
| Escuchar una corrida en vivo | `eovrt-control live configs/live_ebe_cr01_cr02.yaml` | El plano de medios, con su bus prendido. Este comando se arranca primero y no muestra el resultado hasta que la corrida termina ([los pasos](docs/contracts.md#los-dos-buses-de-mensajes)) |
| Detectar con un modelo desde acá, o dibujar las alertas sobre el video | `eovrt-labs --help` | `pip install -e ".[labs]"`, que baja PyTorch, y en lo posible una GPU |

## Dónde encaja

| Repositorio | Qué hace | Puerto |
|---|---|---|
| [e-ovrt-vdp](https://github.com/simonll4/e-ovrt-vdp) | La portada: qué es el proyecto, cómo funciona y qué resultados dio | — |
| [e-ovrt-vdp-media-plane](https://github.com/simonll4/e-ovrt-vdp-media-plane) | Plano de medios: recibe video o imágenes y detecta personas, cascos y chalecos | `:8080` |
| **[e-ovrt_control-plane](https://github.com/Pandulc/e-ovrt_control-plane)** | **Plano de control: aplica las reglas y confirma la alerta cuando la falta se sostiene** ← este repositorio | `:8081` |
| [e-ovrt-vdp-alert-distribution](https://github.com/simonll4/e-ovrt-vdp-alert-distribution) | Distribución: entrega cada alerta confirmada por MQTT | `:8082` |
| [e-ovrt-vdp-experimental-setup](https://github.com/simonll4/e-ovrt-vdp-experimental-setup) | Experimentos, resultados, consola web y despliegue de la plataforma completa | `:8090` |
| [e-ovrt_datasets](https://github.com/Pandulc/e-ovrt_datasets) | Datos: bancos de evaluación, anotaciones de referencia y los scripts que los arman | — |

## Qué hay en cada carpeta

| Carpeta | Qué tiene | Estado |
|---|---|---|
| `src/` | El código: `eovrt_control` es el plano de control y `eovrt_labs`, las herramientas de laboratorio | vigente |
| `configs/` | Una configuración por tipo de corrida, con su [índice](configs/README.md); las reglas están en `configs/patterns/`. Lo de `configs/_archive/` es historia | vigente |
| `fixtures/` | Detecciones inventadas, con las alertas que tienen que dar: las usan el ejemplo y las pruebas | vigente |
| `tests/` | Las pruebas automáticas | vigente |
| `scripts/` | Dos utilitarios: comparar las alertas de dos corridas y volver a generar la escena del ejemplo | vigente |
| `infra/` | La imagen de contenedor que usa el despliegue de la plataforma completa | vigente |
| `docs/` | Cómo funciona, decisiones y archivo, con su [índice](docs/README.md) | vigente |
| `runs/` | Una carpeta por corrida, con sus alertas y registros | se genera al correr |

## Documentación

| Si querés… | Andá a |
|---|---|
| saber qué está vigente, qué se decidió y qué es archivo | [`docs/README.md`](docs/README.md) |
| entender cómo decide la regla, sus tiempos y sus límites | [Cómo funciona el plano de control](docs/architecture.md) |
| conectarlo con otro programa: formatos, archivos, API y buses | [Contratos](docs/contracts.md) |
| saber qué pasa si se pierde algo en vivo | [Los dos buses](docs/contracts.md#los-dos-buses-de-mensajes) |
| elegir una configuración para empezar | [`configs/README.md`](configs/README.md) |
| vigilar otra falta, por ejemplo guantes | [Agregar una condición](docs/architecture.md#agregar-una-condición) |
| usar en una regla un dato nuevo del evento, por ejemplo la velocidad | [Cómo usar un dato nuevo del evento](docs/contracts.md#cómo-usar-un-dato-nuevo-del-evento) |
| ver qué se puede cambiar en toda la plataforma | [Qué se puede cambiar, y qué hay que tocar](https://github.com/simonll4/e-ovrt-vdp/blob/main/plataforma/02-arquitectura.md#qué-se-puede-cambiar-y-qué-hay-que-tocar) |

Para leer el código, en este orden:

1. [`cli.py`](src/eovrt_control/cli.py): los comandos.
2. [`runtime/core.py`](src/eovrt_control/runtime/core.py): `execute_over_source` es el recorrido completo de una corrida.
3. [`sources/`](src/eovrt_control/sources): de dónde salen las detecciones, un archivo o el bus, y dónde se le da identidad a cada persona.
4. [`engine/evaluators/spatial_absence.py`](src/eovrt_control/engine/evaluators/spatial_absence.py): decide, en un cuadro, a quién le
   falta algo.
5. [`engine/pattern_engine.py`](src/eovrt_control/engine/pattern_engine.py): `PatternEngine.process` lleva las cuentas en el tiempo y
   confirma la alerta.
6. [`sinks/`](src/eovrt_control/sinks) y [`transport/alert_bus.py`](src/eovrt_control/transport/alert_bus.py): por dónde sale.
7. [`service/run_manager.py`](src/eovrt_control/service/run_manager.py): lo mismo, pedido por HTTP.

## Licencia

El código y la documentación de este repositorio se distribuyen bajo licencia MIT (ver [`LICENSE`](LICENSE)).

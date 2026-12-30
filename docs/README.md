# Documentación del plano de control

Tres listas: cómo funciona hoy, qué se decidió y qué quedó como archivo. Si una página del archivo o de las decisiones dice
algo distinto de la primera lista, vale la primera lista.

## Cómo funciona hoy

| Si querés… | Andá a |
|---|---|
| Instalarlo, correr un ejemplo o saber qué hay en cada carpeta | [README del repositorio](../README.md) |
| Entender cuándo confirma una alerta, cuándo no y qué límites tiene | [Cómo funciona el plano de control](architecture.md) |
| Conectarlo con otro programa: formatos, archivos, API HTTP y buses | [Contratos](contracts.md) |
| Elegir un conjunto de reglas o ver qué cambia cada variante | [Los conjuntos de reglas](architecture.md#los-conjuntos-de-reglas) |
| Vigilar otra falta, por ejemplo guantes | [Agregar una condición](architecture.md#agregar-una-condición) |
| Elegir una configuración para empezar | [Las configuraciones](../configs/README.md) |
| Entender un código que aparece en un comentario | [Códigos que aparecen en los comentarios](#códigos-que-aparecen-en-los-comentarios-del-código) |
| Saber qué pasa en la escena del ejemplo | [La escena, cuadro por cuadro](../fixtures/simulated_media/cr01_cr02_temporal/README.md) |
| Saber de dónde sale el código de terceros que sigue a las personas | [BoT-SORT](../src/eovrt_control/trackers/_vendor/botsort/PROCEDENCIA.md) y [ByteTrack](../src/eovrt_control/trackers/_vendor/bytetrack/PROCEDENCIA.md) |

## Decisiones

Cada ADR (registro de una decisión de arquitectura) cuenta qué se decidió, por qué y con qué consecuencias. Quedan como se
escribieron en su momento.

| Decisión | En una línea |
|---|---|
| [ADR-0001](decisions/ADR-0001-repo-scope.md) | Este repositorio tiene solo el motor de reglas. Detectar es tarea del plano de medios |
| [ADR-0002](decisions/ADR-0002-python-first.md) | Se escribe en Python |
| [ADR-0003](decisions/ADR-0003-jsonl-event-store.md) | Las corridas se guardan en archivos de texto, sin base de datos |
| [ADR-0004](decisions/ADR-0004-dbe-replay-first.md) | Se empezó por las corridas fuera de línea. Las corridas en vivo llegaron después, con la ADR-0007 |
| [ADR-0006](decisions/ADR-0006-estados-de-aplicabilidad-de-metricas.md) | Ninguna medida se informa sin decir si se pudo calcular |
| [ADR-0007](decisions/ADR-0007-corrida-live-1a1.md) | Una corrida en vivo acompaña a una sola corrida del plano de medios y deja los mismos archivos que una fuera de línea |
| [ADR-0008](decisions/ADR-0008-servicio-http-minimo.md) | El motor también funciona como servicio HTTP, con una corrida por vez |
| [ADR-0009](decisions/ADR-0009-config-por-referencia-o-payload.md) | La configuración se indica por su ruta o se manda completa, nunca las dos cosas |
| [ADR-0010](decisions/ADR-0010-secuenciacion-plataforma-primero.md) | Primero se construyó la plataforma y después se evaluó |
| [ADR-0011](decisions/ADR-0011-sin-cooldown-en-el-motor.md) | El motor emite una alerta cada vez que confirma, sin callar ninguna. Cuántas veces avisar lo decide la distribución |
| [ADR-0012](decisions/ADR-0012-sin-memoria-de-cobertura-bajo-escena.md) | Recordar que alguien tenía el casco puesto solo vale por sujeto: por escena podría tapar la falta de otra persona |
| [ADR-0013](decisions/ADR-0013-aplicabilidad-por-temporalidad-de-fuente.md) | Con imágenes sueltas no se puede medir la espera de la regla, y la corrida lo dice en vez de presentar sus alertas como un resultado |

No hay ADR-0005: ese número es de una decisión sobre la distribución de alertas, que es otro repositorio.

## Archivo

Historia del desarrollo. Muestra cómo se llegó hasta acá, no cómo funciona hoy: sus comandos, rutas y cifras pueden no valer.

| Documento | Qué es |
|---|---|
| [progress.md](progress.md) | La bitácora: qué cambió en el código y cuándo |
| [reportes/REPORTE_HF_VIDEO_INTEL_20260626.md](reportes/REPORTE_HF_VIDEO_INTEL_20260626.md) | La primera corrida de punta a punta, con un video de obra y las reglas de entonces |
| [reportes/2026-07-25-patterns-live-endpoint.md](reportes/2026-07-25-patterns-live-endpoint.md) | Cómo se sumaron las alertas activas a `GET /api/runs/current` |
| [evaluaciones/comparativa-gdino.md](evaluaciones/comparativa-gdino.md) | Los pasos para comparar las alertas antes y después de un cambio del motor |
| [superpowers/specs/2026-08-12-control-plane-container-design.md](superpowers/specs/2026-08-12-control-plane-container-design.md) | El diseño de la imagen de contenedor. La que se usa está en `infra/docker/Dockerfile` |
| [_archive/…/2026-07-09-g0-granularidad-escena.md](_archive/superpowers/plans/2026-07-09-g0-granularidad-escena.md) | Plan: que la cuenta sea de la escena |
| [_archive/…/2026-07-10-plan2-bus-y-runtime-live.md](_archive/superpowers/plans/2026-07-10-plan2-bus-y-runtime-live.md) | Plan: el bus de mensajes y las corridas en vivo |
| [_archive/…/2026-07-10-servicio-minimo-control-plane.md](_archive/superpowers/plans/2026-07-10-servicio-minimo-control-plane.md) | Plan: el servicio HTTP |
| [_archive/…/2026-07-10-5b-instrumentacion-control-plane-y-publisher.md](_archive/superpowers/plans/2026-07-10-5b-instrumentacion-control-plane-y-publisher.md) | Plan: medir el tiempo entre la captura y la alerta, las reglas `cr01_cr02_v2` y el bus de alertas |
| [_archive/…/2026-07-11-evaluate-alerts-v2.md](_archive/superpowers/plans/2026-07-11-evaluate-alerts-v2.md) | Plan: evaluar las alertas por episodio |
| [_archive/…/2026-07-17-pattern-progress-design.md](_archive/superpowers/specs/2026-07-17-pattern-progress-design.md) | Diseño: mostrar cuánto le falta a una cuenta para confirmar |
| [_archive/…/2026-07-17-pattern-progress.md](_archive/superpowers/plans/2026-07-17-pattern-progress.md) | Plan de ese diseño |
| [configs/_archive/README.md](../configs/_archive/README.md) | Las configuraciones y las reglas que ya no se usan |
| [fixtures/hf_media/README.md](../fixtures/hf_media/README.md) | Dónde quedan las detecciones que se generan sin el plano de medios, con las [herramientas de laboratorio](architecture.md#herramientas-de-laboratorio) |

## Códigos que aparecen en los comentarios del código

Los comentarios nombran decisiones y páginas del cuaderno interno del equipo, que no se publica. No hace falta leerlo: lo que dicen
está en estas páginas.

| Código | De qué trata | Dónde está explicado |
|---|---|---|
| ADR-001, doc 12, E-IND, E-DIR | Deducir la falta (E-IND) o pedírsela al detector con una frase (E-DIR) | [De dónde sale la evidencia](architecture.md#de-dónde-sale-la-evidencia) |
| ADR-002, ADR-021, G0, G1, doc 34, 79, 89 y 134 | Leer por escena (G0) o por sujeto (G1), y cómo se sigue a cada persona | [Las dos lecturas](architecture.md#las-dos-lecturas-por-escena-y-por-sujeto) |
| ADR-003, ADR-007, spec 40 | El bus de mensajes y las corridas en vivo | [Los dos buses](contracts.md#los-dos-buses-de-mensajes) |
| ADR-004 | El identificador que une las corridas de un mismo experimento (`experiment_id`) | [La API HTTP](contracts.md#la-api-http) |
| ADR-006 y ADR-008 a ADR-013 | Los mismos temas que las ADR de cuatro cifras de esta página | [Decisiones](#decisiones) |
| spec 41 | El diseño del motor | [Cómo funciona](architecture.md) |
| spec 43, doc 52, 57, 59 y 85 | La referencia de los clips y cómo se comparan las alertas con ella | [Evaluar las alertas](architecture.md#evaluar-las-alertas-contra-una-referencia) |
| spec 44 y spec 2026-10-23 | La consola web y su pantalla de demostración | [La consola](https://github.com/simonll4/e-ovrt-vdp-experimental-setup/blob/main/webconsole/README.md) |
| DBE, EBE | Corrida fuera de línea y corrida en vivo | [Tres maneras de correrlo](architecture.md#tres-maneras-de-correrlo) |
| F-84.5, F-DR9 y parecidos | Un hallazgo numerado de ese cuaderno | El comentario dice qué se encontró |

Una ADR de tres cifras es del cuaderno interno, y una de cuatro, de la lista de arriba. Del 1 al 4 no hablan de lo mismo: ADR-004 es el
identificador de experimento y ADR-0004, empezar por las corridas fuera de línea. «SS4» quiere decir «sección 4» del documento que se
nombra.

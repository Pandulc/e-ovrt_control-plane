# Las configuraciones

Cada archivo describe una corrida: de dónde lee, qué reglas aplica y dónde escribe. Qué quiere decir cada campo está en
[contratos](../docs/contracts.md#la-configuración-de-una-corrida).

## Para empezar

| Archivo | Para qué | Qué hay que cambiar |
|---|---|---|
| [`replay_simulated_cr01_cr02_temporal.yaml`](replay_simulated_cr01_cr02_temporal.yaml) | El ejemplo del [README](../README.md#probarlo), con una escena inventada | Nada |
| [`replay_dbe_cr01_cr02.yaml`](replay_dbe_cr01_cr02.yaml) | Aplicar la regla a un video ya procesado | `input.path`: la ruta del `detections.jsonl` del plano de medios |
| [`live_ebe_cr01_cr02.yaml`](live_ebe_cr01_cr02.yaml) | Escuchar una corrida en vivo | `input.bus.endpoint`, si el plano de medios está en otro equipo |

Los tres aplican la regla por escena. Para la lectura por sujeto, los dos últimos necesitan
`patterns.file: patterns/cr01_cr02_v2_subject.yaml` e `input.track_persons: true`.

## El resto

| Qué | Para qué está |
|---|---|
| `patterns/` | Los [conjuntos de reglas](../docs/architecture.md#los-conjuntos-de-reglas). El de la plataforma es `cr01_cr02_v2` |
| `smoke_claqueta.yaml` · `smoke_ebe_a.yaml` · `smoke_ebe_b.yaml` | Pruebas cortas del camino en vivo, de la etapa de desarrollo: la primera, de los tiempos; la segunda, de la lectura por escena, y la tercera, por sujeto. No son puntos de partida |
| `tuning/` | Ajustes para las [herramientas de laboratorio](../docs/architecture.md#herramientas-de-laboratorio), no para la plataforma |
| `_archive/` | Lo que ya no se usa, con [su explicación](_archive/README.md) |

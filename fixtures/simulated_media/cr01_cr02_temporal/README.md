# La escena del ejemplo

Doce cuadros de un video inventado, uno cada medio segundo, con las detecciones ya hechas. Sirve para ver trabajar la regla sin cámara
ni modelo.

| Quién | Qué le pasa |
|---|---|
| `worker_a` | Empieza con todo puesto. Está sin casco entre los 1,5 y los 3,5 segundos |
| `worker_b` | Aparece en dos cuadros, al segundo 1 y al 1,5, sin casco ni chaleco |
| `worker_c` | Entra a los 2 segundos con todo puesto. Está sin chaleco entre los 2,5 y los 4,5 |

Desde la raíz del repositorio:

```bash
eovrt-control replay configs/replay_simulated_cr01_cr02_temporal.yaml
```

Tiene que dar **dos alertas**: falta de casco a los 2 segundos y falta de chaleco a los 2,5. Las
[reglas del ejemplo](../../../configs/patterns/cr01_cr02_temporal_eval.yaml) confirman cuando la falta lleva 1 segundo, no los 4 y 7 de
la plataforma, para que la escena sea corta. Miran la escena entera, sin distinguir personas: por eso las dos cuentas empiezan con
`worker_b`. Siguiendo a cada persona, `worker_b` no alcanza a dar ninguna alerta.

Para comparar con las alertas esperadas:

```bash
python -m pytest -q tests/test_temporal_evaluation.py -k f1_one
```

El comando `eovrt-control evaluate-alerts` no sirve para este ejemplo, porque mide con los plazos de la plataforma. Los archivos
`ground_truth*.json` de esta carpeta son de las pruebas de código.

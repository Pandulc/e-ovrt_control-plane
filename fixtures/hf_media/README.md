# Detecciones hechas con las herramientas de laboratorio

Acá van los `detections.jsonl` que genera `eovrt-labs`, para probar la regla con un modelo de verdad sin levantar el plano de
medios. **En una copia recién bajada la carpeta está vacía:** git ignora esos archivos. No forman parte de la plataforma ni de
sus resultados.

Para generar uno, desde la raíz del repositorio:

```bash
pip install -e ".[labs]"
eovrt-labs generate-detections \
  --input video.mp4 \
  --output fixtures/hf_media/latest/detections.jsonl \
  --backend yoloe --max-units 30
```

El formato es el que publica el plano de medios (`media.detection.v1`). Qué modelos se pueden elegir y cómo se le aplica la
regla al resultado está en [herramientas de laboratorio](../../docs/architecture.md#herramientas-de-laboratorio).

La carpeta se usó en junio de 2026 para la primera prueba con un modelo real. Su
[informe](../../docs/reportes/REPORTE_HF_VIDEO_INTEL_20260626.md) es archivo, y las
[configuraciones de entonces](../../configs/_archive/README.md) ya no se pueden correr.

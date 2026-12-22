# Dos lecturas de una factura · OCR y decisiones de envío

**[Abrir simulador](https://htmlpreview.github.io/?https://raw.githubusercontent.com/alexmontejodeluna/ai-workflow-automation-engine/180bc8909d46b9414bcf20e8dbc96069e2cfc968/examples/invoice_reread/index.html)** · [Actividad de 25 minutos y rúbrica](AULA.md) · [Registro OCR](https://github.com/alexmontejodeluna/ai-workflow-automation-engine/actions/runs/50932466111) · [Pruebas del motor y del navegador](https://github.com/alexmontejodeluna/ai-workflow-automation-engine/actions/runs/50932980825)

¿Reenviarías una factura si el IVA cambiara de 21 € a 11 €, pero el total siguiera en 121 €? Abre **Cambia el IVA** y alterna entre **Reenviar A y B** y **Comparar antes**.

![Comparación de cuatro decisiones con 36 documentos. Usar la etiqueta FACTURA dejó 34 correctos y dos sin asiento.](resultados.svg)

Para trabajar sin conexión, descarga [index.html](https://raw.githubusercontent.com/alexmontejodeluna/ai-workflow-automation-engine/180bc8909d46b9414bcf20e8dbc96069e2cfc968/examples/invoice_reread/index.html) con «Guardar como» y ábrelo en el navegador. El archivo incluye los textos OCR y los resultados de la ejecución guardada. No necesita cuenta, servidor ni claves.

## La prueba

Una sola pasada de Tesseract por cada una de las 36 imágenes sintéticas. La regla A busca la primera fila de importes cuando reconoce las dos. La regla B busca una fila válida con la etiqueta FACTURA. Las dos usan exactamente el mismo texto. Los importes se comparan en céntimos.

- **F-01**. La oferta suma 121 € y la factura 133,10 €. La nueva lectura cambia el total. El [motor original](../../src/workflow_engine/erp_dispatcher.py) genera otra clave y el ERP simulado acaba con dos asientos.
- **F-02**. El total sigue en 121 €. La base cambia de 100 a 110 € y el IVA baja de 21 a 11 €. La clave coincide y el motor omite la corrección. La oferta queda contabilizada.
- **F-31 y F-34**. El OCR escribió `798 .60`. El analizador no acepta ese espacio. Ningún importe se contabiliza en esos dos casos.

## Resultados reproducibles

| Estrategia | Asientos | Adicionales | Documentos con error | Un asiento correcto | Sin asiento |
|---|---:|---:|---:|---:|---:|
| Reenviar A y B | 39 | 5 | 11 | 23 | 2 |
| Revisar después del primer envío | 34 | 0 | 11 | 23 | 2 |
| Comparar antes de enviar | 23 | 0 | 0 | 23 | 13 |
| Usar solo la etiqueta FACTURA | 34 | 0 | 0 | 34 | 2 |

De los once documentos con error al reenviar, cinco generaron un asiento adicional y en seis se ignoró el cambio de desglose. La revisión posterior marca esas once diferencias sin deshacer el primer envío. Comparar de antemano exige once revisiones más que utilizar únicamente la etiqueta en este lote. No se asigna ningún acierto a una revisión pendiente.

**Límites**. Las dos plantillas comparten vocabulario y varían el orden de las filas. El proveedor, el ID y la confianza de 0,97 son parámetros de control. El OCR lee los importes y las etiquetas. Las frecuencias se fijaron por diseño. No se ha estimado la precisión en producción, el coste ni el ahorro. Dos reglas pueden compartir un error, como muestra la prueba `test_shared_error_can_pass`. Se usa el motor existente sin alterar su lógica ni enviar datos a un ERP real.

[Protocolo previo](https://github.com/alexmontejodeluna/ai-workflow-automation-engine/blob/349e2f9b73ca4b47e5359a11e28402595ea346bd/examples/invoice_reread/PROTOCOL.md) · [Salidas OCR sin corregir](record.json) · [Simulación](lab.py) · [Pruebas](test_revisions.py)

## Reproducción

Desde la raíz del repositorio en Linux con Python 3.11 o posterior, en un entorno virtual limpio.

```sh
export PYTHONPATH="$PWD/src"
cd examples/invoice_reread
python -m pip install -r requirements.txt
python -m unittest -v
python lab.py
python verify.py
```

Para generar las imágenes y **repetir el OCR** en Ubuntu, instala Tesseract con el idioma inglés y DejaVu Sans Mono. La ejecución original usó Tesseract 5.3.4 y Pillow 11.3.0. Otras versiones de la fuente o el motor pueden producir lecturas distintas.

```sh
sudo apt-get install tesseract-ocr tesseract-ocr-eng fonts-dejavu-core
OMP_THREAD_LIMIT=1 python scan.py > fresh.log
python lab.py fresh.log
```

Para comprobar la interfaz con Node.js, npm y Chrome instalados.

```sh
npm install --no-save --ignore-scripts playwright-core@1.55.1
node check.cjs
```

El [flujo de pruebas](../../.github/workflows/invoice-reread.yml) contrasta los 144 recorridos guardados con Python y recorre el simulador en Chrome a 360, 768 y 1366 píxeles. La ejecución manual también vuelve a leer las imágenes.

## English summary

One Tesseract pass per synthetic document, two field selectors and four dispatch policies. A quote and an invoice can both add up. Replaying both readings produced five extra postings and left six tax corrections unrecorded. Selecting the invoice row by label yielded 34 correct documents and two holds on these fixed layouts. Requiring agreement held 13. The [classroom exercise](AULA.md) asks learners to make a decision with only four reviews available. The [interactive demo](https://htmlpreview.github.io/?https://raw.githubusercontent.com/alexmontejodeluna/ai-workflow-automation-engine/180bc8909d46b9414bcf20e8dbc96069e2cfc968/examples/invoice_reread/index.html) is in Spanish.

Alejandro Montejo de Luna · [MIT](../../LICENSE)

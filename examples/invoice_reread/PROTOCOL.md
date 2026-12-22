# Dos lecturas de una factura · Protocolo previo a la ejecución

El ejercicio mide qué ocurre al cambiar la regla de extracción de una página ya procesada. Se mantiene una sola lectura de Tesseract por imagen. La primera regla toma la fila superior con importes. La segunda busca la etiqueta FACTURA. El experimento evalúa la selección de fila y el tratamiento del cambio en la aplicación. No compara modelos de OCR.

## Diseño

36 tablas sintéticas en euros. Se cruzan seis escalas, dos órdenes y tres relaciones entre oferta y factura (idénticas, distinto total o distinto reparto de base e IVA con total constante). Los importes se expresan en céntimos. La referencia se genera antes de renderizar los píxeles. El selector solo recibe texto OCR. El identificador y el proveedor proceden del escenario y la confianza se fija en 0,97 para aislar las reglas. Las filas con datos ausentes o sumas incoherentes quedan fuera del envío.

## Cuatro recorridos independientes

1. **Reprocesar**. Enviar las lecturas válidas A y B al motor original con el mismo documento y distinto identificador de evento.
2. **Revisar después**. Enviar A si es válida y retener el cambio para una persona. El asiento original sigue vigente.
3. **Comparar antes**. Enviar B una sola vez si las dos propuestas son válidas e idénticas. Retener el resto.
4. **Solo etiqueta**. Enviar B si es válida. Control para medir el coste de añadir revisiones en una plantilla conocida.

Cada recorrido empieza con SQLite y un ERP simulado vacíos por documento. Se miden documentos con algún asiento incorrecto, asientos adicionales a partir del primero, casos con un único asiento correcto y casos sin asiento. Las categorías de error se solapan. No se simulan las decisiones humanas. Un acuerdo puede ser incorrecto. Se incluye un control explícito con ese fallo.

Las proporciones del conjunto están fijadas por diseño y no representan frecuencias reales. Sin facturas reales, tráfico simultáneo, rectificación automática ni estimaciones económicas.

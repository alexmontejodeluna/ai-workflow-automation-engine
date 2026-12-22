# Dinámica de 25 minutos · ¿Reenviarías esta factura?

**Destinatarios** · Equipos de administración y estudiantes de IA aplicada. Solo hace falta un navegador. Se puede hacer también en papel con las dos tablas de abajo.

**Objetivo** · Al terminar, cada pareja debe identificar un envío duplicado, detectar un cambio de desglose con total constante y elegir un control adecuado a partir de los resultados.

[Iniciar el ejercicio](https://htmlpreview.github.io/?https://raw.githubusercontent.com/alexmontejodeluna/ai-workflow-automation-engine/180bc8909d46b9414bcf20e8dbc96069e2cfc968/examples/invoice_reread/index.html) · [Descargar HTML para usar sin conexión](https://raw.githubusercontent.com/alexmontejodeluna/ai-workflow-automation-engine/180bc8909d46b9414bcf20e8dbc96069e2cfc968/examples/invoice_reread/index.html) · [Volver a la guía](README.md)

## 1. Votación individual · 4 min

El sistema ya ha enviado A, la primera fila que contenía importes. La regla nueva propone B, la fila que lleva la etiqueta FACTURA. El identificador de documento y el proveedor se conservan. La clave actual utiliza esos dos datos y el total con dos decimales.

| Documento | Propuesta | Base | IVA | Total |
|---|---|---:|---:|---:|
| F-01 | A · Oferta | 100,00 € | 21,00 € | 121,00 € |
| F-01 | B · Factura | 110,00 € | 23,10 € | 133,10 € |
| F-02 | A · Oferta | 100,00 € | 21,00 € | 121,00 € |
| F-02 | B · Factura | 110,00 € | 11,00 € | 121,00 € |

Antes de abrir la aplicación, escribe cuántos asientos esperas por documento si reenvías B. ¿Qué IVA quedará registrado en F-02?

## 2. Simulación por parejas · 8 min

- Una persona opera el sistema y otra actúa como responsable de contabilidad. Abrid **Cambia el total** y **Cambia el IVA** con **Reenviar A y B**. Contrastad el resultado con vuestra predicción.
- Repetid con **Revisar después** y **Comparar antes**. Anotad cuál de las dos acciones deja un asiento incorrecto pendiente de conciliación.
- Elegid **Falla el OCR** y localizad el espacio que interrumpe el importe. Abrid **Solo etiqueta B**. ¿Hay información suficiente para contabilizar con el lector actual?

## 3. Decisión ante dirección · 8 min

Solo hay capacidad para comprobar **cuatro documentos** del lote antes del cierre. Se puede aplazar un documento sin resolver. El equipo quiere evitar cualquier asiento erróneo.

Entregad una recomendación de cuatro frases que indique la estrategia, cuántos documentos pasarían automáticamente, cuántos quedarían pendientes y qué tendría que comprobar una persona antes de adoptar esta regla en otro proveedor. Incluid una condición concreta para detener el piloto.

## 4. Puesta en común · 5 min

Dos parejas intercambian sus respuestas y puntúan con la misma rúbrica. Si hay una diferencia de dos puntos o más en la nota total, el equipo docente contrasta la evidencia de cada criterio antes de cerrar las notas. Conservad una decisión común y un ejemplo para el siguiente grupo.

| Criterio | 0 puntos | 1 punto | 2 puntos |
|---|---|---|---|
| Diagnóstico | Confunde los dos resultados | Describe un caso bien | Explica los dos y la clave utilizada |
| Decisión | Omite el límite de revisión | Da una cifra sin justificar | Cuantifica envíos y pendientes frente al límite |
| Control | Propone reenviar a ciegas | Pide revisión sin concretar | Identifica el asiento previo y qué dato contrastar |
| Generalización | Extrapola al negocio real | Reconoce que hay simulación | Propone una prueba externa y un criterio de parada |

<details><summary><strong>Solución y ejemplos de corrección para docentes</strong></summary>

F-01 acaba con dos asientos al cambiar el total. F-02 conserva el primer asiento con 21 € de IVA aunque correspondían 11 €. Detectar un cambio una vez contabilizado exige consultar el estado del ERP y conservar ambas lecturas para conciliación. No se debe corregir automáticamente mediante otro envío.

En F-31 y F-34 el OCR escribió `798 .60`. El analizador espera un importe continuo. En un flujo real conviene comprobar el original y unificar formatos únicamente después de validar la regla con controles negativos.

**Ejemplo de 8/8**, acompañado del diagnóstico anterior. «Con estas plantillas usaría la fila FACTURA y verificaría los dos importes ilegibles, dentro de las cuatro revisiones disponibles. Se registrarían 34 documentos automáticamente. Antes de probar otras plantillas, cotejaría IVA, base y total con originales independientes y comprobaría si existe un asiento previo. Detendría el piloto ante el primer asiento duplicado o con desglose incorrecto».

**Ejemplo de 3/8**. «Si cambia el total, F-01 se registra dos veces. Miraría los dos casos raros y comprobaría los datos. Es una simulación». Aporta un diagnóstico parcial, una revisión genérica y una limitación. No escoge una estrategia ni la compara con el límite.

La comparación previa de A y B exige 13 revisiones. Si se hacen cuatro, quedan nueve pendientes. Es defendible aplazar esos nueve si se justifica un riesgo adicional en las plantillas. El resultado depende del diseño del lote y no predice la eficacia de nuevas reglas.

</details>

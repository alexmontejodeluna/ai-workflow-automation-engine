# CRM ↔ ERP · ¿Y si el cliente aún no existe?

**[Abrir simulador](https://htmlpreview.github.io/?https://raw.githubusercontent.com/alexmontejodeluna/ai-workflow-automation-engine/a267eabc3424a2535010f685c55f8cee90e74a6d/examples/crm_linkage/index.html)** · [Resultados agregados](results.json) · [Pruebas y reproducción](https://github.com/alexmontejodeluna/ai-workflow-automation-engine/actions/runs/49066051547) · [Protocolo previo](https://github.com/alexmontejodeluna/ai-workflow-automation-engine/tree/99af529fb574a90dcc3b541463342f8f7cd5cd29/examples/crm_linkage)

¿Qué ocurre al subir el umbral que permite relacionar un cliente con una ficha de facturación? En el simulador deja el **20 %** de altas, pulsa **Probar 0 puntos** y después **Probar 2 puntos**. Mira la columna de enlaces falsos en las dos últimas filas.

## La primera decisión es si hay pareja

Simulé una importación de 2.000 fichas del CRM. Oculté 400 clientes en el ERP para que una de cada cinco fichas no tuviera destino válido. Cada fila de la tabla cuenta las mismas 2.000 entradas. Los aciertos son enlaces correctos. Los casos sin candidato también van a revisión.

| Estrategia inicial | Enlaces correctos | Enlaces falsos | A revisión |
| --- | ---: | ---: | ---: |
| Mejor candidato disponible | 1.590 | 399 | 11 |
| Nombre, apellido y código postal exactos y únicos | 604 | 0 | 1.396 |
| Modelo con umbral de validación (−4), margen y control de conflictos | 1.520 | 1 | 479 |

En la primera fila, **393 de los 399 errores** corresponden a clientes sin pareja en el ERP. Cuando el directorio estaba completo, esta estrategia produjo 10 errores. La clave exacta fue la más conservadora. Con el umbral aprendido en validación, 399 de las 479 revisiones eran altas simuladas y 80 eran clientes ya registrados. La salida de revisión requiere comprobar si corresponde vincular, dar de alta o pedir más información.

## Cómo un filtro más estricto desbloqueó un error

El siguiente análisis es **exploratorio**. Tras examinar la evaluación original, comprobé los cambios de decisión por ficha y programé una segunda forma de tratar los conflictos. No elegí un nuevo umbral de producción con estos resultados.

| Política de conflictos con el mismo 20 % de altas | Umbral | Correctos | Falsos | A revisión |
| --- | ---: | ---: | ---: | ---: |
| Recalcular tras filtrar | 0 | 1.535 | 1 | 464 |
| Recalcular tras filtrar | 2 | 1.499 | 2 | 499 |
| Conservar los conflictos iniciales | 0 | 1.500 | 1 | 499 |
| Conservar los conflictos iniciales | 2 | 1.452 | 0 | 548 |

Al subir de 0 a 2 el umbral, **51** enlaces dejaron de aceptarse, incluido el único falso. Al mismo tiempo se aceptaron **16** que antes estaban en revisión. Dos de esos 16 eran falsos.

Un ejemplo observado, con puntuaciones redondeadas, ayuda a entenderlo. Dos fichas propusieron el mismo destino con **1,062 y 3,515 puntos**. Con el corte en 0, el destino estaba en disputa. Con el corte en 2 desapareció la primera propuesta y se aceptó la segunda. Era incorrecta. Las puntuaciones son sumas de indicios en escala logarítmica.

En [audit.py](audit.py) se conserva el veto de los conflictos detectados en el límite inferior de −4. Para un mismo lote y modelo, subir el corte solo puede quitar enlaces. Con el corte en 2, esta variante dejó 49 casos más pendientes que el filtro original y no produjo errores observados en este lote. Haría falta una evaluación independiente para estimar el riesgo futuro.

## Integración sin cambiar los datos de origen

1. [linkage.py](linkage.py) normaliza cinco campos, genera candidatos y suma pesos aprendidos de pares etiquetados. Para cada campo distingue ausencia de datos, igualdad, similitud de bigramas y discrepancia. Las frecuencias se suavizan sumando uno por nivel. La puntuación suma logaritmos en base dos de la razón entre frecuencias de parejas y no parejas. Los campos pueden estar correlacionados. La suma no es una probabilidad calibrada.
2. [evaluate.py](evaluate.py) separa las entidades antes de comparar. Las claves del CRM y ERP tienen espacios distintos. Los identificadores cruzados sirven para crear las cohortes y medir el resultado. El primer método, deliberadamente simple, acepta el primer candidato incluso en empates y permite reutilizar un destino. Es una referencia de riesgo. El modelo con filtro exige tres puntos de ventaja y que el destino no esté disputado por otras propuestas que superen ambos filtros.
3. [staging.py](staging.py) guarda las decisiones del umbral de validación en una tabla SQLite temporal. No se toca ningún CRM ni ERP real. El programa comprueba las 2.000 decisiones de cada escenario y vuelve a presentar el lote. Repetirlo no añade filas. Una clave en conflicto cancela la transacción completa. Una repetición con datos distintos se rechaza.
4. Antes de usarlo con datos reales, contrastaría las propuestas en paralelo con decisiones verificadas, mediría la carga de revisión y comprobaría si la relación uno a uno se cumple. Los datos son sintéticos y las ausencias se simulan por hash. Otras distribuciones, hogares que comparten dirección o varias cuentas por cliente pueden cambiar los resultados. Los cuatro escenarios reutilizan la misma muestra.

## Protocolo previo a la evaluación

Queremos decidir qué fichas del CRM se pueden vincular al ERP y cuáles necesitan revisión. No escribimos en ningún sistema de clientes. Los datos son sintéticos y proceden de [FEBRL 4A y 4B](https://recordlinkage.readthedocs.io/en/latest/ref-datasets.html) de Peter Christen, distribuidos con [recordlinkage 0.16](https://pypi.org/project/recordlinkage/0.16/). El programa solo lee los dos CSV de la distribución verificada. Se publican recuentos agregados.

- Las 5.000 parejas originales se separan por entidad. Se usan 2.000 para aprender pesos de coincidencia, 1.000 para elegir un umbral y 2.000 para evaluar.
- La ficha modificada simula el CRM. Para representar nuevas altas ocultamos solo el 20 % del directorio original del ERP. Medimos también el 0 %, el 10 % y el 40 % con los mismos clientes de prueba.
- Candidatos con al menos un campo presente idéntico. El modelo aprende razones de verosimilitud para cinco campos. Ni los identificadores de origen, ni la fecha de nacimiento ni el número de seguridad social se usan como señales.
- Comparamos elegir el primer candidato disponible por puntuación, exigir una clave exacta única (nombre, apellido y código postal) y permitir que el modelo se abstenga. La última política exige una ventaja mínima de tres puntos, además del umbral. Las dos políticas conservadoras dejan en revisión las colisiones.
- En validación al 20 % elegimos el umbral que recupera más parejas correctas sin enlaces falsos observados. Si hay empate gana el menor umbral. El umbral queda fijo para los cuatro escenarios de prueba.
- Publicamos enlaces correctos, enlaces falsos y fichas pendientes de revisión. Separamos los errores sobre altas nuevas de los que afectan a clientes que sí tienen pareja. No asumimos que la revisión sea gratuita ni que resuelva todas las dudas.

## Reproducción con Python 3.12

```bash
python -m unittest -v
python -m pip download --only-binary=:all: --require-hashes --no-deps -r data.txt
python evaluate.py recordlinkage-0.16-py3-none-any.whl --verify results.json
node check.cjs
```

La última comprobación requiere Node.js 18 o posterior. [check.cjs](check.cjs) coteja los 720 recuentos de la interfaz con los resultados publicados. También se puede abrir [index.html](index.html) en local sin instalar nada. El simulador consulta resultados precalculados. No sube archivos ni procesa fichas de visitantes.

## Reproducibility note

This simulated CRM–ERP import uses the synthetic FEBRL 4 benchmark. The original held-out result uses a threshold chosen on validation only. The collision-preserving variant was developed after inspecting test errors and needs fresh evaluation. No live customer database is connected. [Original run](https://github.com/alexmontejodeluna/ai-workflow-automation-engine/actions/runs/49065624870) · [Collision analysis and SQLite replay](https://github.com/alexmontejodeluna/ai-workflow-automation-engine/actions/runs/49065776094).

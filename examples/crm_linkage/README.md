# CRM ↔ ERP · ¿Y si el cliente aún no existe?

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
python evaluate.py recordlinkage-0.16-py3-none-any.whl --save results.json
```

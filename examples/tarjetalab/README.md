# TarjetaLab · Pruebas de pago con Stripe

**[Abrir TarjetaLab](https://htmlpreview.github.io/?https://raw.githubusercontent.com/alexmontejodeluna/ai-workflow-automation-engine/ca894122986d02ddebb787b57ca47e7a71e0c265/examples/tarjetalab/index.html)** · [Código completo](index.html) · [Pruebas automatizadas](test.cjs) · [Resultados en GitHub Actions](https://github.com/alexmontejodeluna/ai-workflow-automation-engine/actions/runs/49008841913)

¿Cómo se comporta tu aplicación cuando un cliente intenta pagar y le faltan fondos? TarjetaLab prepara datos ficticios para reproducir ese caso y otros seis en un formulario conectado al entorno de pruebas de Stripe. Funciona en español, en escritorio y móvil.

## Prueba rápida

1. Abre la demo y selecciona **Fondos insuficientes**. La tarjeta de prueba cambia a la Visa asignada a este caso.
2. Pulsa **Generar tarjeta**. Copia los campos de la vista previa en tu formulario de pruebas. Utiliza únicamente el entorno de pruebas de Stripe.
3. Comprueba en tu aplicación que el pedido siga pendiente, que el carrito conserve sus artículos y que se pueda elegir otro medio de pago.
4. Cambia a **Pago aprobado** y comprueba que un segundo intento termine con una sola confirmación de pedido.

Para utilizarla sin conexión, descarga [index.html](https://raw.githubusercontent.com/alexmontejodeluna/ai-workflow-automation-engine/ca894122986d02ddebb787b57ca47e7a71e0c265/examples/tarjetalab/index.html) y abre el archivo en el navegador. La demo enlazada utiliza HTMLPreview para visualizar esta versión de GitHub.

## Matriz de pruebas manuales para un checkout

| Escenario | Comportamiento que conviene comprobar en tu integración |
| --- | --- |
| Pago aprobado | Una sola confirmación de pedido. Prueba también el número de 15 dígitos y el CVC de cuatro cifras de American Express. |
| Autenticación 3D Secure | El pedido se mantiene pendiente hasta completar el reto. Comprueba también qué ocurre al cancelarlo. |
| Fondos insuficientes | El carrito se conserva y permite elegir otro medio de pago. |
| Pago rechazado | La interfaz ofrece una alternativa sin mostrar datos internos del procesador. |
| Tarjeta caducada | La aplicación invita a actualizar el método de pago. Introduce una fecha futura para que Stripe simule el rechazo. |
| CVC incorrecto | El mensaje ayuda a revisar el código de seguridad sin mostrar su valor. |
| Error de procesamiento | Comprueba el estado del intento antes de reintentar para evitar duplicados. |

## Datos y exportación

- **Cuatro marcas** para pagos aprobados. Visa, Mastercard, American Express y Discover. Los otros seis escenarios emplean ejemplos Visa. Son diez combinaciones admitidas.
- **De 1 a 50 registros por tanda.** El número está fijado por Stripe para cada caso. Cambian el titular ficticio, el vencimiento futuro y el CVC. Puede haber valores repetidos.
- Pulsa un campo para copiarlo, recupera una fila de la lista o exporta todo a JSON o CSV. En una hoja de cálculo importa las columnas como texto para conservar los ceros iniciales y evitar redondear números largos.
- El archivo HTML es autónomo. La lista se mantiene en memoria hasta recargar. Los datos copiados al portapapeles y los archivos descargados quedan bajo tu control.

## Qué comprueban las pruebas

Con Node.js 20 o posterior, ejecuta desde esta carpeta el siguiente comando.

```sh
node --test test.cjs
```

[El resultado registrado en GitHub Actions](https://github.com/alexmontejodeluna/ai-workflow-automation-engine/actions/runs/49008841913) incluye **12 pruebas superadas**. Diez generan 50 registros cada una con la misma lógica que utiliza la interfaz. Comprueban el catálogo, el formato, la caducidad y las exportaciones CSV y JSON. Las otras dos validan combinaciones incompatibles, límites y ceros iniciales.

Son **500 registros sintéticos**. La herramienta prepara datos de entrada. Las comprobaciones de carrito, pedidos y autenticación de la tabla corresponden a la integración que quieras evaluar. TarjetaLab no llama a la API de Stripe, no acepta tarjetas reales y no realiza cobros.

[Documentación oficial de Stripe para pruebas](https://docs.stripe.com/testing?locale=es-ES) · [Alejandro Montejo de Luna](https://github.com/alexmontejodeluna)

---
title: "Cinco propuestas de exposición con enfoque de negocio"
subtitle: "Bitácora 2 · Estructuras de búsqueda: Hash, AVL y B+"
author: "Equipo 2"
date: "16 de noviembre de 2026"
lang: es
---

# Propósito de la exposición

Convencer a la profesora del valor empresarial de las estructuras de búsqueda estudiadas en la Bitácora 2, sin convertir la exposición en una explicación de código, fórmulas o pseudocódigo. La idea central es que elegir cómo organizar la información influye en la velocidad de atención, la capacidad de crecimiento y la calidad de las decisiones.

**Mensaje rector:** No vendemos una estructura de datos; vendemos la capacidad de encontrar la información adecuada cuando el negocio la necesita.

Las propuestas siguientes son escenarios de aplicación, no implementaciones empresariales demostradas por el informe. Los beneficios deberán validarse mediante un piloto y métricas de negocio.

# 1. Cada segundo cuenta: búsquedas rápidas que protegen la venta

**Sector:** Comercio electrónico y atención al cliente.

## La historia que abre la presentación

“Una persona quiere comprar, pero el sistema tarda en encontrar el producto. ¿De qué sirve atraer clientes si no podemos atenderlos cuando están listos para decidir?”

## Problema de negocio

Consultar un producto por su código, validar un pedido o recuperar la información de un cliente son tareas repetitivas. Cuando estas consultas se vuelven lentas, generan esperas y fricción en la operación.

## Propuesta de valor

Usar una tabla Hash para localizar registros mediante una clave exacta, como el identificador de producto o pedido. Explicación sencilla: es como conocer el casillero donde está guardado un documento en lugar de revisar todo el archivo.

## Qué le vendemos a la profesora

Una operación con menos tiempo de espera en consultas frecuentes. Hash es una buena candidata cuando sabemos exactamente qué registro buscamos y no necesitamos recorrer los datos en orden.

## Ejemplo para exponer

Una persona consulta el estado del pedido 4821. El objetivo no es revisar todos los pedidos, sino encontrar directamente el correspondiente a ese identificador.

## Indicadores para evaluar un piloto

- Tiempo de respuesta de la consulta por identificador.
- Consultas atendidas por segundo bajo carga representativa.
- Tiempo total de resolución de una solicitud de atención.

**Límite que conviene reconocer:** Hash no mantiene los datos ordenados; buscar todos los pedidos de una semana requiere otra estrategia. Su rendimiento también depende de cómo se distribuyen las claves.

**Frase de cierre:** “Encontrar antes la información permite atender antes al cliente.”

# 2. Crecer sin perder el control: información ordenada para una operación predecible

**Sector:** Gestión de inventarios y catálogos empresariales.

## La historia que abre la presentación

“Administrar mil productos parece sencillo. El verdadero reto aparece cuando el catálogo crece y debemos seguir encontrando cada artículo sin perder el orden.”

## Problema de negocio

Un negocio incorpora y retira productos continuamente. Además de localizar un artículo, puede necesitar recorrer códigos ordenados o encontrar el registro inmediatamente anterior o posterior a uno dado.

## Propuesta de valor

Usar un árbol AVL para mantener la información ordenada y equilibrada mientras cambia. Explicación sencilla: es un archivo que reorganiza sus divisiones para que ninguna sección se vuelva desproporcionadamente difícil de consultar.

## Qué le vendemos a la profesora

Previsibilidad en la búsqueda y orden útil para la operación. Su valor no consiste en ganar siempre una carrera de velocidad, sino en evitar que una organización desfavorable de los registros deteriore la búsqueda.

## Ejemplo para exponer

Un catálogo cambia diariamente. El equipo debe localizar un código y consultar los códigos vecinos sin ordenar de nuevo el catálogo después de cada actualización.

## Indicadores para evaluar un piloto

- Tiempo de búsqueda mientras aumenta el catálogo.
- Tiempo de actualización de registros.
- Tiempo necesario para recorrer una sección ordenada del catálogo.

**Límite que conviene reconocer:** Mantener el equilibrio tiene un costo de actualización. Si solo se busca por identificador exacto, Hash puede ser una alternativa más conveniente.

**Frase de cierre:** “El crecimiento no debería convertir la información en desorden.”

# 3. Del dato aislado al panorama completo: consultas por períodos para decidir mejor

**Sector:** Finanzas, ventas y sistemas de información empresarial.

## La historia que abre la presentación

“Gerencia no siempre pregunta por una sola venta. Pregunta qué ocurrió durante un mes, en una sucursal o entre dos fechas.”

## Problema de negocio

Las consultas de negocio suelen solicitar conjuntos de registros relacionados, no únicamente un dato individual. Revisar transacciones de un período exige recorrer un tramo ordenado de información.

## Propuesta de valor

Usar un árbol B+ como estructura orientada a localizar el inicio de un intervalo y recorrer sus registros consecutivos. Explicación sencilla: en un archivo organizado por fechas, encontramos dónde empieza el mes y continuamos hasta donde termina.

## Qué le vendemos a la profesora

Acceso eficiente a segmentos de información para alimentar reportes y análisis. B+ es especialmente relevante en sistemas que trabajan con almacenamiento por bloques, como muchos índices de bases de datos.

## Ejemplo para exponer

Recuperar las transacciones del 1 al 30 de septiembre para elaborar un reporte. La estructura ayuda a recuperar los registros; el cálculo de totales y la interpretación del reporte son pasos adicionales.

## Indicadores para evaluar un piloto

- Tiempo para recuperar un intervalo de transacciones.
- Cantidad de registros recuperados por consulta.
- Lecturas de almacenamiento, cuando el piloto incluya acceso real a disco.

**Límite que conviene reconocer:** Las pruebas descritas en el informe se realizaron en memoria. No demuestran por sí solas una ventaja medida en disco ni garantizan que B+ sea siempre la opción más rápida.

**Frase de cierre:** “La información genera valor cuando podemos consultar el período completo, no solo un registro.”

# 4. Una empresa, tres necesidades: la estructura correcta para cada decisión

**Sector:** Empresa comercial con ventas, inventario y reportes.

## La historia que abre la presentación

“¿Contrataríamos a la misma persona para vender, administrar inventarios y auditar cuentas? Con las estructuras de búsqueda ocurre algo parecido: cada una tiene una especialidad.”

## Problema de negocio

Elegir una sola estructura por ser la más rápida en una prueba puede ser una mala decisión si la empresa necesita resolver consultas distintas.

## Propuesta de valor

Presentar Hash, AVL y B+ como tres alternativas complementarias que se seleccionan según la pregunta del negocio.

| Necesidad empresarial | Alternativa candidata | Valor que se busca |
|---|---|---|
| Encontrar un pedido por su identificador | Hash | Acceso directo a un registro |
| Mantener un catálogo ordenado y cambiante | AVL | Orden y búsqueda predecible |
| Recuperar operaciones entre dos fechas | B+ | Recorrido eficiente de intervalos |

## Qué le vendemos a la profesora

Criterio de decisión, no una tecnología favorita. La propuesta muestra que el equipo entiende por qué existen distintas estructuras y cómo relacionarlas con necesidades reales.

## Ejemplo para exponer

Durante una jornada, una tienda necesita encontrar un pedido, recorrer su catálogo ordenado y recuperar las ventas del mes. Las tres tareas pertenecen al mismo negocio, pero no plantean la misma pregunta.

## Indicadores para evaluar un piloto

- Tiempo de respuesta por tipo de consulta.
- Consumo de memoria de cada alternativa.
- Costo de mantener actualizados los datos y sus índices.

**Límite que conviene reconocer:** Combinar estructuras agrega mantenimiento y exige conservar la consistencia. La presentación propone un criterio de selección, no obliga a desplegar las tres en todos los sistemas.

**Frase de cierre:** “La mejor estructura no es la que gana todas las pruebas, sino la que responde a la pregunta correcta.”

# 5. Antes de comprar más servidores: organizar mejor para aprovechar los recursos

**Sector:** Dirección de tecnología y gestión de operaciones.

## La historia que abre la presentación

“Cuando un sistema se vuelve lento, la primera reacción suele ser comprar más capacidad. ¿Y si parte del problema está en cómo buscamos la información?”

## Problema de negocio

Una búsqueda inadecuada puede consumir recursos y alargar procesos. Aumentar infraestructura sin revisar el acceso a los datos puede tratar el síntoma y no la causa.

## Propuesta de valor

Evaluar Hash, AVL y B+ frente a las consultas reales antes de decidir una ampliación de infraestructura. La propuesta no promete eliminar inversiones, sino aportar evidencia para decidir mejor.

## Qué le vendemos a la profesora

Una inversión pequeña y controlada en evaluación técnica, vinculada a productividad y uso de recursos. El equipo propone medir antes de gastar.

## Ejemplo para exponer

Seleccionar una consulta frecuente, medir su comportamiento actual y compararlo con una estructura adecuada. Si mejora, estimar el impacto en la operación completa y el costo de implementar el cambio.

## Indicadores para evaluar un piloto

- Tiempo de respuesta antes y después.
- Memoria y procesamiento utilizados.
- Costo de implementación y mantenimiento.
- Impacto en el tiempo total del proceso empresarial.

**Límite que conviene reconocer:** Un microbenchmark no demuestra un ahorro económico. También pueden existir cuellos de botella en la red, la base de datos, la aplicación o el almacenamiento.

**Frase de cierre:** “Antes de comprar más capacidad, comprobemos si estamos aprovechando la que tenemos.”

# Recomendación para la exposición

**Elegir la propuesta 4: “Una empresa, tres necesidades”.** Es la que mejor permite presentar las tres estructuras de la Bitácora 2 dentro de una historia empresarial única, sin forzar una ganadora universal.

La propuesta 1 funciona si se busca una apertura cercana y comercial. La propuesta 3 destaca para una audiencia interesada en reportes y decisiones gerenciales. La propuesta 5 sirve para una presentación orientada a inversión y eficiencia.

## Guion sugerido para ocho minutos

| Tiempo | Contenido | Mensaje |
|---|---|---|
| 0:00–1:00 | Presentar la empresa y sus tres preguntas | Un mismo negocio necesita búsquedas diferentes |
| 1:00–2:30 | Pedido por identificador: Hash | Encontrar directamente lo que ya sabemos identificar |
| 2:30–4:00 | Catálogo ordenado: AVL | Crecer conservando orden y previsibilidad |
| 4:00–5:30 | Ventas de un período: B+ | Recuperar conjuntos de registros relacionados |
| 5:30–7:00 | Comparación y evidencia de la bitácora | La elección depende de la consulta y el entorno |
| 7:00–8:00 | Propuesta de piloto y cierre | Decidir con evidencia, no por preferencia tecnológica |

## Apertura lista para decir

“Profesora, hoy no queremos venderle tres nombres de informática. Queremos mostrarle cómo una empresa puede encontrar un pedido, mantener ordenado su catálogo y recuperar las ventas de un período. Son tres necesidades cotidianas, pero no se resuelven de la misma manera. Nuestra propuesta es elegir la herramienta adecuada para cada una.”

## Cierre listo para decir

“Hash nos ayuda cuando conocemos el identificador exacto; AVL aporta orden y equilibrio; B+ facilita recorrer intervalos y tiene un diseño apropiado para almacenamiento por bloques. No proponemos usar todo en todas partes. Proponemos elegir según la necesidad, medir el resultado y justificar la decisión con valor para el negocio.”

# Cómo utilizar la evidencia del informe sin sobreprometer

El documento de la Bitácora 2 reporta pruebas en Python, en memoria, con tamaños de hasta un millón de claves. Sus resultados pueden presentarse como evidencia experimental de ese entorno, no como resultados medidos en una empresa real.

- Explicar la tendencia observada, no llenar las diapositivas con nanosegundos.
- Separar el rendimiento de una operación del tiempo total que percibe el cliente.
- No convertir una diferencia de búsqueda en un porcentaje de ventas o ahorro sin medición adicional.
- No afirmar que B+ fue probado en disco: el informe describe mediciones en memoria.
- No presentar “más rápido” como sinónimo de “mejor para cualquier necesidad”.

**Nota de alcance:** Para elaborar estas propuestas se leyó el informe proporcionado; no se ejecutaron ni auditaron sus scripts o mediciones. Los escenarios y los indicadores empresariales son propuestas para la exposición.

# Preguntas posibles de la profesora

**¿Cuál es la mejor estructura?**

Depende de la consulta: identificador exacto, información ordenada o intervalo de registros. También importan la memoria, las actualizaciones y el almacenamiento.

**¿Por qué no usar Hash para todo si es rápida?**

Porque encontrar una clave exacta no es lo mismo que recorrer datos ordenados o recuperar un intervalo. La velocidad debe evaluarse junto con la función requerida.

**¿Dónde está el beneficio económico?**

En la posibilidad de reducir esperas y utilizar mejor los recursos. El monto del beneficio debe demostrarse en un piloto, considerando el proceso completo y el costo del cambio.

**¿Qué están pidiendo que se apruebe?**

Un piloto acotado: seleccionar una consulta empresarial, comparar alternativas con datos representativos y decidir según tiempo de respuesta, recursos utilizados y costo de mantenimiento.

# Fuente

Equipo 2. Informe Bitácora 2: Estructuras de Búsqueda (Hash, Árboles AVL y Árboles B+). Documento proporcionado: Equipo_2_Bitacora2.docx.

# Arquitectura y mapa del código

Guía para ubicarse rápido: qué es cada carpeta, qué hace cada pantalla y dónde tocar para cada tipo de cambio.

## 1. En una frase

El navegador muestra las pantallas (React), le pide datos a un servidor (FastAPI) y el servidor los guarda en una base de datos (PostgreSQL). Para el dictado, el servidor consulta a dos servicios de IA.

```
 NAVEGADOR                       SERVIDOR                          BASE DE DATOS
 frontend/src                    backend/
 ┌───────────────┐   HTTP/JSON   ┌──────────────────────────┐      ┌────────────┐
 │ pages/        │ ────────────> │ main.py    ¿tiene permiso?│      │ PostgreSQL │
 │ components/   │               │ routers/   ¿qué se pide?  │ ───> │            │
 │ services/api  │ <──────────── │ schemas.py ¿datos válidos?│ <─── │ models.py  │
 └───────────────┘               │ services/  reglas e IA    │      └────────────┘
         ▲                       └────────────┬─────────────┘
         └── avisos en vivo (SSE) ──┘         ├──> Deepgram (voz a texto)
                                              └──> OpenAI   (texto a campos)
```

Son dos programas separados: el **frontend** nunca toca la base de datos; todo pasa por el **backend**, que es donde de verdad se controlan los permisos.

## 2. Carpetas principales

| Carpeta o archivo | Qué es |
|---|---|
| `backend/` | El servidor (Python, FastAPI) |
| `frontend/` | Las pantallas (React, TypeScript, Ant Design) |
| `docs/` | Documentación |
| `demos/` | Piezas para grabar videos del sistema. No es parte del programa |
| `herramientas/` | Arranque local: `base-local.ps1` (base de datos) y `servidor.py` (servidor que se reinicia al guardar) |
| `.vscode/` | Configuración de VS Code: tareas, depuración y pruebas |
| `.github/workflows/` | Pruebas automáticas en GitHub |
| `iniciar_demo.bat` | Abre la clínica ficticia con un doble clic |

## 3. Backend

| Archivo o carpeta | Para qué sirve |
|---|---|
| `main.py` | Punto de entrada. Revisa la sesión y el rol en cada petición, registra la actividad, conecta los routers y tiene las rutas de IA (`/api/transcribe`, `/api/procesar-historia`, `/api/procesar-receta`) |
| `models.py` | Las **tablas** de la base. Una clase = una tabla |
| `schemas.py` | La **forma de los datos** que entran y salen, y sus validaciones (Pydantic) |
| `database.py` | La conexión. `get_db` abre una sesión por petición y la cierra al final |
| `routers/` | Las **rutas** de la API, un archivo por módulo |
| `services/` | Reglas del negocio e IA que no dependen de una ruta |
| `core/` | Piezas comunes: configuración, seguridad, permisos, hora de Perú |
| `alembic/versions/` | **Migraciones**: el historial de cambios de la base |
| `tests/` | Pruebas (pytest) |
| `scripts/` | Tareas sueltas: datos de la demo, respaldo, instalar otra clínica |
| `prestart.py`, `Procfile`, `railway.json` | Arranque en el servidor publicado; aplica las migraciones pendientes |

### Routers

| Archivo | Qué maneja |
|---|---|
| `auth.py` | Iniciar sesión |
| `usuarios.py` | Personal, roles y perfil del doctor |
| `clientes.py`, `etiquetas.py` | Dueños y sus etiquetas |
| `pacientes.py` | Mascotas, historias clínicas, recetas, documentos, vacunas y demás registros |
| `citas.py` | Turnos, choques de horario y avisos en vivo |
| `tratamientos.py` | Seguimiento de los medicados |
| `productos.py`, `servicios.py`, `inventario.py` | Catálogo, stock y carga por dictado |
| `ventas.py` | Ventas, pagos, borradores y anulaciones |
| `dashboard.py` | Inicio, cierre de caja, reportes y vacunas por avisar |
| `mi_panel.py` | Pantalla inicial del veterinario |
| `asistencia.py`, `actividad.py`, `errores.py` | Marcaciones, bitácora y fallos registrados |
| `carnet.py` | Carnet público para el dueño |
| `busqueda.py`, `catalogos.py`, `configuracion.py`, `respaldo.py`, `gasto_ia.py` | Buscador, listas fijas, datos de la clínica, copia de datos y costo de la IA |
| `sus.py`, `tam.py`, `encuestas.py`, `evaluadores.py`, `evaluacion_ia.py`, `mediciones_*.py` | Mediciones de la tesis. Apagadas salvo con `MODULOS_TESIS=true` |

### Services

| Archivo | Qué hace |
|---|---|
| `transcription.py` | Manda el audio a Deepgram |
| `historia_extractor.py` | Pide a OpenAI que ordene el dictado en los campos y corrige fechas y rangos |
| `extractor_respaldo.py` | Llena los campos con reglas si OpenAI falla |
| `receta_extractor.py`, `inventario_extractor.py`, `servicio_extractor.py` | Lo mismo para recetas, inventario y servicios |
| `dictado_productos.py` | Entiende «dos amoxicilinas» sin usar IA |
| `seguridad_medicacion.py` | Alertas de alergia, especie, interacción y duplicados. Son reglas, no IA |
| `recetas.py`, `tratamientos.py` | Al guardar una consulta, arman la receta y el seguimiento |
| `agenda.py` | Decide si dos turnos se cruzan |
| `resumen_previo.py`, `carnet.py`, `vacunas_aplicadas.py` | Resumen de la mascota, carnet y vacunas |
| `vocabulario.py`, `vocabulario_clinico.py` | Palabras que se le enseñan al reconocimiento de voz |
| `uso_ia.py` | Anota cuánto se gasta en IA y aplica el tope diario |
| `soap_processor.py`, `estadistica.py`, `banco_evaluacion.py`, `calidad_voz.py` | Cálculos de la tesis |

### Core

`config.py` (variables de entorno), `security.py` (contraseñas y tokens), `deps.py` (`usuario_actual`, `solo_admin`), `cuentas.py` (sesión todavía válida), `ratelimit.py` (límite de intentos), `tiempo.py` (hora de Lima), `vacunas.py` (catálogo), `metricas_sistema.py` (medición del servidor).

## 4. Tablas principales

```
Cliente ──< Paciente ──< HistoriaClinica ──< Tratamiento
   │            │               └── Receta (máximo una por consulta)
   │            ├──< Cita
   │            ├──< RegistroClinico (vacunas, peso, estética…)
   │            └──< DocumentoPaciente
   └──< Venta ──< VentaItem >── Producto o Servicio
           └──< PagoVenta           └──< MovimientoInventario (kardex)

Usuario: firma historias, recetas y turnos; tiene Asistencia
```

`──<` significa «uno a muchos»: un cliente tiene varias mascotas. En el código, `Paciente` es la **mascota** y `Cliente` es el **dueño**.

## 5. Frontend

| Carpeta o archivo (`frontend/src/`) | Para qué sirve |
|---|---|
| `main.jsx` | Arranca React y aplica idioma y tema |
| `App.jsx` | **Las rutas**: qué pantalla abre cada dirección y quién puede entrar |
| `pages/` | Las pantallas, una por archivo |
| `components/` | Piezas reutilizables, agrupadas por módulo |
| `services/api.js` | **Todas las llamadas al servidor**: pone el token y convierte los fallos en mensajes |
| `core/navegacion.tsx` | El menú lateral |
| `core/color.ts`, `core/tema.ts`, `core/medidas.ts` | Colores, tema y tamaños |
| `hooks/` | Comportamientos reutilizables: grabar audio, dictar, refrescar datos |
| `utils/` | Funciones sin pantalla: dinero, citas, exportar, armar la historia clínica |
| `index.css` | Estilos generales |

### Pantallas

| Archivo en `pages/` | Dirección | Quién | Qué hace |
|---|---|---|---|
| `Login` | `/login` | Todos | Iniciar sesión |
| `Inicio` | `/` | Recepción | Resumen y pendientes del día |
| `PanelRecepcion` | `/recepcion` | Recepción | Mostrador: turnos, caja y stock |
| `MiPanel` | `/mi-panel` | Veterinario | Sus turnos, controles e historias |
| `Clientes` | `/clientes` | Ambos | Lista de dueños y mascotas |
| `DetalleCliente` | `/clientes/:id` | Ambos | Ficha del dueño: mascotas y ventas |
| `HistorialPaciente` | `/pacientes/:id/historial` | Ambos | Ficha de la mascota con sus pestañas |
| `HistoriasClinicas` | `/consultas/:id` | Ambos | Llenar una consulta, a mano o dictando |
| `Turnos` | `/turnos` | Ambos | Calendario |
| `Tratamientos` | `/tratamientos` | Ambos | Quién está medicado y a quién llamar |
| `Inventario` | `/inventario` | Recepción | Stock, vencimientos y pedidos |
| `Productos` | `/productos` | Recepción | Catálogo de productos y servicios |
| `Ventas` | `/ventas` | Recepción | Punto de venta e historial |
| `Caja` | `/caja` | Recepción | Arqueo y cierre del día |
| `Recordatorios` | `/recordatorios` | Recepción | A quién escribirle por WhatsApp |
| `Vacunacion` | `/vacunacion` | Recepción | Vacunas vencidas y próximas |
| `Reportes` | `/reportes` | Recepción | Ingresos y comparación con el periodo anterior |
| `Asistencia` | `/asistencia` | Recepción | Entradas y salidas del personal |
| `Actividad` | `/actividad` | Recepción | Quién hizo qué |
| `Usuarios`, `PerfilDoctor` | `/usuarios` | Recepción (el perfil, ambos) | Cuentas, datos de la clínica y perfil |
| `GastoIA`, `Errores` | `/gasto-ia`, `/errores` | Recepción | Costo de la IA y fallos |
| `Carnet` | `/carnet/:token` | Público | Lo que ve el dueño desde el enlace |
| `Mediciones` | `/mediciones` | Recepción | Tesis; apagada por defecto |

## 6. Qué pasa al hacer clic

### Guardar un cliente (el caso más simple)

1. `components/cliente/ClienteModal.tsx`: el formulario llama a `api.post('/api/clientes/', datos)`.
2. `services/api.js`: agrega el token y envía la petición.
3. `main.py`, `auth_middleware`: ¿el token es válido?, ¿el rol puede?
4. `schemas.py`, `ClienteCreate`: revisa documento, nombre y teléfono. Si algo falla, responde 422.
5. `routers/clientes.py`, `crear_cliente`: si el DNI ya existe responde 409; si no, guarda.
6. `schemas.py`, `ClienteOut`: define qué se devuelve.
7. `main.py`: anota «Registró un cliente» en la bitácora. La pantalla se actualiza.

### Dictar una consulta

1. `components/VoiceTextProcessor.tsx` envía el audio a `/api/transcribe` → `services/transcription.py` → Deepgram.
2. El texto va a `/api/procesar-historia` → `services/historia_extractor.py` → OpenAI. Si falla, entra `extractor_respaldo.py`.
3. `utils/historiaClinica.ts` (`mezclarDatosIA`) llena el formulario. **Una persona lo revisa.**
4. Al guardar, `crear_historia` en `routers/pacientes.py` crea la historia, agenda el próximo control, activa los tratamientos y arma la receta. Todo en una sola transacción: se guarda todo o nada.

### Cobrar una venta

`components/ventas/PuntoDeVenta.tsx` → `crear_venta` en `routers/ventas.py`: valida todo primero (mascota del dueño, stock, vencidos), comprueba que no sea un cobro repetido y recién entonces guarda la venta, descuenta stock y anota el kardex. El precio sale del catálogo, no de lo que mande el navegador.

### Agendar un turno

`components/turnos/AsistenteTurno.tsx` → `routers/citas.py`: un candado de Postgres por doctor evita que dos personas agenden la misma hora a la vez. Luego avisa a las demás pantallas abiertas por `/api/citas/stream`.

## 7. Permisos

| | Recepción (administra) | Veterinario |
|---|---|---|
| Clientes, mascotas, turnos | Sí | Sí |
| Llenar historias clínicas | Sí, indicando qué doctor atendió | Sí |
| Emitir recetas, anular consultas | No | Sí |
| Ventas, caja, reportes, stock, usuarios | Sí | No |

El control real está en el servidor: `auth_middleware` en `main.py` y `solo_admin` en `core/deps.py`. Ocultar un botón en la pantalla es solo comodidad.

## 8. Dónde tocar para cada cambio

| Quiero… | Archivos |
|---|---|
| Cambiar un texto o botón | Buscar el texto con **Ctrl+Shift+F** |
| Cambiar colores | `core/color.ts` y las variables `--color-brand-*` de `index.css` |
| Cambiar el menú | `core/navegacion.tsx` |
| Agregar una validación | `schemas.py`, más su prueba |
| Agregar una ruta | `routers/<módulo>.py` |
| Agregar un campo | `models.py` → migración → `schemas.py` → formulario → pantalla que lo muestra |
| Agregar una pantalla | `pages/Nueva.tsx` → `App.jsx` → `core/navegacion.tsx` |
| Cambiar permisos | `solo_admin` en la ruta, y `SoloAdmin` o `SoloVet` en `App.jsx` |

**Tres errores comunes**

- Una ruta fija como `/sin-mascotas` va **antes** de `/{cliente_id}`. Si no, FastAPI cree que «sin-mascotas» es un id y responde 422.
- Cambiar `models.py` no cambia la base: falta crear y aplicar la migración.
- Si el campo no está en `schemas.py`, se ignora sin dar error.

## 9. Trabajar con VS Code

1. **Archivo → Abrir carpeta** y elegir la raíz del proyecto. Aceptar «Confiar en los autores».
2. **Ctrl+Shift+B** enciende la base, el servidor y las pantallas.
3. Abrir <http://localhost:5180>. La API se puede probar en <http://localhost:8010/docs>.

| Para… | Cómo |
|---|---|
| Ver otras tareas | **Ctrl+Shift+P** → `Tasks: Run Task` |
| Abrir un archivo por nombre | **Ctrl+P** |
| Buscar en todo el proyecto | **Ctrl+Shift+F** |
| Ir a donde se define algo | **F12** (volver: **Alt+←**) |
| Ver los errores | **Ctrl+Shift+M** |
| Detener el código en una línea | Clic a la izquierda del número y **F5** → «Servidor con puntos de parada» |

Las pantallas cambian al guardar. El servidor se reinicia solo en unos segundos.

`iniciar_demo.bat` usa las pantallas **ya compiladas** y el mismo puerto del servidor (8010): no abrir ambos a la vez. Para ver un cambio desde el `.bat`, ejecutar antes la tarea «Compilar pantallas».

En esta carpeta, la terminal y las tareas apuntan a la base local aunque exista `backend/.env`. `servidor.py` necesita `watchfiles` (`pip install watchfiles`), que solo se usa para programar.

### Ver la base de datos

La tarea **«Consultar la base (solo lectura)»** abre `psql`, la consola de PostgreSQL. `\dt` lista las tablas, `\d clientes` muestra una tabla y `\q` sale. Cada consulta SQL termina en `;`. No permite cambiar datos.

### Agregar un campo a la base

1. Editar `models.py`.
2. Tarea **«Migración: crear»** y escribir qué cambia.
3. Leer el archivo nuevo de `alembic/versions/`: debe tener solo ese cambio.
4. Tarea **«Migración: aplicar»** (la pone en la demo y en la base de pruebas).

## 10. Decisiones de diseño

| Decisión | Motivo |
|---|---|
| Frontend y backend separados | Se cambian y publican por separado; la misma API sirve para otra aplicación |
| PostgreSQL | Relaciones, transacciones y candados: dinero, stock y agenda no pueden quedar a medias |
| Validar en el servidor | El navegador se puede manipular |
| La IA propone y una persona revisa | Un dato clínico equivocado es peligroso |
| Alertas de medicación con reglas | Deben dar siempre el mismo resultado y poder probarse |
| Anular en vez de borrar | Historias y ventas son documentos: queda quién, cuándo y por qué |
| Migraciones | Todas las bases quedan iguales y se puede volver atrás |

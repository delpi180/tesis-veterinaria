# Campos y tablas de Volki (revisado en account.volki.vet el 11/12/2026)

Solo estructura: sin datos de clientes ni de pacientes. `*` = obligatorio.
Regla del usuario: campos y tablas idénticos a Volki; cambia solo nuestro diseño y los agregados (IA).

## Cliente
Lista: Nombres, Pacientes, Teléfono, Dirección, Etiquetas. Filtros: Buscar, Etiquetas. Exportar .csv / .xlsx.
Formulario: Nombre*, Apellido*, Número de documento, Dirección, Ciudad, Teléfono, WhatsApp, Correo electrónico,
Etiquetas, Observaciones.
Ficha: pestañas Pacientes (Nombre, Especie/Grupo, Raza/Subgrupo, Edad, Estado, Próximo turno) y Ventas.

## Mascota
Lista general: Nombre, Información, Responsable, Próximo turno. Filtros: Buscar, Estado, Especie/Grupo, Raza/Subgrupo.
Formulario: Estado (Activo | Inactivo | Fallecido), Número de ficha, Nombre*, Especie/Grupo* (Otro, Canino, Felino),
Raza/Subgrupo, Tamaño (Miniatura, Pequeño, Mediano, Grande, Gigante), Pelaje (Corto, Medio, Largo), Color,
Sexo* (Hembra, Macho), Esterilizado, Fecha de nacimiento*, Número de chip, Grupo sanguíneo, Carácter, Observaciones.

## Pestañas de la ficha
Historia, Consultas, M. Complementarios, Vacunas, Antiparasitarios, Estética, Peso. Columna derecha: datos,
Responsable (Cambiar), Recordatorios (Nuevo: Evento*, Fecha del evento*, Hora del evento*, Días antes*).

| Pestaña | Columnas | Formulario |
|---|---|---|
| Consultas | Fecha, Motivo, Diagnóstico, Próximo control, Recordatorio | ver abajo |
| M. Complementarios | Fecha, Tipo, Laboratorio | Fecha*, Método*, Notas, Archivos adjuntos, Productos aplicados |
| Vacunas | Fecha, Producto, Válida hasta, Recordatorio | Fecha*, Vacuna*, Cantidad aplicada*, Lote, Validez (días), Observaciones, Productos aplicados |
| Antiparasitarios | Fecha, Producto, Válido hasta, Recordatorio | Fecha*, Antiparasitario*, Cantidad aplicada*, Validez (días), Observaciones, Productos aplicados |
| Estética | Fecha, Servicio, Válido hasta, Recordatorio | Fecha*, Servicio*, Validez (días), Observaciones, Productos aplicados |
| Peso | Fecha, Peso, Observación | Fecha*, Peso*, Observación |

Productos aplicados: Buscar*, Cantidad*; tabla Item, Cantidad.

## Consulta
- Fecha*, Motivo* (una línea, 100), Derivado por, Anamnesis
- Alimentación: Tipo (Casero, Balanceado, Mixto), A libre demanda, Cantidad (gr.), Veces al día, Observaciones
- Examen objetivo general: Mucosas (texto), Temperatura °C, Peso kg, Condición corporal (texto),
  Estado del sensorio (Alerta, Deprimido, Estuporoso, Comatoso), Hidratación (texto + Normal | Anormal | No explorado)
- Examen objetivo particular (texto + Normal | Anormal | No explorado): Piel, Ojos, Oidos, Sistema digestivo,
  Sistema cardiovascular, Sistema respiratorio, Sistema urinario, Sistema nervioso, Sistema linfático,
  Sistema locomotor, Sistema reproductor
- Diagnóstico
- Tratamiento/Indicaciones: Indicaciones; Rp./ (Rp.* texto, Dosis, Frecuencia número + horas|días|semanas|meses,
  Duración número + días|semanas|meses, Tratamiento crónico); botones Enviar y Descargar
- Observaciones, Próximo control (Configurar recordatorio), Productos aplicados
- No tiene vacunas dentro de la consulta.

## Productos (pestañas)
Columnas: Código, Nombre, Precio unitario, IVA, Precio final, Etiquetas (Medicamentos añade Tipo).

| Tipo | Formulario |
|---|---|
| Productos varios, Alimentos | Nombre*, Etiquetas, Código interno, Código de barras, Costo de compra por u., Precio por u., Porcentaje IVA, Cantidad en stock, Punto de pedido |
| Medicamentos | lo anterior + Instrucciones de uso |
| Servicios varios, Servicios de estética | Nombre*, Etiquetas, Código interno, Precio unitario, Porcentaje IVA |
| Procedimientos | + Instrucciones |
| M. Complementarios | Nombre*, Etiquetas, Código interno, Tipo*, Laboratorio, Tipo de muestra, Método de análisis, Instrucciones, Costo de compra, Precio unitario, Porcentaje IVA |

## Otros
- Inventario: Código, Nombre, Código de barras, Nivel de inventario, Punto de pedido.
- Ventas: Fecha liquidación, N° comprobante, Cliente, Monto total, Monto adeudado. Pestaña Ventas borrador.
  Nueva: Venta anónima | Asociar cliente. Editor: Buscar producto o servicio, Cantidad, Descuento (%),
  Discriminar IVA, descuento general; tabla Paciente, Ítem, Cantidad, Precio unitario, Descuento (%), Total;
  Guardar borrador / Finalizar venta.
- Turno: Color, Paciente*, Fecha*, Hora inicio*, Hora fin*, Motivo.
- Recordatorios: Activos, Próximos, Cumpleaños, Archivados (Fecha del evento, Evento, Cliente, Paciente, Próximo turno).
- Sala de espera (colas y monitor). Reportes: Atenciones (Fecha, Tipo de atención, Descripción, Paciente, Cliente, Usuario).
- Ajustes › Listados: Especies, Razas, Tipos de M. Complementario, Tipos de muestras.

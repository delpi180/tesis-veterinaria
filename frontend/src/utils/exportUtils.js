import { PDF_MARCA } from '../core/color'
import jsPDF from 'jspdf';
import autoTable from 'jspdf-autotable';
import { clinicaActual } from '../services/clinica'

/**
 * Exporta datos a PDF con tabla profesional.
 * @param {string} titulo - Título del reporte
 * @param {string[]} columnas - Headers de la tabla
 * @param {any[][]} filas - Filas de datos
 * @param {string} [orientacion='portrait'] - 'portrait' o 'landscape'
 * @param {{lineas?: string[], columnStyles?: object, altoFila?: number}} [opciones] - líneas de resumen
 *        bajo el título, anchos de columna de autoTable y alto mínimo de fila (para anotar a mano)
 */
export function exportarPDF(titulo, columnas, filas, orientacion = 'portrait', opciones = {}) {
  const doc = new jsPDF(orientacion, 'mm', 'a4');
  const pageWidth = doc.internal.pageSize.getWidth();

  // Header
  doc.setFontSize(16);
  doc.setTextColor(...PDF_MARCA)
  doc.text(clinicaActual().nombre, pageWidth / 2, 15, { align: 'center' });

  doc.setFontSize(11);
  doc.setTextColor(100, 116, 139); // slate-500
  doc.text(titulo, pageWidth / 2, 22, { align: 'center' });

  doc.setFontSize(8);
  doc.text(`Generado: ${new Date().toLocaleString('es-PE')}`, pageWidth / 2, 27, { align: 'center' });

  // Resumen opcional (n, medias…) entre el título y la tabla
  const lineas = opciones.lineas ?? []
  doc.setFontSize(9);
  doc.setTextColor(60, 60, 60);
  lineas.forEach((l, i) => doc.text(l, 10, 34 + i * 5));
  const inicioTabla = lineas.length ? 34 + lineas.length * 5 + 1 : 32;

  // Table
  // jspdf-autotable 5 ya no se acopla solo a jsPDF (doc.autoTable no existe): se llama como función.
  autoTable(doc, {
    head: [columnas],
    body: filas,
    startY: inicioTabla,
    columnStyles: opciones.columnStyles,
    styles: { fontSize: 8, cellPadding: 3, minCellHeight: opciones.altoFila ?? 0, valign: 'middle' },
    headStyles: {
      fillColor: PDF_MARCA,
      textColor: 255,
      fontStyle: 'bold',
    },
    alternateRowStyles: { fillColor: [248, 250, 252] },
    margin: { horizontal: 10 },
  });

  doc.save(`${titulo.replace(/\s+/g, '_').toLowerCase()}.pdf`);
}

/**
 * Exporta datos a CSV (abre en Excel).
 * @param {string} titulo - Nombre del archivo
 * @param {string[]} columnas - Headers
 * @param {any[][]} filas - Filas de datos
 */
export function exportarCSV(titulo, columnas, filas) {
  const BOM = '\uFEFF'; // UTF-8 BOM for Excel
  const header = columnas.join(',');
  const rows = filas.map(fila =>
    fila.map(celda => {
      const str = String(celda ?? '');
      return str.includes(',') || str.includes('"') || str.includes('\n')
        ? `"${str.replace(/"/g, '""')}"`
        : str;
    }).join(',')
  );
  const csv = BOM + [header, ...rows].join('\n');
  const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `${titulo.replace(/\s+/g, '_').toLowerCase()}.csv`;
  a.click();
  URL.revokeObjectURL(url);
}

/**
 * Exporta datos a Excel (.xlsx). La librería se carga solo al exportar, para
 * no engordar la carga inicial de la app.
 * @param {string} titulo - Nombre del archivo
 * @param {string[]} columnas - Headers
 * @param {any[][]} filas - Filas de datos
 */
export async function exportarXLSX(titulo, columnas, filas) {
  const { default: escribirExcel } = await import('write-excel-file/browser');
  const cabecera = columnas.map(c => ({ value: c, fontWeight: 'bold' }));
  // Los números van como número: si no, Excel no los puede promediar ni graficar.
  const cuerpo = filas.map(fila => fila.map(celda => ({
    value: celda == null ? '' : (typeof celda === 'number' && Number.isFinite(celda) ? celda : String(celda)),
  })));
  await escribirExcel([cabecera, ...cuerpo]).toFile(`${titulo.replace(/\s+/g, '_').toLowerCase()}.xlsx`);
}

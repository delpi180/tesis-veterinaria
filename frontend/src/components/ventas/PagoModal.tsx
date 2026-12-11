import { useState } from 'react'
import { Alert, Flex, InputNumber, Modal, Segmented, Typography } from 'antd'
import { api } from '../../services/api'
import { METODOS_PAGO, fmtMoneda, mensajeDe, nroBoleta, type Venta } from './tipos'

/** Abono de una venta que quedó debiendo. */
export default function PagoModal({ venta, onCerrar, onPagado }: {
  venta: Venta
  onCerrar: () => void
  onPagado: (v: Venta) => void
}) {
  const debe = venta.monto_adeudado ?? 0
  const [monto, setMonto] = useState<number | null>(debe)
  const [metodo, setMetodo] = useState('efectivo')
  const [guardando, setGuardando] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const guardar = async () => {
    if (!monto || monto <= 0) { setError('Escribe cuánto paga.'); return }
    setGuardando(true); setError(null)
    try {
      onPagado(await api.post(`/api/ventas/${venta.id}/pagos`, { monto, metodo_pago: metodo }))
    } catch (e) {
      setError(mensajeDe(e)); setGuardando(false)
    }
  }

  return (
    <Modal open onCancel={onCerrar} title={`Registrar pago · ${nroBoleta(venta.id)}`} okText="Registrar pago"
      cancelText="Cancelar" onOk={guardar} confirmLoading={guardando} destroyOnHidden>
      <Flex vertical gap={12}>
        <Typography.Text>Debe {fmtMoneda(debe)}</Typography.Text>
        <InputNumber<number> value={monto} onChange={setMonto} min={0} max={debe} precision={2} prefix="S/"
          style={{ width: '100%' }} aria-label="Monto que paga" />
        <Segmented block value={metodo} onChange={v => setMetodo(String(v))} options={METODOS_PAGO} />
        {error && <Alert type="error" showIcon title={error} />}
      </Flex>
    </Modal>
  )
}

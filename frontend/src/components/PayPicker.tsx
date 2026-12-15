import React, {useState} from 'react';
import {BACKEND_URL} from '../config';

type Method = 'bitcoin' | 'lightning' | 'litecoin' | 'dogecoin' | 'cashapp' | 'paypal';

const METHODS: {id: Method; label: string; hint: string}[] = [
  {id: 'bitcoin', label: 'Bitcoin (BTC)', hint: 'Send BTC to your deposit address'},
  {id: 'lightning', label: 'Bitcoin Lightning', hint: 'Send to our Lightning address'},
  {id: 'litecoin', label: 'Litecoin (LTC)', hint: 'Send LTC to your deposit address'},
  {id: 'dogecoin', label: 'Dogecoin (DOGE)', hint: 'Send DOGE to your deposit address'},
  {id: 'cashapp', label: 'Cash App', hint: 'Buy BTC in Cash App, then send it to your deposit address'},
  {id: 'paypal', label: 'PayPal', hint: 'Buy BTC in PayPal, then send it to your deposit address'},
];

export default function PayPicker({amount = 0}: {amount?: number}) {
  const [busy, setBusy] = useState<Method | null>(null);
  const [error, setError] = useState('');
  const [deposit, setDeposit] = useState<any>(null);
  const [status, setStatus] = useState('');

  async function start(method: Method) {
    setBusy(method);
    setError('');
    setStatus('');
    try {
      const res = await fetch(`${BACKEND_URL}/api/checkout/create`, {
        method: 'POST',
        credentials: 'include',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({amount, payment_method: method}),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(data.detail || 'Could not create deposit');
      setDeposit(data);
    } catch (e: any) {
      setError(e?.message || 'Could not create deposit');
    } finally {
      setBusy(null);
    }
  }

  async function checkStatus() {
    if (!deposit?.deposit_id) return;
    const res = await fetch(`${BACKEND_URL}/api/checkout/status/${deposit.deposit_id}`, {
      credentials: 'include',
    });
    const data = await res.json().catch(() => ({}));
    setStatus(data.status || 'unknown');
  }

  const btn: React.CSSProperties = {
    padding: '12px 16px', border: '1px solid #333', borderRadius: 8,
    background: 'transparent', color: 'inherit', cursor: 'pointer', textAlign: 'left',
  };

  if (deposit) {
    const address = deposit.coin_address || deposit.btc_address;
    const uri = deposit.payment_uri || address;
    const qr = `https://api.qrserver.com/v1/create-qr-code/?size=220x220&data=${encodeURIComponent(uri)}`;
    return (
      <div style={{display: 'grid', gap: 12, padding: 16}}>
        <strong>Send {deposit.coin_amount} {deposit.coin_symbol}</strong>
        <img src={qr} alt={`${deposit.coin_symbol} payment QR code`} width={220} height={220} />
        <code style={{wordBreak: 'break-all'}}>{address}</code>
        <button style={btn} onClick={() => navigator.clipboard.writeText(address)}>Copy address</button>
        <ol style={{margin: 0, paddingLeft: 20}}>
          {(deposit.instructions || []).map((line: string) => <li key={line}>{line}</li>)}
        </ol>
        {deposit.expires_at && <small>Expires: {new Date(deposit.expires_at).toLocaleString()}</small>}
        <button style={btn} onClick={checkStatus}>Check payment status</button>
        {status && <div>Status: {status}</div>}
        <button style={btn} onClick={() => setDeposit(null)}>Choose another method</button>
      </div>
    );
  }

  return (
    <div style={{display: 'grid', gap: 12, padding: 16}}>
      {METHODS.map((m) => (
        <button key={m.id} style={btn} disabled={busy !== null} onClick={() => start(m.id)}>
          <strong>{busy === m.id ? 'Creating deposit...' : `Pay with ${m.label}`}</strong>
          <div><small>{m.hint}</small></div>
        </button>
      ))}
      {error && <div role="alert">{error}</div>}
    </div>
  );
}

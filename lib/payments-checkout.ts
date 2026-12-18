'use client';

import type { CheckoutSession } from './api/credits-client';

declare global {
  interface Window {
    Razorpay?: new (options: Record<string, unknown>) => { open: () => void };
    Cashfree?: (opts: { mode: 'sandbox' | 'production' }) => {
      checkout: (opts: { paymentSessionId: string; redirectTarget?: string }) => Promise<unknown>;
    };
  }
}

function loadScript(src: string): Promise<void> {
  return new Promise((resolve, reject) => {
    if (document.querySelector(`script[src="${src}"]`)) {
      resolve();
      return;
    }
    const script = document.createElement('script');
    script.src = src;
    script.async = true;
    script.onload = () => resolve();
    script.onerror = () => reject(new Error(`Failed to load ${src}`));
    document.head.appendChild(script);
  });
}

export async function launchProviderCheckout(
  session: CheckoutSession,
  onStatusUpdate: (message: string) => void,
  onCompleted: () => void
): Promise<void> {
  if (session.checkout_url) {
    window.location.href = session.checkout_url;
    return;
  }

  const payload = session.client_payload || {};
  if (session.provider === 'razorpay' && payload.key_id && payload.order_id) {
    await loadScript('https://checkout.razorpay.com/v1/checkout.js');
    if (window.Razorpay) {
      const rzp = new window.Razorpay({
        key: payload.key_id,
        amount: payload.amount,
        currency: payload.currency,
        order_id: payload.order_id,
        name: 'Shanaya',
        description: payload.description || 'Shanaya Purchase',
        prefill: payload.prefill || {},
        handler: () => {
          onStatusUpdate('Payment submitted. Confirming with Razorpay webhook…');
          void pollOrderUntilSettled(session.order_id, onStatusUpdate, onCompleted);
        },
        modal: {
          ondismiss: () => onStatusUpdate('Checkout dismissed before payment completion.'),
        },
      });
      rzp.open();
      return;
    }
  }

  if (session.provider === 'cashfree' && payload.payment_session_id) {
    await loadScript('https://sdk.cashfree.com/js/v3/cashfree.js');
    if (window.Cashfree) {
      const cf = window.Cashfree({ mode: payload.mode === 'live' ? 'production' : 'sandbox' });
      await cf.checkout({
        paymentSessionId: String(payload.payment_session_id),
        redirectTarget: '_self',
      });
      return;
    }
  }

  onStatusUpdate(
    `Order ${session.order_id.slice(0, 8)} created (${session.status}). Credits or plan benefits will activate after verified provider webhook confirmation.`
  );
}

export async function pollOrderUntilSettled(
  orderId: string,
  onStatusUpdate: (message: string) => void,
  onCompleted: () => void
): Promise<void> {
  for (let i = 0; i < 10; i += 1) {
    try {
      const res = await fetch(`/api/v1/payments/orders/${encodeURIComponent(orderId)}`, {
        credentials: 'include',
        cache: 'no-store',
      });
      if (res.ok) {
        const data = await res.json();
        if (data.status === 'completed') {
          onStatusUpdate('Payment verified! Your balance and entitlements have been updated.');
          onCompleted();
          return;
        }
        if (data.status === 'failed' || data.status === 'cancelled') {
          onStatusUpdate(`Payment ${data.status}. No credits were charged or added.`);
          return;
        }
      }
    } catch {
      // retry poll
    }
    await new Promise((r) => setTimeout(r, 2000));
  }
  onStatusUpdate('Payment is still pending confirmation. Refresh shortly to see your updated balance.');
}

export function reconcileReturnedOrderFromUrl(
  onStatusUpdate: (message: string) => void,
  onCompleted: () => void
): void {
  if (typeof window === 'undefined') return;
  const url = new URL(window.location.href);
  const orderId = url.searchParams.get('order_id');
  if (!orderId) return;
  url.searchParams.delete('order_id');
  window.history.replaceState({}, '', `${url.pathname}${url.search}${url.hash}`);
  onStatusUpdate('Confirming your payment status…');
  void pollOrderUntilSettled(orderId, onStatusUpdate, onCompleted);
}

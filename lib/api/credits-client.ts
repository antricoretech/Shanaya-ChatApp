export interface CreditSubscriptionSummary {
  plan_code: string;
  plan_name: string;
  status: string;
  period_start: string | null;
  period_end: string | null;
  chat_remaining: number;
  chat_granted: number;
  image_remaining: number;
  image_granted: number;
  moments_remaining: number;
  moments_granted: number;
  exclusive_content_access: boolean;
  included_collections: string[];
}

export interface CreditSummary {
  balance: number;
  free_messages_used: number;
  free_messages_limit: number;
  free_messages_remaining: number;
  chat_message_cost: number;
  image_request_cost: number;
  subscription: CreditSubscriptionSummary;
}

export interface CreditPack {
  id: string;
  name: string;
  description: string;
  credits: number;
  bonus_credits: number;
  total_credits: number;
  price_minor: number;
  currency: string;
}

export interface CreditTransaction {
  id: string;
  action_type: string;
  source: string;
  amount: number;
  resulting_balance: number;
  status: string;
  related_type: string | null;
  related_id: string | null;
  reason: string | null;
  created_at: string;
}

export interface ActiveProvider {
  provider: 'razorpay' | 'paypal' | 'cashfree';
  mode: 'test' | 'live';
  supported_currencies: string[];
}

export interface CheckoutSession {
  order_id: string;
  provider: 'razorpay' | 'paypal' | 'cashfree';
  status: string;
  amount_minor: number;
  currency: string;
  checkout_url: string | null;
  client_payload: Record<string, any>;
}

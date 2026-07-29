// Payment API service (TASK-9.7), typed against API_SPEC.md §8.8/§8.10.
import { apiClient } from "./apiClient";

export type PaymentStatusValue = "pending" | "succeeded" | "failed" | "refunded";

export interface CheckoutCreated {
  payment_id: string;
  checkout_url: string;
  status: PaymentStatusValue;
}

export interface PaymentStatusResponse {
  id: string;
  status: PaymentStatusValue;
  facial_analysis_id: string;
}

export const paymentService = {
  /** `POST /api/v1/payments/checkout` (§8.8) — creates a Stripe Checkout Session. */
  createCheckout(facialAnalysisId: string): Promise<CheckoutCreated> {
    return apiClient.post<CheckoutCreated>("/api/v1/payments/checkout", {
      facial_analysis_id: facialAnalysisId,
    });
  },

  /** `GET /api/v1/payments/{id}` (§8.10) — status poll after the Stripe redirect. */
  getStatus(id: string): Promise<PaymentStatusResponse> {
    return apiClient.get<PaymentStatusResponse>(`/api/v1/payments/${id}`);
  },
};

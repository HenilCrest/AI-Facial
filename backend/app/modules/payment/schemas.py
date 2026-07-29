"""Pydantic schemas for the payment module (TASK-9.3), matching the response
shapes `API_SPEC.md` §8.8 and §8.10 document field-for-field.
"""

import uuid

from pydantic import BaseModel, ConfigDict


class CreateCheckoutRequestSchema(BaseModel):
    """Request body for `POST /api/v1/payments/checkout` (§8.8)."""

    facial_analysis_id: uuid.UUID


class CheckoutCreatedSchema(BaseModel):
    """`200` response body for a newly created Checkout Session (§8.8)."""

    payment_id: uuid.UUID
    checkout_url: str
    status: str


class PaymentStatusSchema(BaseModel):
    """`200` response body for a payment-status poll (§8.10)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    status: str
    facial_analysis_id: uuid.UUID

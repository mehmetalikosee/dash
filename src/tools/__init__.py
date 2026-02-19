from src.tools.compare_tools import compare_products, get_product_reviews
from src.tools.customer_tools import find_customer_by_email, get_customer_profile
from src.tools.order_tools import cancel_order, check_order_status, get_customer_orders
from src.tools.payment_tools import get_payment_details
from src.tools.policy_retriever import search_policies
from src.tools.product_tools import get_product_details, search_products
from src.tools.return_tools import check_refund_status, check_return_eligibility, confirm_return
from src.tools.shipping_tools import track_by_tracking_number, track_shipment

ALL_TOOLS = [
    # Product
    search_products,
    get_product_details,
    compare_products,
    get_product_reviews,
    # Orders
    check_order_status,
    get_customer_orders,
    cancel_order,
    # Shipping
    track_shipment,
    track_by_tracking_number,
    # Payments
    get_payment_details,
    # Returns & Refunds
    check_return_eligibility,
    confirm_return,
    check_refund_status,
    # Policy RAG
    search_policies,
    # Customer
    get_customer_profile,
    find_customer_by_email,
]

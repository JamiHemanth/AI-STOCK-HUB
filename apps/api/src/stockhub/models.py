"""Central model registration used only by Alembic metadata discovery."""

from stockhub.modules.access.models import (
    AccessAssignment,
    Permission,
    Role,
    RolePermission,
    UserRole,
)
from stockhub.modules.audit.models import AuditLog
from stockhub.modules.billing.models import (
    CreditNote,
    CreditNoteLine,
    Customer,
    DocumentSequence,
    Invoice,
    PaymentRecord,
)
from stockhub.modules.catalog.models import (
    BranchProductPolicy,
    Category,
    Product,
    ProductIdentifier,
)
from stockhub.modules.governance.models import ReasonCode
from stockhub.modules.identity.models import EmailOtp, User, UserBranch, UserSession
from stockhub.modules.inventory.models import InventoryBalance, ProductRequest, StockMovement
from stockhub.modules.notification.models import (
    ApprovalActionToken,
    LowStockAlert,
    NotificationDelivery,
)
from stockhub.modules.organization.models import Branch, Tenant
from stockhub.modules.platform.models import OutboxEvent
from stockhub.modules.sales.models import Sale, SaleLine
from stockhub.modules.warehouse.models import Location, Warehouse
from stockhub.modules.workforce.models import (
    AssistantConversation,
    AssistantMessage,
    EmployeeProfile,
    SalesTarget,
)

__all__ = [
    "AuditLog",
    "AccessAssignment",
    "ApprovalActionToken",
    "AssistantConversation",
    "AssistantMessage",
    "Branch",
    "BranchProductPolicy",
    "Category",
    "CreditNote",
    "CreditNoteLine",
    "Customer",
    "DocumentSequence",
    "EmailOtp",
    "EmployeeProfile",
    "InventoryBalance",
    "Invoice",
    "Location",
    "LowStockAlert",
    "NotificationDelivery",
    "OutboxEvent",
    "PaymentRecord",
    "Sale",
    "SaleLine",
    "SalesTarget",
    "Permission",
    "Product",
    "ProductRequest",
    "ProductIdentifier",
    "ReasonCode",
    "Role",
    "RolePermission",
    "StockMovement",
    "Tenant",
    "User",
    "UserBranch",
    "UserRole",
    "UserSession",
    "Warehouse",
]

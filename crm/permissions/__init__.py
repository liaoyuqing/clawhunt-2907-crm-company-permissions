"""Company data scope, permission policy and route guard."""

from crm.permissions.deps import POLICY, is_permitted, require
from crm.permissions.scope import apply_company_scope

__all__ = ["POLICY", "apply_company_scope", "is_permitted", "require"]

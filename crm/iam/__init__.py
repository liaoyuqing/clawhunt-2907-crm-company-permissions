"""IAM boundary: the stub below stands in for the S2-IAM ticket."""

from crm.iam.stub import Role, STUB_USERS, UserPrincipal, get_current_user

__all__ = ["Role", "STUB_USERS", "UserPrincipal", "get_current_user"]
